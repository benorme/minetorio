package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Frame;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.world.WorldSync;
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.locks.LockSupport;
import java.util.function.Consumer;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.storage.LevelResource;
import org.jspecify.annotations.Nullable;

/**
 * Server side of the sim: owns the native world, its clock and the action
 * queue. Nothing else ticks the core or pushes actions.
 */
public final class SimHost implements AutoCloseable {
	private static final long SECOND = 1_000_000_000L;
	private static final int RATE = 60;
	/** Fall further behind than this and the lost time is dropped. */
	private static final long MAX_LAG = SECOND / 4;

	private static volatile @Nullable SimHost active;

	private final MinecraftServer server;
	private final NativeWorld world;
	private final Protos protos;
	private final PlayerIds players;
	private final WorldSync sync;
	private final Thread thread;
	private final List<Consumer<SimEvent>> listeners = new CopyOnWriteArrayList<>();
	private final MemorySegment eventBuffer = Arena.ofAuto().allocate(64 * 1024);
	private int nextSeq;

	/** Wall time at which sim tick 0 would have run: tick t is due at epoch + t/60 s. */
	private volatile long epoch;
	private volatile boolean running;
	private volatile boolean stop;

	private SimHost(MinecraftServer server, NativeWorld world, PlayerIds players) {
		this.server = server;
		this.world = world;
		this.players = players;
		this.protos = new Protos(world);
		this.sync = new WorldSync(server, this);
		this.thread = new Thread(this::run, "Throughput sim");
		this.thread.setDaemon(true);
		this.thread.setPriority(Thread.NORM_PRIORITY + 1);
	}

	/** The running host, or null. There is at most one server per process. */
	public static @Nullable SimHost active() {
		return active;
	}

	private static Path saveFile(MinecraftServer server) {
		return server.getWorldPath(LevelResource.ROOT).resolve("throughput").resolve("core.tps");
	}

	/** Replaces the running world. Call on the server thread. */
	public static SimHost open(MinecraftServer server, String bundle) throws IOException {
		return start(server, NativeWorld.fromBundle(bundle));
	}

	/** Resumes the world saved with this Minecraft save, if there is one. */
	public static void resume(MinecraftServer server) {
		Path file = saveFile(server);

		if (Files.exists(file)) {
			try {
				start(server, NativeWorld.load(file));
			} catch (IOException e) {
				Throughput.LOG.error("Could not resume the factory; its save is left untouched", e);
			}
		}
	}

	private static SimHost start(MinecraftServer server, NativeWorld world) {
		shutdown();
		SimHost host = new SimHost(server, world, new PlayerIds(server));
		active = host;
		host.sync.markAllLoaded();
		host.thread.start();
		return host;
	}

	public static void shutdown() {
		SimHost host = active;
		active = null;

		if (host != null) {
			host.close();
		}
	}

	public void save() {
		Path file = saveFile(this.server);

		try {
			Files.createDirectories(file.getParent());
			this.world.save(file);
		} catch (IOException e) {
			Throughput.LOG.error("Could not save the factory", e);
		}
	}

	@Override
	public void close() {
		this.stop = true;
		LockSupport.unpark(this.thread);

		try {
			this.thread.join();
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}

		this.world.close();
	}

	// ---- clock ----

	private static long tickNanos(long tick) {
		// Split so the product cannot overflow on long-running factories.
		return tick / RATE * SECOND + tick % RATE * SECOND / RATE;
	}

	private boolean shouldRun() {
		return !this.server.isPaused() && this.server.tickRateManager().runsNormally();
	}

	private void run() {
		long tick = this.world.now();

		while (!this.stop) {
			if (!shouldRun()) {
				this.running = false;
				LockSupport.parkNanos(5_000_000L);
				continue;
			}

			long now = System.nanoTime();

			if (!this.running) {
				this.epoch = now - tickNanos(tick);
				this.running = true;
			}

			long wait = this.epoch + tickNanos(tick + 1) - now;

			if (wait > 0) {
				LockSupport.parkNanos(wait);
				continue;
			}

			if (-wait > MAX_LAG) {
				this.epoch -= wait;
			}

			this.world.tick();
			tick++;
		}
	}

	/** Fractional sim time for a render that starts now. */
	public double simTime() {
		return this.running ? (System.nanoTime() - this.epoch) * (double) RATE / SECOND : this.world.now();
	}

	// ---- server tick ----

	/** Drains events and patches blocks. Server thread, once per server tick. */
	public void serverTick() {
		int n;

		while ((n = this.world.drainEvents(this.eventBuffer)) > 0) {
			SimEvent.decode(this.eventBuffer.asSlice(0, n), this::dispatch);
		}

		this.sync.flush();
	}

	private void dispatch(SimEvent event) {
		switch (event) {
		case SimEvent.EntityEvent e -> this.sync.onEntity(e);
		case SimEvent.GiveItems g -> {
			ServerPlayer player = this.players.player(g.player());
			Protos.ItemProto item = this.protos.item(g.item());

			if (player != null && item != null) {
				Throughput.give(player, item, g.count());
			}
		}
		}

		for (Consumer<SimEvent> l : this.listeners) {
			l.accept(event);
		}
	}

	/** Called on the server thread. In multiplayer this feeds replicas. */
	public void addListener(Consumer<SimEvent> listener) {
		this.listeners.add(listener);
	}

	/** The one place actions enter the sim. Server thread. */
	public void push(ServerPlayer player, Action action) {
		this.world.pushAction(action.encode(this.players.id(player), this.nextSeq++));
	}

	// ---- reads, any thread ----

	public Protos protos() {
		return this.protos;
	}

	public WorldSync sync() {
		return this.sync;
	}

	public ChunkData chunk(int surface, int cx, int cz) {
		return this.world.queryChunk(surface, cx, cz);
	}

	public NativeWorld.Stats stats() {
		return this.world.stats();
	}

	public long checksum() {
		return this.world.checksum();
	}

	/** Views are read-only projections, so the local client may steer them. */
	public void setView(int view, int surface, int cx, int cz, int near, int far) {
		this.world.setView(view, surface, cx, cz, near, far);
	}

	public void copyFrame(int view, Frame into) {
		this.world.copyFrame(view, into);
	}
}
