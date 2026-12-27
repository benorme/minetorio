package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Frame;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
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
import net.minecraft.world.level.ChunkPos;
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
	private volatile Protos protos;
	private final PlayerIds players;
	private final WorldSync sync;
	private final Thread thread;
	private final List<Consumer<SimEvent>> listeners = new CopyOnWriteArrayList<>();
	private final MemorySegment eventBuffer = Arena.ofAuto().allocate(64 * 1024);
	private int nextSeq;

	/** Wall time at which sim tick 0 would have run: tick t is due at epoch + t/60 s. */
	private volatile long epoch;
	/** Ticks run, as the clock counts them. */
	private volatile long ticks;
	private volatile boolean running;
	private volatile boolean stop;

	private SimHost(MinecraftServer server, NativeWorld world, PlayerIds players) {
		this.server = server;
		this.world = world;
		this.players = players;
		this.protos = new Protos(world);
		this.ticks = world.now();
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
		if (this.world.failure() != null) {
			Throughput.LOG.error("The factory has failed and was not saved; its last good save is kept");
			return;
		}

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
		while (!this.stop) {
			if (!shouldRun()) {
				this.running = false;
				LockSupport.parkNanos(5_000_000L);
				continue;
			}

			long now = System.nanoTime();

			if (!this.running) {
				this.epoch = now - tickNanos(this.ticks);
				this.running = true;
			}

			long wait = this.epoch + tickNanos(this.ticks + 1) - now;

			if (wait > 0) {
				LockSupport.parkNanos(wait);
				continue;
			}

			if (-wait > MAX_LAG) {
				this.epoch -= wait;
			}

			if (!this.world.tick()) {
				// Stop the clock and leave the rest of the game running.
				this.running = false;
				Throughput.LOG.error("The factory stopped at tick {} because the native core failed: {}", this.ticks, this.world.failure());
				return;
			}

			this.ticks++;
		}
	}

	/** Why the sim stopped for good, or null while it is fine. */
	public @Nullable String failure() {
		return this.world.failure();
	}

	/** Fractional sim time for a render that starts now. */
	public double simTime() {
		return this.running ? (System.nanoTime() - this.epoch) * (double) RATE / SECOND : this.ticks;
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
		// The table of surfaces is read with the rest.
		case SimEvent.SurfaceCreated s -> this.protos = new Protos(this.world);
		case SimEvent.TilesChanged t -> {
			if (t.surface() < Surfaces.POOL) {
				for (int i = 0; i < 4; i++) {
					this.sync.markLoaded(t.surface(), new ChunkPos(t.cx() * 2 + (i & 1), t.cz() * 2 + (i >> 1)));
				}
			}
		}
		case SimEvent.GiveItems g -> {
			ServerPlayer player = this.players.player(g.player());
			Protos.ItemProto item = this.protos.item(g.item());

			if (player != null && item != null) {
				Throughput.give(player, item, g.count());
			}
		}
		case SimEvent.Rejected r -> Throughput.LOG.debug("Action {} of player {} refused, reason {}", r.seq(), r.player(), r.reason());
		case SimEvent.EntityEvent e -> this.sync.onEntity(e);
		case SimEvent.Built b -> {
		}
		case SimEvent.Removed r -> {
		}
		case SimEvent.Changed c -> {
		}
		}

		for (Consumer<SimEvent> l : this.listeners) {
			l.accept(event);
		}

		SimEvent.EntityEvent outline = outline(event);

		if (outline != null) {
			dispatch(outline);
		}
	}

	/** The tiles an entity event touches, or null if it touches none. */
	private SimEvent.@Nullable EntityEvent outline(SimEvent event) {
		return switch (event) {
		case SimEvent.Built b -> {
			Protos.EntityProto p = this.protos.entity(b.entity().proto());
			yield p == null ? null : new SimEvent.EntityEvent(Layout.EV_BUILT, b.surface(), b.entity().snapped(p));
		}
		case SimEvent.Removed r -> new SimEvent.EntityEvent(Layout.EV_REMOVED, r.surface(),
				new ChunkData.Entity(r.entity(), 0, r.x(), r.z(), 0, 0, 0).widened(this.protos.maxSpan()));
		case SimEvent.Changed c -> {
			EntityDetail d = this.world.queryEntity(c.entity());
			Protos.EntityProto p = d == null ? null : this.protos.entity(d.entity().proto());

			// Gone already: its removal is a later event.
			if (p == null) {
				yield null;
			}

			// It may have been turned and have covered other tiles before.
			ChunkData.Entity e = p.w() == p.h() ? d.entity() : d.entity().widened(Math.max(p.w(), p.h()));
			yield new SimEvent.EntityEvent(Layout.EV_CHANGED, d.surface(), e);
		}
		default -> null;
		};
	}

	/** Called on the server thread. In multiplayer this feeds replicas. */
	public void addListener(Consumer<SimEvent> listener) {
		this.listeners.add(listener);
	}

	/** The one place actions enter the sim. Server thread. */
	public void push(ServerPlayer player, Action action) {
		if (!action.allowedForPlayers() || !this.world.pushAction(action.encode(0, this.players.id(player), this.nextSeq++))) {
			Throughput.LOG.warn("Ignored a malformed or forbidden action (kind {}) from {}", action.kind(), player.getPlainTextName());
		}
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

	/** Everything a machine's screen shows; null when it is gone. */
	public @Nullable EntityDetail entity(int entity) {
		return this.world.queryEntity(entity);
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
