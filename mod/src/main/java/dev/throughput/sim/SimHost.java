package dev.throughput.sim;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Frame;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Bodies;
import dev.throughput.world.Cliff;
import dev.throughput.world.Gallery;
import dev.throughput.world.Obstacles;
import dev.throughput.world.Planet;
import dev.throughput.world.Relief;
import dev.throughput.world.Scale;
import dev.throughput.world.Shore;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Terrain;
import dev.throughput.world.Tiles;
import dev.throughput.world.Volume;
import dev.throughput.world.WorldSync;
import java.io.IOException;
import java.nio.BufferUnderflowException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.locks.LockSupport;
import java.util.function.Consumer;
import java.util.function.Supplier;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.portal.TeleportTransition;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.Vec3;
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
	private static volatile @Nullable String unopened;
	private static volatile Consumer<String> unsavedListener = why -> {
	};

	private final MinecraftServer server;
	private final NativeWorld world;
	private volatile Protos protos;
	private final PlayerIds players;
	private final WorldSync sync;
	private final Clocks clocks;
	private final Thread thread;
	/** Sim chunks as last read, so that several readers cost the core one query. */
	private record ChunkKey(int surface, int cx, int cz) {
	}

	private static final int CACHED_CHUNKS = 2048;
	private final ConcurrentHashMap<ChunkKey, ChunkData> data = new ConcurrentHashMap<>();
	/** What stands on their tiles, worked out from that. */
	private final ConcurrentHashMap<ChunkKey, Tiles> chunks = new ConcurrentHashMap<>();
	/** The lie of the land in them, which outlives what is built there. */
	private final ConcurrentHashMap<ChunkKey, Relief> reliefs = new ConcurrentHashMap<>();
	private volatile Terrain.Rules rules;
	private final Ledger ledger;
	private final PlayerPurse purse;
	private final List<Consumer<SimEvent>> listeners = new CopyOnWriteArrayList<>();
	private final MemorySegment eventBuffer = Arena.ofAuto().allocate(64 * 1024);
	private int nextSeq;
	/** Builds that wait for the core to open the sheet they are on. */
	private final List<Waiting> waiting = new ArrayList<>();

	private record Waiting(UUID player, String surface, PlacePayload what, int since) {
	}

	/** Wall time at which sim tick 0 would have run: tick t is due at epoch + t/60 s. */
	private volatile long epoch;
	/** Ticks run, as the clock counts them. */
	private volatile long ticks;
	private volatile boolean running;
	/** As of the last few ticks. Asking the core would wait for a tick in progress. */
	private volatile NativeWorld.Stats stats;
	private volatile boolean stop;
	/** The server is going down: finish what was asked, start nothing new. */
	private boolean closing;
	private boolean failureTold;
	private final Saver saver = new Saver(this::saved);
	/** The last save did not reach the disk. */
	private volatile boolean unsaved;

	private SimHost(MinecraftServer server, NativeWorld world, PlayerIds players) {
		this.server = server;
		this.world = world;
		this.players = players;
		this.protos = new Protos(world);
		this.rules = new Terrain.Rules(this.protos);
		this.purse = new PlayerPurse(players, () -> this.protos);
		this.ledger = new Ledger(this.purse);
		this.ledger.restore(players.owed());
		this.ticks = world.now();
		this.stats = world.stats();
		this.sync = new WorldSync(server, this);
		this.clocks = new Clocks(server);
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

	private static Path namesFile(MinecraftServer server) {
		return saveFile(server).resolveSibling("names.json");
	}

	private static Path playersFile(MinecraftServer server) {
		return saveFile(server).resolveSibling("players.json");
	}

	/** Why the factory saved with this world is not running, for whoever plays here; null if all is well. */
	public static @Nullable String unopened() {
		return unopened;
	}

	/** No factory takes the place of one that could not be read, or the next save would be written over it. */
	private static void writable() throws IOException {
		if (unopened != null) {
			throw new IOException(unopened);
		}
	}

	/** Replaces the running world. Call on the server thread. */
	public static SimHost open(MinecraftServer server, String bundle) throws IOException {
		writable();
		Names.load(Path.of(bundle).resolve("locale.json"));
		// A snapshot opens as it is; anything else is for the importer.
		return start(server, bundle.endsWith(".tps") ? NativeWorld.load(Path.of(bundle)) : NativeWorld.fromBundle(bundle), new PlayerIds(server));
	}

	/** Begins with nothing built: only the prototypes of a file, and what has been researched in it. */
	public static SimHost begin(MinecraftServer server, String bundle) throws IOException {
		writable();
		Names.load(Path.of(bundle).resolve("locale.json"));

		try (NativeWorld from = bundle.endsWith(".tps") ? NativeWorld.load(Path.of(bundle)) : NativeWorld.fromBundle(bundle)) {
			return start(server, from.fresh(), new PlayerIds(server));
		}
	}

	/** Resumes the world saved with this Minecraft save, if there is one. */
	public static void resume(MinecraftServer server) {
		Path file = saveFile(server);
		unopened = null;

		if (Files.exists(file)) {
			Names.load(namesFile(server));

			try {
				start(server, NativeWorld.load(file), PlayerIds.load(server, playersFile(server)));
			} catch (IOException e) {
				Throughput.LOG.error("Could not resume the factory; its save is left untouched", e);
				String why = String.valueOf(e.getMessage());
				unopened = (why.contains("snapshot version") ? "The factory in this world was saved by another version of Throughput, and this one cannot open it."
						: "The factory in this world cannot be opened (" + why + ").")
						+ " Its save is left as it is. To play, make a new world and open your factory there.";
			}
		}
	}

	private static SimHost start(MinecraftServer server, NativeWorld world, PlayerIds players) {
		SimHost old = active;

		if (old != null) {
			old.quiesce();
		}

		shutdown();
		SimHost host = new SimHost(server, world, players);
		Surfaces.bind(host.protos.surfaces);
		active = host;
		host.clocks.set(host.protos, host.ticks, true);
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

		Surfaces.unbind();
	}

	/**
	 * Copies the factory as it stands now, which is all that the server and the core
	 * wait for, and has the copy written. With {@code flush} it returns once that is on the disk.
	 */
	public void save(boolean flush) {
		if (this.world.failure() != null) {
			Throughput.LOG.error("The factory has failed and was not saved; its last good save is kept");
			return;
		}

		// Before the copy: there is never more than one in memory.
		this.saver.await();

		try {
			NativeWorld.Copy copy = this.world.copy();
			Supplier<String> names = Names.saved();
			String players = this.players.saved(this.ledger.debts());
			this.saver.write(List.of(new Saver.Entry(saveFile(this.server), copy::write), new Saver.Entry(namesFile(this.server), f -> Files.writeString(f, names.get())),
					new Saver.Entry(playersFile(this.server), f -> Files.writeString(f, players))), copy::close);
		} catch (IOException e) {
			saved(e);
		}

		if (flush) {
			this.saver.await();
		}
	}

	/** How a save went, on the thread that wrote it. */
	private void saved(@Nullable Throwable wrong) {
		boolean failedBefore = this.unsaved;
		this.unsaved = wrong != null;

		if (wrong != null) {
			Throughput.LOG.error("Could not save the factory; its last good save is kept", wrong);
			String why = reason(wrong);
			tellAll(Component.literal("The factory could not be saved: " + why + ". Its last good save is kept. The next save, at a pause or in a few minutes, tries again.")
					.withStyle(ChatFormatting.RED));
			unsavedListener.accept(why);
		} else if (failedBefore) {
			tellAll(Component.literal("The factory is saved again.").withStyle(ChatFormatting.GREEN));
		}
	}

	/** For players: without the path, which is nobody else's business. */
	private static String reason(Throwable wrong) {
		if (wrong instanceof FileSystemException f && f.getReason() != null) {
			return f.getReason();
		}

		return wrong instanceof IOException && wrong.getMessage() != null ? wrong.getMessage() : wrong.toString();
	}

	private void tellAll(Component text) {
		this.server.execute(() -> this.server.getPlayerList().broadcastSystemMessage(text, false));
	}

	/** Hears why a save failed, on any thread. The game of whoever plays here can tell them even when they have left the world. */
	public static void onUnsaved(Consumer<String> listener) {
		unsavedListener = listener;
	}

	/**
	 * Stops the clock and settles every item on its way, before the players and
	 * the core are saved for the last time. Server thread, players still here.
	 */
	public void quiesce() {
		rememberPlaces();
		this.closing = true;
		stopClock();

		// An action runs within two ticks of being pushed.
		for (int i = 0; i < 4 && !this.ledger.settled() && this.world.tick(); i++) {
			this.ticks++;
		}

		serverTick();
	}

	private void stopClock() {
		this.stop = true;
		LockSupport.unpark(this.thread);

		try {
			this.thread.join();
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}

		this.running = false;
	}

	@Override
	public void close() {
		stopClock();
		// Whoever opens this world next finds all of it.
		this.saver.await();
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

			if ((this.ticks & 3) == 0) {
				this.stats = this.world.stats();
			}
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
		// Before draining: then every event of earlier ticks is among those drained.
		long now = this.world.now();
		int n;

		while ((n = this.world.drainEvents(this.eventBuffer)) > 0) {
			SimEvent.decode(this.eventBuffer.asSlice(0, n), this::dispatch);
		}

		this.ledger.settle(now);
		this.sync.flush();

		if (this.server.getTickCount() % 20 == 0) {
			rememberPlaces();
			this.clocks.set(this.protos, now, false);
			this.clocks.follow(this.protos, now, this::tell);
			this.waiting.removeIf(w -> this.server.getTickCount() - w.since > 100);
		}

		if (failure() != null && !this.failureTold) {
			this.failureTold = true;
			this.ledger.refundAll();
			this.server.getPlayerList().broadcastSystemMessage(Component.literal(
					"The factory has stopped: its core failed and cannot go on. The last good save is kept. (" + failure() + ")")
					.withStyle(ChatFormatting.RED), false);
		}
	}

	private void rememberPlaces() {
		for (ServerPlayer p : this.server.getPlayerList().getPlayers()) {
			int surface = Surfaces.of(p.level());

			if (surface >= 0 && surface < this.protos.surfaces.size()) {
				this.players.remember(p, surface);
			}
		}
	}

	/** Puts a player on a surface: where they last stood there, or where it begins. */
	public void send(ServerPlayer player, int surface) {
		rememberPlaces();
		ServerLevel level = this.server.getLevel(Surfaces.dimension(surface));
		PlayerIds.Place at = this.players.place(player, surface);
		Protos.SurfaceProto s = this.protos.surfaces.get(surface);
		Vec3 pos = at == null ? new Vec3(Scale.blocks(s.spawnX() + 0.5), Surfaces.PART_Y + 1, Scale.blocks(s.spawnZ() + 0.5)) : new Vec3(Scale.blocks(at.x()), at.y(), Scale.blocks(at.z()));
		player.teleport(new TeleportTransition(level, pos, Vec3.ZERO, at == null ? 180 : at.yaw(), at == null ? 20 : at.pitch(),
				TeleportTransition.DO_NOTHING));
	}

	/** Pays what the core owes a player who was away, or dead. */
	public void joined(ServerPlayer player) {
		this.ledger.joined(this.players.id(player));
	}

	private void dispatch(SimEvent event) {
		forget(event);

		switch (event) {
		// The table of surfaces is read with the rest.
		case SimEvent.SurfaceCreated s -> {
			this.protos = new Protos(this.world);
			this.rules = new Terrain.Rules(this.protos);
			Surfaces.bind(this.protos.surfaces);
			this.clocks.set(this.protos, this.ticks, true);
			this.clocks.follow(this.protos, this.ticks, this::tell);
			opened(s.surface());
		}
		case SimEvent.TilesChanged t ->
				this.sync.markTiles(t.surface(), t.cx() * Layout.CHUNK, t.cz() * Layout.CHUNK, Layout.CHUNK, Layout.CHUNK);
		case SimEvent.GiveItems g -> this.ledger.onGive(g.player(), new Ledger.Stack(g.item(), g.quality(), g.count()));
		case SimEvent.Rejected r -> {
			this.ledger.onRejected(r.player(), r.seq());
			ServerPlayer player = this.players.player(r.player());

			if (player != null) {
				player.sendOverlayMessage(Component.literal(reason(r.reason())).withStyle(ChatFormatting.GOLD));
			}
		}
		case SimEvent.EntityEvent e -> this.sync.onEntity(e);
		case SimEvent.Built b -> {
			ServerLevel level = this.server.getLevel(Surfaces.dimension(b.surface()));
			Protos.EntityProto p = this.protos.entity(b.entity().proto());

			if (level != null && p != null) {
				Bodies.setOut(level, Surfaces.partY(b.surface()), b.entity(), p);
			}
		}
		case SimEvent.Removed r -> {
		}
		case SimEvent.Changed c -> {
		}
		// For listeners only, so far.
		case SimEvent.ItemSpilled i -> {
		}
		case SimEvent.ResearchFinished r -> {
		}
		// For listeners only, so far.
		case SimEvent.Speaker e -> {
		}
		case SimEvent.GhostPlaced g -> {
		}
		case SimEvent.GhostRemoved g -> {
		}
		case SimEvent.DeconstructMarked d -> {
		}
		case SimEvent.RobotLost r -> {
		}
		case SimEvent.SignalChanged c -> {
		}
		case SimEvent.TrainArrived t -> {
		}
		case SimEvent.TrainDeparted t -> {
		}
		case SimEvent.TrainsMet t -> {
		}
		case SimEvent.EntityHurt e -> {
		}
		case SimEvent.EntityMended e -> {
		}
		case SimEvent.EntityDestroyed e -> {
		}
		case SimEvent.CreatureDied e -> {
		}
		case SimEvent.GateMoved e -> {
		}
		case SimEvent.ChunksSeen e -> {
		}
		case SimEvent.PlatformCreated e -> {
		}
		case SimEvent.PlatformState e -> {
		}
		case SimEvent.PlatformArrived e -> {
		}
		case SimEvent.PlatformDeparted e -> {
		}
		case SimEvent.PodSent e -> {
		}
		case SimEvent.PodLanded e -> {
		}
		case SimEvent.AsteroidHit e -> {
		}
		case SimEvent.PlatformPassed e -> {
		}
		case SimEvent.OreGone o -> {
			if (Surfaces.sheet(o.surface()) == null) {
				this.sync.markTiles(o.surface(), o.x(), o.z(), 1, 1);
			}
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

	private static String reason(int reason) {
		return switch (reason) {
		case Layout.REJECT_NO_ENTITY -> "It is gone";
		case Layout.REJECT_NO_SURFACE -> "There is no such surface";
		case Layout.REJECT_BAD_PROTO -> "The factory does not know that";
		case Layout.REJECT_BLOCKED -> "Something is in the way";
		case Layout.REJECT_UNSUPPORTED -> "That cannot be done to this machine";
		case Layout.REJECT_BAD_RECIPE -> "This machine cannot make that";
		case Layout.REJECT_FLUID_MIX -> "That would mix two fluids";
		case Layout.REJECT_WRONG_FORCE -> "That belongs to another force";
		case Layout.REJECT_LOCKED -> "That has not been researched yet";
		default -> "The factory refused (" + reason + ")";
		};
	}

	/** In this order: one who works out tiles meanwhile did so from what was true before, and theirs go last. */
	private @Nullable Tiles drop(ChunkKey key) {
		this.data.remove(key);
		return this.chunks.remove(key);
	}

	/** Drops cached chunks an event made stale, before anyone is told of it. */
	private void forget(SimEvent event) {
		switch (event) {
		case SimEvent.SurfaceCreated s -> {
			this.data.clear();
			this.chunks.clear();
			this.reliefs.clear();
		}
		case SimEvent.TilesChanged t -> {
			drop(new ChunkKey(t.surface(), t.cx(), t.cz()));

			// The shape of a lake reaches into the chunks beside it.
			for (int i = 0; i < 9; i++) {
				this.reliefs.remove(new ChunkKey(t.surface(), t.cx() + i % 3 - 1, t.cz() + i / 3 - 1));
			}
		}
		case SimEvent.OreGone o -> {
			drop(new ChunkKey(o.surface(), o.x() >> 5, o.z() >> 5));
			this.sync.spent(o.surface(), o.x(), o.z(), this.protos.resources.get(o.resource()).name());
		}
		case SimEvent.EntityEvent e -> {
			Protos.EntityProto p = this.protos.entity(e.entity().proto());

			for (int cz = p == null ? 1 : e.entity().minZ(p) >> 5; p != null && cz <= e.entity().minZ(p) + e.entity().depth(p) - 1 >> 5; cz++) {
				for (int cx = e.entity().minX(p) >> 5; cx <= e.entity().minX(p) + e.entity().width(p) - 1 >> 5; cx++) {
					drop(new ChunkKey(e.surface(), cx, cz));
				}
			}
		}
		default -> {
		}
		}
	}

	/** The tiles something changes when it comes or goes. Curved track lies up to two tiles outside its footprint. */
	private static ChunkData.Entity reach(ChunkData.Entity e, Protos.EntityProto p) {
		if (p.entityClass() == Layout.CLASS_INERT && Volume.of(p).cliff() != null) {
			return e.widened(Cliff.REACH);
		}

		return p.name().contains("rail") ? e.widened(Math.max(p.w(), p.h()) + 4) : e.snapped(p);
	}

	/** The tiles an entity event touches, or null if it touches none. */
	private SimEvent.@Nullable EntityEvent outline(SimEvent event) {
		return switch (event) {
		case SimEvent.Built b -> {
			Protos.EntityProto p = this.protos.entity(b.entity().proto());
			yield p == null ? null : new SimEvent.EntityEvent(Layout.EV_BUILT, b.surface(), reach(b.entity(), p));
		}
		case SimEvent.Removed r -> {
			Protos.EntityProto p = this.protos.entity(r.entity().proto());
			yield p == null ? null : new SimEvent.EntityEvent(Layout.EV_REMOVED, r.surface(), reach(r.entity(), p));
		}
		case SimEvent.Changed c -> {
			EntityDetail d = this.world.queryEntity(c.entity());
			Protos.EntityProto p = d == null ? null : this.protos.entity(d.entity().proto());

			// Gone already: its removal is a later event.
			if (p == null) {
				yield null;
			}

			// Turned on its side, it covered other tiles before.
			boolean moved = p.w() != p.h() && c.oldDir() != d.entity().dir();
			ChunkData.Entity e = moved ? d.entity().widened(Math.max(p.w(), p.h())) : p.entityClass() == Layout.CLASS_INERT ? reach(d.entity(), p) : d.entity();
			yield new SimEvent.EntityEvent(Layout.EV_CHANGED, d.surface(), e);
		}
		default -> null;
		};
	}

	/** Called on the server thread. In multiplayer this feeds replicas. */
	public void addListener(Consumer<SimEvent> listener) {
		this.listeners.add(listener);
	}

	public void removeListener(Consumer<SimEvent> listener) {
		this.listeners.remove(listener);
	}

	// ---- actions, server thread ----

	/** How far from a machine's edge a player may be to work it, in tiles. */
	private static final double REACH = 10;

	/** The place and radius are in tiles. */
	private static boolean near(Player player, int surface, double x, double z, double radius) {
		double dx = Math.max(0, Math.abs(Scale.tiles(player.getX()) - x) - radius);
		double dz = Math.max(0, Math.abs(Scale.tiles(player.getZ()) - z) - radius);
		double dy = Scale.tiles(player.getEyeY() - Surfaces.partY(surface));
		return Surfaces.dimension(surface) == player.level().dimension() && dx * dx + dy * dy + dz * dz <= REACH * REACH;
	}

	/** The same on both sides, so that a screen can tell what would be refused. */
	public static boolean inReach(Player player, int surface, ChunkData.Entity e, Protos.EntityProto p) {
		return near(player, surface, e.x() / 256.0, e.z() / 256.0, Math.max(p.w(), p.h()) / 2.0);
	}

	/** Whether the player is by the entity, which must still exist. */
	public boolean mayTouch(ServerPlayer player, int entity) {
		EntityDetail d = entity(entity);
		Protos.EntityProto p = d == null ? null : this.protos.entity(d.entity().proto());
		return p != null && inReach(player, d.surface(), d.entity(), p);
	}

	/**
	 * The one way a player changes the sim. Whatever the action carries is taken
	 * from the player first and held in the ledger until the core has answered;
	 * the count is cut to what they really have.
	 *
	 * @param cursor items come from, and return to, the open screen's cursor
	 */
	public void push(ServerPlayer player, Action action, boolean cursor) {
		if (this.closing || failure() != null || player.isSpectator() || action.payload().length > action.limit()) {
			return;
		}

		ByteBuffer b = ByteBuffer.wrap(action.payload()).order(ByteOrder.LITTLE_ENDIAN);

		try {
			switch (action.kind()) {
			case Layout.AC_BUILD -> build(player, b);
			case Layout.AC_PUT_STACK -> {
				int entity = b.getInt();
				int role = Byte.toUnsignedInt(b.get());
				int slot = Short.toUnsignedInt(b.getShort());
				int item = Short.toUnsignedInt(b.getShort());
				int quality = Byte.toUnsignedInt(b.get());
				int count = b.getInt();

				if (mayTouch(player, entity)) {
					int n = this.purse.take(player, item, quality, count, cursor);
					put(player, entity, role, slot, new Ledger.Stack(item, quality, n), cursor);
				}
			}
			case Layout.AC_TAKE_STACK -> {
				int entity = b.getInt();
				b.get();
				b.getShort();
				int item = Short.toUnsignedInt(b.getShort());

				if (mayTouch(player, entity) && send(player, action) >= 0 && cursor) {
					this.ledger.wish(this.players.id(player), item == Layout.NO_ITEM ? -1 : item, this.world.now());
				}
			}
			case Layout.AC_ROTATE -> {
				int entity = b.getInt();

				if (mayTouch(player, entity)) {
					turn(entity, Byte.toUnsignedInt(b.get()));
					send(player, action);
				}
			}
			case Layout.AC_MINE, Layout.AC_SET_RECIPE, Layout.AC_SET_FILTER, Layout.AC_SET_BAR, Layout.AC_FLIP,
					Layout.AC_SET_SPLITTER, Layout.AC_SET_INSERTER, Layout.AC_WIRE_SIGNAL, Layout.AC_WIRE_COPPER, Layout.AC_SET_CONTROL,
					Layout.AC_SET_COMBINATOR, Layout.AC_SET_DEVICE, Layout.AC_SET_FILTERING, Layout.AC_SET_PUMP_FILTER, Layout.AC_SET_REQUESTS,
					Layout.AC_SET_REQUEST_RULES, Layout.AC_SET_STORAGE_FILTER, Layout.AC_MARK_DECONSTRUCT, Layout.AC_SET_STOP,
					Layout.AC_SET_SCHEDULE, Layout.AC_SET_TRAIN_MANUAL, Layout.AC_SEND_TRAIN, Layout.AC_PART_TRAIN, Layout.AC_JOIN_TRAIN -> {
				if (mayTouch(player, b.getInt())) {
					send(player, action);
				}
			}
			case Layout.AC_WIRE -> {
				// The far pole may be out of reach; the core checks the wire's length.
				if (mayTouch(player, b.getInt())) {
					send(player, action);
				}
			}
			case Layout.AC_SET_RESEARCH, Layout.AC_DROP_RESEARCH -> {
				if (Byte.toUnsignedInt(b.get()) == forceOf(player)) {
					send(player, action);
				}
			}
			default -> Throughput.LOG.warn("{} may not send actions of kind {}", player.getPlainTextName(), action.kind());
			}
		} catch (BufferUnderflowException e) {
			Throughput.LOG.warn("Ignored a malformed action (kind {}) from {}", action.kind(), player.getPlainTextName());
		}
	}

	/** A build in an ordinary world. The level it is on becomes a surface of the core with the first machine that fits there. */
	public void place(ServerPlayer player, PlacePayload what) {
		ServerLevel level = player.level();
		String name = Surfaces.name(level.dimension(), what.y());

		if (this.closing || failure() != null || player.isSpectator() || Surfaces.of(level) >= 0 || level.dimension() == Gallery.DIMENSION) {
			return;
		}

		for (Surfaces.Sheet s : Surfaces.in(level)) {
			if (s.y() == what.y()) {
				push(player, Action.build(s.surface(), what.proto(), what.x(), what.z(), what.dir(), what.quality(), 0), false);
				return;
			}
		}

		Protos.EntityProto p = this.protos.entity(what.proto());
		double dy = Scale.tiles(player.getEyeY() - what.y());

		if (p == null || what.y() <= level.getMinY() || what.y() > level.getMaxY() || Math.abs(dy) > REACH || this.protos.surfaces.size() >= Surfaces.MOST
				|| Math.hypot(Scale.tiles(player.getX()) - what.x() / 256.0, Scale.tiles(player.getZ()) - what.z() / 256.0) > REACH + Math.max(p.w(), p.h())) {
			return;
		}

		ChunkData.Entity e = new ChunkData.Entity(-1, what.proto(), what.x(), what.z(), what.dir(), what.quality(), 0);

		if (!Obstacles.clear(level, what.y(), e, p, (x, z) -> false)) {
			player.sendOverlayMessage(Component.literal(reason(Layout.REJECT_BLOCKED)).withStyle(ChatFormatting.GOLD));
			return;
		}

		if (dry(player, what.y(), e, p) || taken(player, what.y(), e, p)) {
			return;
		}

		this.waiting.add(new Waiting(player.getUUID(), name, what, this.server.getTickCount()));
		tell(Action.openSurface(name));
	}

	/** Before a machine is turned: a pump will draw from another tile. */
	private void turn(int entity, int dir) {
		EntityDetail d = entity(entity);
		Protos.EntityProto p = d == null ? null : this.protos.entity(d.entity().proto());

		if (p != null && Shore.draws(p)) {
			ChunkData.Entity e = d.entity();
			this.sync.draw(d.surface(), new ChunkData.Entity(e.id(), e.proto(), e.x(), e.z(), dir, e.quality(), e.shape()));
		}
	}

	/** In an ordinary world a pump needs Minecraft's water before it, and the player is told so. */
	private static boolean dry(ServerPlayer player, int y, ChunkData.Entity e, Protos.EntityProto p) {
		if (!Shore.draws(p) || Shore.wet(player.level(), y, e)) {
			return false;
		}

		player.sendOverlayMessage(Component.literal("A pump needs still water in front of it").withStyle(ChatFormatting.GOLD));
		return true;
	}

	/** Nobody builds over somebody else, and the player is told who it is. */
	private static boolean taken(ServerPlayer player, int y, ChunkData.Entity e, Protos.EntityProto p) {
		Player other = Bodies.other(player.level(), player, y, e, p);

		if (other == null) {
			return false;
		}

		player.sendOverlayMessage(Component.literal(other.getPlainTextName() + " is standing there").withStyle(ChatFormatting.GOLD));
		return true;
	}

	/** Goes on with what waited for a surface. */
	private void opened(int surface) {
		String name = surface < this.protos.surfaces.size() ? this.protos.surfaces.get(surface).name() : "";
		List<Waiting> now = this.waiting.stream().filter(w -> w.surface.equals(name)).toList();
		this.waiting.removeAll(now);

		for (Waiting w : now) {
			ServerPlayer player = this.server.getPlayerList().getPlayer(w.player);

			if (player != null) {
				place(player, w.what);
			}
		}
	}

	private void build(ServerPlayer player, ByteBuffer b) {
		int surface = Short.toUnsignedInt(b.getShort());
		int proto = Short.toUnsignedInt(b.getShort());
		int x = b.getInt();
		int z = b.getInt();
		int dir = Byte.toUnsignedInt(b.get());
		int quality = Byte.toUnsignedInt(b.get());
		Protos.EntityProto p = this.protos.entity(proto);

		if (p == null || !near(player, surface, x / 256.0, z / 256.0, Math.max(p.w(), p.h()) / 2.0)) {
			return;
		}

		// Past the edge of what has been explored there are hills and seas the core has never heard of.
		if (Surfaces.sheet(surface) == null && chunk(surface, x >> 13, z >> 13).data().tile(x >> 8, z >> 8) == Layout.TILE_NONE && this.rules.planet(surface) != Planet.SPACE) {
			player.sendOverlayMessage(Component.literal("Nobody has surveyed this land yet").withStyle(ChatFormatting.GOLD));
			return;
		}

		ChunkData.Entity e = new ChunkData.Entity(-1, proto, x, z, dir, quality, 0);

		if (!Obstacles.clear(player.level(), Surfaces.partY(surface), e, p, (tx, tz) -> at(surface, tx, tz) != null)) {
			player.sendOverlayMessage(Component.literal(reason(Layout.REJECT_BLOCKED)).withStyle(ChatFormatting.GOLD));
			return;
		}

		if (Surfaces.sheet(surface) != null && dry(player, Surfaces.partY(surface), e, p) || taken(player, Surfaces.partY(surface), e, p)) {
			return;
		}

		// The core must know what is so here before it is asked to build.
		this.sync.touch(surface, e.minX(p), e.minZ(p), e.width(p), e.depth(p));
		this.sync.tell(surface);

		if (p.entityClass() == Layout.CLASS_DRILL) {
			this.sync.prospect(surface, e, p.variant());
		} else if (Shore.draws(p)) {
			this.sync.draw(surface, e);
		}

		Ledger.Stack cost = null;

		// Creative players build for free, as with any block.
		if (!player.hasInfiniteMaterials()) {
			for (int i = 0; i < this.protos.items.size() && cost == null; i++) {
				if (this.protos.items.get(i).places() == proto && this.purse.take(player, i, quality, 1, false) == 1) {
					cost = new Ledger.Stack(i, quality, 1);
				}
			}

			if (cost == null) {
				// Their side shows something that is not there, as when a screen closes just as the bag changes.
				player.containerMenu.sendAllDataToRemote();
				return;
			}
		}

		// The force is not the client's to choose.
		carry(player, Action.build(surface, proto, x, z, dir, quality, forceOf(player)), cost, false);
	}

	/** The one place a player's side is decided. */
	private int forceOf(ServerPlayer player) {
		return this.world.playerForce(this.players.id(player));
	}

	private void put(ServerPlayer player, int entity, int role, int slot, Ledger.Stack stack, boolean cursor) {
		if (stack.count() > 0) {
			carry(player, Action.putStack(entity, role, slot, stack.item(), stack.quality(), stack.count()), stack, cursor);
		}
	}

	/** Pushes an action whose items have already been taken from the player. */
	private void carry(ServerPlayer player, Action action, Ledger.@Nullable Stack stack, boolean cursor) {
		int seq = send(player, action);

		if (stack == null) {
			return;
		}

		this.ledger.hold(this.players.id(player), seq, this.world.now(), stack, cursor);

		if (seq < 0) {
			this.ledger.onRejected(this.players.id(player), seq);
		}
	}

	/** Tells the core of something that is so in the world, whoever did it. Server thread. */
	public void tell(Action action) {
		if (failure() == null && !this.world.pushAction(action.encode(0, Layout.HOST, this.nextSeq++))) {
			Throughput.LOG.warn("The core could not read what it was told (kind {})", action.kind());
		}
	}

	/** The action's sequence number, or -1 if the core would not even queue it. */
	private int send(ServerPlayer player, Action action) {
		int seq = this.nextSeq++;

		if (this.world.pushAction(action.encode(0, this.players.id(player), seq))) {
			return seq;
		}

		Throughput.LOG.warn("The core could not read an action (kind {}) from {}", action.kind(), player.getPlainTextName());
		return -1;
	}

	/** Shift-click: a whole stack goes where this machine can use it best. */
	public void quickPut(ServerPlayer player, int entity, ItemStack from) {
		EntityDetail d = entity(entity);
		Ledger.Stack stack = this.purse.read(from);
		int role = d == null || stack == null ? -1 : bestRole(d, stack.item());

		if (role >= 0 && !this.closing && failure() == null && mayTouch(player, entity)) {
			from.setCount(0);
			put(player, entity, role, Layout.ANY_SLOT, stack, false);
		}
	}

	private int bestRole(EntityDetail d, int item) {
		Protos.ItemProto p = this.protos.item(item);
		Protos.RecipeProto recipe = d.recipe() < 0 ? null : this.protos.recipes.get(d.recipe());

		if (d.inventory(Layout.ROLE_MAIN) != null) {
			return Layout.ROLE_MAIN;
		} else if (recipe != null && recipe.in().stream().anyMatch(i -> !i.fluid() && i.id() == item)) {
			return Layout.ROLE_INPUT;
		} else if (p.is(Layout.IF_MODULE) && d.inventory(Layout.ROLE_MODULES) != null) {
			return Layout.ROLE_MODULES;
		} else if (p.is(Layout.IF_FUEL) && d.inventory(Layout.ROLE_FUEL) != null) {
			return Layout.ROLE_FUEL;
		} else if (d.inventory(Layout.ROLE_ROBOTS) != null) {
			return Layout.ROLE_ROBOTS;
		}

		return d.inventory(Layout.ROLE_INPUT) != null ? Layout.ROLE_INPUT : -1;
	}

	/** The entity over a tile, or null. */
	public ChunkData.@Nullable Entity at(int surface, int x, int z) {
		return chunk(surface, x >> 5, z >> 5).entity(x, z);
	}

	/** The entity a block belongs to, or null. */
	public ChunkData.@Nullable Entity at(int surface, BlockPos block) {
		return at(surface, Scale.tile(block.getX()), Scale.tile(block.getZ()));
	}

	/** The entity a block belongs to in a level, whatever surface it is on, or null. */
	public ChunkData.@Nullable Entity at(Level level, BlockPos block) {
		int surface = Surfaces.at(level, block.getY(), s -> at(s, block) != null);
		return surface < 0 ? null : at(surface, block);
	}

	// ---- reads, any thread ----

	public Protos protos() {
		return this.protos;
	}

	public WorldSync sync() {
		return this.sync;
	}

	/**
	 * What stands in a sim chunk. May lag the core by the events not yet drained,
	 * each of which marks its chunk to be read and compared again.
	 */
	public Tiles chunk(int surface, int cx, int cz) {
		if (this.chunks.size() > CACHED_CHUNKS) {
			this.chunks.clear();
		}

		return this.chunks.computeIfAbsent(new ChunkKey(surface, cx, cz), k -> tiles(data(k.surface, k.cx, k.cz), k.surface));
	}

	/** The same as the core has it this moment. No event tells of ore as it dwindles, only of what is used up. */
	public Tiles read(int surface, int cx, int cz) {
		return tiles(this.world.queryChunk(surface, cx, cz), surface);
	}

	/** As the core told it when it was first asked for. */
	private ChunkData data(int surface, int cx, int cz) {
		if (this.data.size() > CACHED_CHUNKS) {
			this.data.clear();
		}

		return this.data.computeIfAbsent(new ChunkKey(surface, cx, cz), k -> this.world.queryChunk(k.surface, k.cx, k.cz));
	}

	private Tiles tiles(ChunkData data, int surface) {
		// Where there are craters, the pieces of their rims reach into the next chunk.
		if (this.rules.planet(surface) != Planet.VOLCANIC) {
			return new Tiles(data, this.protos);
		}

		List<ChunkData.Entity> over = new ArrayList<>();

		for (int i = 0; i < 9; i++) {
			if (i == 4) {
				continue;
			}

			for (ChunkData.Entity e : data(surface, data.cx + i % 3 - 1, data.cz + i / 3 - 1).entities) {
				Protos.EntityProto p = this.protos.entity(e.proto());
				Cliff c = p == null || p.entityClass() != Layout.CLASS_INERT ? null : Volume.of(p).cliff();

				if (c != null && c.rim() && over.stream().noneMatch(o -> o.id() == e.id()) && Arrays.stream(data.entities).noneMatch(o -> o.id() == e.id())) {
					over.add(e);
				}
			}
		}

		return new Tiles(data, this.protos, over);
	}

	/** The lie of the land in a sim chunk; as {@link #chunk}. */
	public Relief relief(int surface, int cx, int cz) {
		if (this.reliefs.size() > CACHED_CHUNKS) {
			this.reliefs.clear();
		}

		return this.reliefs.computeIfAbsent(new ChunkKey(surface, cx, cz), k -> {
			ChunkData[] around = new ChunkData[9];

			for (int i = 0; i < 9; i++) {
				around[i] = data(k.surface, k.cx + i % 3 - 1, k.cz + i / 3 - 1);
			}

			return this.rules.relief(around, k.surface);
		});
	}

	/** What natural ground follows from here. */
	public Terrain.Rules rules() {
		return this.rules;
	}

	/** Everything a machine's screen shows; null when it is gone. */
	public @Nullable EntityDetail entity(int entity) {
		return this.world.queryEntity(entity);
	}

	/** What the Alt view shows in a sim chunk, or null if that still has the sum {@code known}. */
	public @Nullable Marks marks(int surface, int cx, int cz, long known) {
		return this.world.queryMarks(surface, cx, cz, known);
	}

	/** The same for entities by id. */
	public @Nullable Marks marks(int[] ids, long known) {
		return this.world.queryMarksOf(ids, known);
	}

	/** See {@link NativeWorld#statistics}. Not for the threads that draw or tick. */
	public String statistics(String question) {
		return this.world.statistics(question);
	}

	/** The force a player belongs to, by name. */
	String force(ServerPlayer player) {
		int f = this.world.playerForce(this.players.id(player));
		return f < 0 || f >= this.protos.forces.size() ? "" : this.protos.forces.get(f).name();
	}

	public NativeWorld.Stats stats() {
		return this.stats;
	}

	public long checksum() {
		return this.world.checksum();
	}

	/** Views are read-only projections, so the local client may steer them. */
	public void setView(int view, int surface, int cx, int cz, int near, int far) {
		this.world.setView(view, surface, cx, cz, near, far);
	}

	public void copySections(int view, SectionFrame into) {
		this.world.copySections(view, into);
	}

	public void copyFrame(int view, Frame into) {
		this.world.copyFrame(view, into);
	}
}
