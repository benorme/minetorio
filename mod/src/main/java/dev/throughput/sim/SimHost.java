package dev.throughput.sim;

import com.google.gson.Gson;
import dev.throughput.CreativeTab;
import dev.throughput.Goods;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Frame;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Part;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.nat.Seen;
import dev.throughput.nat.WirePlaces;
import dev.throughput.world.Bodies;
import dev.throughput.world.Cliff;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Gallery;
import dev.throughput.world.Obstacles;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Planet;
import dev.throughput.world.Reach;
import dev.throughput.world.Relief;
import dev.throughput.world.Scale;
import dev.throughput.world.Shore;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Terrain;
import dev.throughput.world.Tiles;
import dev.throughput.world.Volume;
import dev.throughput.world.WorldSync;
import dev.throughput.world.SimMenu;
import java.io.IOException;
import java.nio.BufferUnderflowException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.locks.LockSupport;
import java.util.function.Consumer;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.item.ItemEntity;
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
public final class SimHost implements AutoCloseable, PartBlock.Finder {
	private static final long SECOND = 1_000_000_000L;
	private static final int RATE = 60;
	/** Fall further behind than this and the lost time is dropped. */
	private static final long MAX_LAG = SECOND / 4;

	private static volatile @Nullable SimHost active;
	private static volatile @Nullable String unopened;
	private static volatile @Nullable Component unread;
	private static volatile Consumer<String> unsavedListener = why -> {
	};

	private final MinecraftServer server;
	private final NativeWorld world;
	private volatile Protos protos;
	private final Goods goods;
	private final PlayerIds players;
	private final WorldSync sync;
	private final Clocks clocks;
	private final Thread thread;
	/** Sim chunks as last read, so that several readers cost the core one query. */
	private record ChunkKey(int surface, int cx, int cz) {
	}

	private record Sight(ChunkKey at, int side) {
	}

	private record Side(int player, int force) {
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
	/** How many sim chunks round their own a player sees: measured in the original. */
	private static final int SIGHT = 2;
	/** Where each player was, and on which side, when the core was last told what they see. */
	private final Map<UUID, Sight> looked = new HashMap<>();
	/** The side of each player who is here, for any thread. The clock's asks for them again, between two ticks. */
	private final Map<UUID, Side> sides = new ConcurrentHashMap<>();
	/** Builds that wait for the core to open the sheet they are on. */
	private final List<Waiting> waiting = new ArrayList<>();

	private record Waiting(UUID player, String surface, PlacePayload what, int since) {
	}

	/** Wall time at which sim tick 0 would have run: tick t is due at epoch + t/60 s. */
	private volatile long epoch;
	/** Begun by itself, and nobody has done anything with it yet: it takes no time and no place on the disk. */
	private volatile boolean asleep;
	/** Where its rules are from; null for a world from before that was kept. */
	private RuleBook.@Nullable About about;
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
	/** The form of the factory on the disk while that is an older one, which the next save has to keep; else 0. */
	private volatile int older;
	private List<String> news = List.of();

	private SimHost(MinecraftServer server, NativeWorld world, PlayerIds players) {
		this.server = server;
		this.world = world;
		this.players = players;
		this.protos = new Protos(world);
		this.goods = Goods.of(this.protos, CreativeTab.MOST);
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

	private static Path rulesFile(MinecraftServer server) {
		return saveFile(server).resolveSibling("rules.json");
	}

	/** Why the factory saved with this world is not running, for whoever plays here; null if all is well. */
	public static @Nullable String unopened() {
		return unopened;
	}

	/** Why a new world here has no rules though there are some on this computer; null if it has, or there are none. */
	public static @Nullable Component unread() {
		return unread;
	}

	/** True the first time on a computer that somebody plays without any rules on it. */
	public static boolean unheard() {
		return RuleBook.about() == null && RuleBook.first("no-rules");
	}

	/** No factory takes the place of one that could not be read, or the next save would be written over it. */
	private static void writable() throws IOException {
		if (unopened != null) {
			throw new IOException(unopened);
		}
	}

	/** Opens a file, whose rules are those of new worlds from now on. A snapshot opens as it is; anything else is for the importer. */
	private static NativeWorld read(Path file) throws IOException {
		writable();
		Names.load(file.resolve("locale.json"));
		NativeWorld world = file.toString().endsWith(".tps") ? stored(file) : NativeWorld.fromBundle(file.toString());
		RuleBook.keep(file, world);
		return world;
	}

	/**
	 * A stored world. What the rules of one of an older form lack comes from those on this computer, if it has any. That
	 * is decided here, by whoever has the world, and kept with it from its next save on.
	 */
	private static NativeWorld stored(Path file) throws IOException {
		int form = NativeWorld.form(file);

		if (form == 0) {
			return NativeWorld.load(file);
		}

		try (NativeWorld rules = RuleBook.rules()) {
			NativeWorld world = NativeWorld.load(file, rules);
			Throughput.LOG.info("The factory is of form {}, which is older than this version's. What its rules did not have yet:\n{}", form, world.told());
			return world;
		}
	}

	/** Opens a stored world as {@link #resume} does and lets it go again. An error says to a player why it does not open. */
	public static void tried(Path file) throws IOException {
		try (NativeWorld world = stored(file)) {
			Throughput.LOG.info("The factory opens, so its world can go on with this version");
		} catch (IOException e) {
			throw new IOException(why(String.valueOf(e.getMessage()).replace(file.toString(), "core.tps")), e);
		}
	}

	/** Replaces the running world. Call on the server thread. */
	public static SimHost open(MinecraftServer server, String bundle) throws IOException {
		// The core's own small world, for tests.
		if (bundle.equals("demo") || bundle.startsWith("demo#")) {
			writable();
			return start(server, NativeWorld.fromBundle(bundle), new PlayerIds(server), null);
		}

		Path file = file(bundle);
		return start(server, read(file), new PlayerIds(server), RuleBook.describe(file));
	}

	/** The file somebody means, or in plain words why it is none. */
	static Path file(String typed) throws IOException {
		String s = typed.strip();
		s = s.length() > 1 && s.startsWith("\"") && s.endsWith("\"") ? s.substring(1, s.length() - 1) : s;
		Path file;

		try {
			file = Path.of(s.startsWith("~/") ? System.getProperty("user.home") + s.substring(1) : s).toAbsolutePath().normalize();
		} catch (InvalidPathException e) {
			throw new IOException("That is not the name of a file: " + s);
		}

		boolean bundle = Files.isDirectory(file);

		if (!Files.exists(file)) {
			throw new IOException("There is no file " + file + ". " + WANTED);
		} else if (bundle && !Files.isRegularFile(file.resolve("manifest.json")) || !bundle && !file.toString().endsWith(".tps")) {
			throw new IOException(file + " is not a factory file. " + WANTED);
		}

		return file;
	}

	private static final String WANTED = "Give the whole path of a folder that was exported from Factorio, or of a file that ends in .tps.";

	/** Begins with nothing built: only the prototypes of a file, and with {@code researched} all open that can be. */
	public static SimHost begin(MinecraftServer server, String bundle, boolean researched) throws IOException {
		Path file = file(bundle);

		try (NativeWorld from = read(file)) {
			SimHost host = start(server, from.fresh(researched), new PlayerIds(server), RuleBook.describe(file));
			FactoryLand.begun(server, host);
			return host;
		}
	}

	/** Whether in a new factory in this world all is open from the start. See {@link NativeWorld#fresh}. */
	public static boolean researched(MinecraftServer server) {
		return server.getDefaultGameType().isCreative();
	}

	/**
	 * A new world begins by the rules on this computer, if there are any. Until somebody does something with it the core
	 * sleeps and nothing of it is saved, so that a world in which nobody builds stays as it would be without the mod.
	 */
	private static void begin(MinecraftServer server) {
		unread = null;

		try {
			NativeWorld world = RuleBook.open(researched(server));

			if (world != null) {
				SimHost host = start(server, world, new PlayerIds(server), RuleBook.about());
				host.asleep = true;
				FactoryLand.begun(server, host);
			}
		} catch (IOException e) {
			Throughput.LOG.error("The rules kept on this computer cannot be read", e);
			unread = Component.translatable("throughput.unread", Component.translatable("throughput.saves.button")).withStyle(ChatFormatting.GOLD);
		}
	}

	/** Resumes the world saved with this Minecraft save, or begins with nothing. */
	public static void resume(MinecraftServer server) {
		Path file = saveFile(server);
		unopened = null;

		// One that cannot be looked at is there all the same.
		if (Files.notExists(file)) {
			begin(server);
			return;
		}

		try {
			int form = NativeWorld.form(file);
			List<String> news = new ArrayList<>();

			if (form != 0) {
				news.add("This world is from an earlier version of Throughput and goes on in this one. As soon as it is saved, the factory as it was is kept in the world's folder, in throughput/"
						+ Keeping.folder(file, form).getFileName() + ". Once all is well you may delete that.");
			}

			PlayerIds players = PlayerIds.load(server, playersFile(server));

			if (players == null) {
				news.add("What players were still owed in this world, and where they stood, cannot be read. The file is kept as throughput/" + Keeping.damaged(playersFile(server)) + ".");
				players = new PlayerIds(server);
			}

			if (!Names.load(namesFile(server), RuleBook.names())) {
				news.add("The names of things in this world cannot be read, so some may be called something else. The file is kept as throughput/" + Keeping.damaged(namesFile(server)) + ".");
			}

			SimHost host = start(server, stored(file), players, RuleBook.about(rulesFile(server)));
			host.older = form;
			host.news = List.copyOf(news);
		} catch (IOException e) {
			Throughput.LOG.error("Could not resume the factory; its save is left untouched", e);
			unopened = why(String.valueOf(e.getMessage()).replace(file.toString(), "core.tps"));
		}
	}

	/** What a player is told, and what they can do. */
	private static String why(String why) {
		if (why.contains("newer snapshot version")) {
			return "The factory in this world was saved by a newer version of Throughput than this one, which cannot open it. Its save is left as it is. To go on with it, put the newer mod file back.";
		}

		if (why.contains("older snapshot version")) {
			return "The factory in this world was saved by a version of Throughput that is too old for this one to open. Its save is left as it is. To play, make a new world and open your factory there.";
		}

		// What the core says of a file that is cut off or not whole; the log has its words.
		if (why.contains("core.tps: Truncated") || why.contains("core.tps: Invalid(")) {
			return "The factory in this world cannot be opened, because the file it was saved in is damaged. Its save is left as it is. If you have a copy of this world, play that one; otherwise make a new world.";
		}

		return "The factory in this world cannot be opened (" + why + "). Its save is left as it is.";
	}

	/** What whoever plays here has to know about how this world was opened. */
	public List<String> news() {
		return this.news;
	}

	private static SimHost start(MinecraftServer server, NativeWorld world, PlayerIds players, RuleBook.@Nullable About about) {
		SimHost old = active;

		if (old != null) {
			old.quiesce();
		}

		shutdown();
		SimHost host = new SimHost(server, world, players);
		host.about = about;
		host.older = old == null ? 0 : old.older;
		Surfaces.bind(host.protos.surfaces);
		active = host;
		host.clocks.set(host.protos, host.ticks, true);
		host.sync.markAllLoaded();
		host.thread.start();
		server.getPlayerList().getPlayers().forEach(host::tellGoods);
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
		if (this.asleep) {
			return;
		}

		if (this.world.failure() != null) {
			Throughput.LOG.error("The factory has failed and was not saved; its last good save is kept");
			return;
		}

		// Before the copy: there is never more than one in memory.
		this.saver.await();

		try {
			NativeWorld.Copy copy = this.world.copy();
			Supplier<String> names = Names.saved();
			String players = this.players.saved(owed());
			Path core = saveFile(this.server);
			int form = this.older;
			this.saver.write(List.of(new Saver.Entry(core, f -> {
				if (form != 0) {
					Keeping.older(core, form, Files.getFileStore(core).getUsableSpace());
				}

				copy.write(f);
			}), new Saver.Entry(namesFile(this.server), f -> Files.writeString(f, names.get())),
					new Saver.Entry(playersFile(this.server), f -> Files.writeString(f, players)),
					new Saver.Entry(rulesFile(this.server), f -> Files.writeString(f, new Gson().toJson(this.about)))), copy::close);
		} catch (IOException e) {
			saved(e);
		}

		if (flush) {
			this.saver.await();
		}
	}

	/** With what is in players' hands half made: should the game not come to an end as it should, they get that back. */
	private List<Ledger.Debt> owed() {
		List<Ledger.Debt> all = new ArrayList<>(this.ledger.debts());
		this.hands.forEach((player, h) -> h.held().forEach((item, n) -> all.add(new Ledger.Debt(player, new Ledger.Stack(item, this.protos.baseQuality, n)))));
		return all;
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
			return;
		}

		this.older = 0;

		if (failedBefore) {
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
		List.copyOf(this.hands.keySet()).forEach(this::rest);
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
			if (this.asleep) {
				LockSupport.park(this);
				continue;
			}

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

			if (this.ticks % RATE == 0) {
				this.sides.replaceAll((k, s) -> new Side(s.player, this.world.playerForce(s.player)));
			}
		}
	}

	/** How often the core has gone on. */
	public long ticks() {
		return this.ticks;
	}

	/** Why the sim stopped for good, or null while it is fine. */
	public @Nullable String failure() {
		return this.world.failure();
	}

	/** The first thing somebody does with a factory that began by itself. Server thread. */
	private void wake() {
		if (this.asleep) {
			this.asleep = false;
			LockSupport.unpark(this.thread);
		}
	}

	/** Where the rules of this factory are from, or null if that is not known. */
	public RuleBook.@Nullable About about() {
		return this.about;
	}

	/** Fractional sim time for a render that starts now. */
	public double simTime() {
		return this.running ? (System.nanoTime() - this.epoch) * (double) RATE / SECOND : this.ticks;
	}

	// ---- server tick ----

	/** Drains events and patches blocks. Server thread, once per server tick. */
	public void serverTick() {
		if (this.asleep) {
			return;
		}

		// Before draining: then every event of earlier ticks is among those drained.
		long now = this.world.now();
		int n;

		while ((n = this.world.drainEvents(this.eventBuffer)) > 0) {
			SimEvent.decode(this.eventBuffer.asSlice(0, n), this::dispatch);
		}

		this.ledger.settle(now);
		handiwork();
		this.sync.flush();
		look();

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

	/** Tells the core what players come to see. It is asked of no client: the server knows where they are. */
	private void look() {
		for (ServerPlayer p : this.server.getPlayerList().getPlayers()) {
			int surface = Surfaces.of(p.level());

			if (surface < 0 || surface >= this.protos.surfaces.size()) {
				continue;
			}

			int side = this.sides.computeIfAbsent(p.getUUID(), k -> new Side(this.players.id(p), forceOf(p))).force;

			if (p.isSpectator()) {
				this.looked.remove(p.getUUID());
				continue;
			}

			Sight sight = new Sight(new ChunkKey(surface, Scale.chunk(p.getBlockX()), Scale.chunk(p.getBlockZ())), side);

			if (!sight.equals(this.looked.put(p.getUUID(), sight))) {
				tell(Action.see(surface, side, sight.at.cx, sight.at.cz, SIGHT));
			}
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
		wake();
		rememberPlaces();
		ServerLevel level = this.server.getLevel(Surfaces.dimension(surface));
		PlayerIds.Place at = this.players.place(player, surface);
		Protos.SurfaceProto s = this.protos.surfaces.get(surface);
		Vec3 pos = at == null ? new Vec3(Scale.blocks(s.spawnX() + 0.5), Surfaces.PART_Y + 1, Scale.blocks(s.spawnZ() + 0.5)) : new Vec3(Scale.blocks(at.x()), at.y(), Scale.blocks(at.z()));
		player.teleport(new TeleportTransition(level, pos, Vec3.ZERO, at == null ? 180 : at.yaw(), at == null ? 20 : at.pitch(),
				TeleportTransition.DO_NOTHING));
	}

	// ---- by hand ----

	/** By player id; none for those who do nothing. */
	private final Map<Integer, Handiwork> hands = new HashMap<>();
	/** What each force can make by hand, as last read. Research changes it. */
	private final Map<Integer, Set<Integer>> byHand = new HashMap<>();

	private Handiwork.Hands handsOf(int player) {
		return new Handiwork.Hands() {
			@Override
			public void take(int item, int count) {
				SimHost.this.purse.take(SimHost.this.players.player(player), item, SimHost.this.protos.baseQuality, count, false);
			}

			@Override
			public void give(int item, int count) {
				SimHost.this.ledger.onGive(player, new Ledger.Stack(item, SimHost.this.protos.baseQuality, count));
			}

			@Override
			public void made(int recipe) {
				ServerPlayer p = SimHost.this.players.player(player);

				if (p != null) {
					send(p, Action.handmade(Surfaces.at(p.level(), p.getBlockY(), s -> true), recipe, SimHost.this.protos.baseQuality, 1));
				}
			}
		};
	}

	/** What a player asked of their hands. */
	public void hand(ServerPlayer player, HandPayload ask) {
		if (this.closing || failure() != null || player.isSpectator() || player.isDeadOrDying()) {
			return;
		}

		int id = this.players.id(player);
		int force = forceOf(player);

		Supplier<Handiwork.Book> book = () -> Handiwork.Book.of(this.protos, this.byHand.computeIfAbsent(force, f -> {
			ForceDetail d = this.world.queryForce(f);
			return d == null ? Set.of() : d.byHand();
		}));

		if (ask.what() == HandPayload.MAKE && ask.which() < this.protos.recipes.size()) {
			wake();
			this.hands.computeIfAbsent(id, k -> new Handiwork()).begin(book.get(), ask.which(), ask.times(), this.purse.stock(player), handsOf(id));
		} else if (ask.what() == HandPayload.DROP && this.hands.containsKey(id)) {
			if (ask.times() == 0) {
				this.hands.get(id).end(ask.which(), handsOf(id));
			} else {
				this.hands.get(id).less(book.get(), ask.which(), ask.times(), handsOf(id));
			}
		}

		show(player, id, force);
	}

	private void show(ServerPlayer player, int id, int force) {
		Handiwork h = this.hands.get(id);

		if (ServerPlayNetworking.canSend(player, HandsPayload.TYPE)) {
			ServerPlayNetworking.send(player, new HandsPayload(force, h == null ? List.of() : h.shown()));
		}
	}

	private void handiwork() {
		if (this.hands.isEmpty() || this.closing || failure() != null) {
			return;
		}

		for (Iterator<Map.Entry<Integer, Handiwork>> it = this.hands.entrySet().iterator(); it.hasNext();) {
			Map.Entry<Integer, Handiwork> e = it.next();
			ServerPlayer player = this.players.player(e.getKey());

			if (player == null || player.isDeadOrDying()) {
				continue;
			}

			boolean done = e.getValue().work(this.protos.recipes, RATE / 20, handsOf(e.getKey()));

			if (e.getValue().idle()) {
				it.remove();
			}

			if (done || this.server.getTickCount() % 4 == 0) {
				show(player, e.getKey(), forceOf(player));
			}
		}
	}

	/** Puts down what a player is making; they get what it is made of. */
	private void rest(int player) {
		Handiwork h = this.hands.remove(player);

		if (h != null) {
			h.held().forEach(handsOf(player)::give);
		}
	}

	/** A player goes, and may not be able to take anything any more. */
	public void left(ServerPlayer player) {
		this.looked.remove(player.getUUID());
		this.sides.remove(player.getUUID());
		Handiwork h = this.hands.remove(this.players.id(player));

		if (h != null) {
			h.held().forEach((item, n) -> this.ledger.owe(this.players.id(player), new Ledger.Stack(item, this.protos.baseQuality, n)));
		}
	}

	/** Pays what the core owes a player who was away, or dead. */
	public void joined(ServerPlayer player) {
		this.ledger.joined(this.players.id(player));
		tellGoods(player);

		if (FactoryLand.wild(FactoryLand.SURFACE)) {
			outfit(player);
		}
	}

	/** Whoever plays at this computer has it all at hand. */
	private void tellGoods(ServerPlayer player) {
		if (!this.server.isSingleplayerOwner(player.nameAndId()) && ServerPlayNetworking.canSend(player, GoodsPayload.TYPE)) {
			ServerPlayNetworking.send(player, GoodsPayload.of(this.goods));
		}
	}

	/** Gives a player what one begins with on an empty land, once. */
	private void outfit(ServerPlayer player) {
		int id = this.players.id(player);

		if (researched(this.server) || player.isDeadOrDying() || !this.players.outfit(id)) {
			return;
		}

		FactoryLand.OUTFIT.forEach((name, count) -> {
			int item = this.protos.itemId(name);

			if (item >= 0) {
				this.purse.give(id, new Ledger.Stack(item, this.protos.qualityId(null), count), false);
			}
		});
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

			// Players may be waiting on a meadow that was laid before it was there.
			if (Surfaces.of(Level.OVERWORLD) == s.surface()) {
				this.sync.markAllLoaded();
				this.server.getPlayerList().getPlayers().forEach(this::outfit);
			}

			opened(s.surface());
		}
		case SimEvent.TilesChanged t -> this.sync.onTiles(t.surface(), t.cx(), t.cz());
		case SimEvent.GiveItems g -> this.ledger.onGive(g.player(), new Ledger.Stack(g.item(), g.quality(), g.count()));
		case SimEvent.Rejected r -> {
			this.ledger.onRejected(r.player(), r.seq());
			ServerPlayer player = this.players.player(r.player());

			if (player != null) {
				player.sendOverlayMessage(Component.literal(reason(r.reason())).withStyle(ChatFormatting.GOLD));
			} else if (r.player() == Layout.HOST) {
				Throughput.LOG.warn("The core refused what it was told of this world: {}", reason(r.reason()));

				// Rules of a game with other mods may lack some of what the land is made of.
				if (FactoryLand.is(this.server) && this.protos.surfaces.isEmpty()) {
					tellAll(Component.literal("The land of this world cannot be made by these rules: they lack some of its ground. It stays a plain meadow").withStyle(ChatFormatting.GOLD));
				}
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
			this.byHand.remove(r.force());
			finished(r);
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
		case SimEvent.PlansChanged p -> {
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

	private void finished(SimEvent.ResearchFinished r) {
		Protos.TechProto t = this.protos.techs.get(r.tech());

		for (ServerPlayer p : this.server.getPlayerList().getPlayers()) {
			if (forceOf(p) == r.force()) {
				p.sendSystemMessage(Component.literal("Researched: ").withStyle(ChatFormatting.GRAY).append(Names.of(Names.Kind.TECHNOLOGY, t.name()).copy().withStyle(ChatFormatting.AQUA)));
			}
		}
	}

	private static String reason(int reason) {
		return switch (reason) {
		case Layout.REJECT_NO_ENTITY -> "It is gone";
		case Layout.REJECT_NO_SURFACE -> "There is no such surface";
		case Layout.REJECT_BAD_PROTO -> "The factory does not know that";
		case Layout.REJECT_BLOCKED -> "Something is in the way";
		case Layout.REJECT_UNSUPPORTED -> "That cannot be done here";
		case Layout.REJECT_BAD_RECIPE -> "This machine cannot make that";
		case Layout.REJECT_FLUID_MIX -> "That would mix two fluids";
		case Layout.REJECT_NO_TRACK -> "It needs track here, and enough of it";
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

		return p.entityClass() == Layout.CLASS_TRACK || p.name().contains("rail") ? e.widened(Math.max(p.w(), p.h()) + 4) : e.snapped(p);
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

	/** How far from a machine's edge a player may be to work it, in tiles: further than one reaches, as both sides see the player elsewhere for a moment. */
	private static final double REACH = 10;

	/** The same for somebody whose arm another mod or a command has made longer. */
	private static double reach(Player player) {
		return Math.max(REACH, Scale.tiles(Reach.far(player)) + 1);
	}

	/** The place and radius are in tiles. */
	private static boolean near(Player player, int surface, double x, double z, double radius) {
		double dx = Math.max(0, Math.abs(Scale.tiles(player.getX()) - x) - radius);
		double dz = Math.max(0, Math.abs(Scale.tiles(player.getZ()) - z) - radius);
		double dy = Scale.tiles(player.getEyeY() - Surfaces.partY(surface));
		return Surfaces.dimension(surface) == player.level().dimension() && dx * dx + dy * dy + dz * dz <= reach(player) * reach(player);
	}

	/** Whether a place is near enough, however high or low the player is. In tiles. */
	private static boolean over(Player player, int surface, double x, double z) {
		return Surfaces.dimension(surface) == player.level().dimension() && Math.hypot(Scale.tiles(player.getX()) - x, Scale.tiles(player.getZ()) - z) <= reach(player);
	}

	/** The same on both sides, so that a screen can tell what would be refused. */
	public static boolean inReach(Player player, int surface, ChunkData.Entity e, Protos.EntityProto p) {
		return near(player, surface, e.x() / 256.0, e.z() / 256.0, Math.max(p.w(), p.h()) / 2.0);
	}

	/** Of a tile. */
	public static boolean inReach(Player player, int surface, int x, int z) {
		return near(player, surface, x + 0.5, z + 0.5, 0.5);
	}

	/** Whether the player is by the entity, which must still exist. */
	public boolean mayTouch(ServerPlayer player, int entity) {
		EntityDetail d = entity(entity);
		Protos.EntityProto p = d == null ? null : this.protos.entity(d.entity().proto());
		return p != null && inReach(player, d.surface(), d.entity(), p);
	}

	/** Whether something planned is by the player and is their own side's. */
	private boolean reaches(ServerPlayer player, int ghost) {
		int force = forceOf(player);
		int x = (int) Math.floor(Scale.tiles(player.getX()));
		int z = (int) Math.floor(Scale.tiles(player.getZ()));
		int far = (int) Math.ceil(reach(player));

		for (int surface : surfaces(player)) {
			for (int cz = z - far >> 5; cz <= z + far >> 5; cz++) {
				for (int cx = x - far >> 5; cx <= x + far >> 5; cx++) {
					for (Planned.Ghost g : planned(surface, cx, cz).ghosts()) {
						Protos.EntityProto p = this.protos.entity(g.entity().proto());

						if (g.entity().id() == ghost) {
							return g.force() == force && p != null && inReach(player, surface, g.entity(), p);
						}
					}
				}
			}
		}

		return false;
	}

	/** Those the player's level has: its own, or that of each of its sheets. */
	private static int[] surfaces(ServerPlayer player) {
		int own = Surfaces.of(player.level());
		return own >= 0 ? new int[] {own} : Surfaces.in(player.level()).stream().mapToInt(Surfaces.Sheet::surface).toArray();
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
			case Layout.AC_LAY_FLOOR -> layFloor(player, b);
			case Layout.AC_TAKE_FLOOR -> {
				int surface = Short.toUnsignedInt(b.getShort());
				List<Action.Spot> on = spots(player, surface, b);

				if (!on.isEmpty()) {
					send(player, Action.takeFloor(surface, on));
				}
			}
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
					Layout.AC_SET_SCHEDULE, Layout.AC_SET_TRAIN_MANUAL, Layout.AC_SEND_TRAIN, Layout.AC_PART_TRAIN, Layout.AC_JOIN_TRAIN,
					Layout.AC_SET_PRIORITY, Layout.AC_LAUNCH_ROCKET, Layout.AC_SET_SILO, Layout.AC_DROP_CARGO,
					Layout.AC_SET_SPACE_REQUESTS, Layout.AC_SET_COLLECTOR,
					Layout.AC_SORT, Layout.AC_FLUSH, Layout.AC_SET_COLOUR -> {
				if (mayTouch(player, b.getInt())) {
					send(player, action);
				}
			}
			case Layout.AC_CANCEL_GHOST -> {
				if (reaches(player, b.getInt())) {
					send(player, action);
				}
			}
			case Layout.AC_COPY_SETTINGS -> {
				// The one they come from may be far away by now; the core sees to it that it is their own side's.
				b.getInt();

				if (mayTouch(player, b.getInt())) {
					send(player, action);
				}
			}
			case Layout.AC_SET_PLATFORM_SCHEDULE, Layout.AC_SET_PLATFORM_PAUSED, Layout.AC_SEND_PLATFORM -> {
				// They name the platform, and are given at its hub.
				EntityDetail hub = player.containerMenu instanceof SimMenu m && mayTouch(player, m.entity) ? entity(m.entity) : null;
				Part.Ship ship = hub == null ? null : hub.part(Part.SHIP);

				if (ship != null && ship.id() == b.getInt()) {
					send(player, action);
				}
			}
			case Layout.AC_CREATE_PLATFORM -> {
				// Asked for at a silo, for the place it stands at.
				EntityDetail silo = player.containerMenu instanceof SimMenu m && mayTouch(player, m.entity) ? entity(m.entity) : null;
				Part.Silo s = silo == null ? null : silo.part(Part.SILO);

				if (s != null && Byte.toUnsignedInt(b.get()) == forceOf(player) && s.place() >= 0 && Short.toUnsignedInt(b.getShort()) == s.place()) {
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

	/** How far round them a player gathers, in tiles, as in the original; and how high above belts they may be, in blocks: they may walk on them, and jump. */
	private static final double ARM = 1;
	private static final double ABOVE = 2;
	/** When each player gathered last: once a tick is enough, whatever their game sends. */
	private final Map<UUID, Integer> gathered = new HashMap<>();

	/** Into the bag with what lies round a player: off the ground as the game has it for who walks over it, and off belts, which the core hands over. */
	public void gather(ServerPlayer player) {
		int now = this.server.getTickCount();
		Integer last = this.gathered.put(player.getUUID(), now);

		if (this.closing || failure() != null || player.isSpectator() || !player.isAlive() || last != null && last == now) {
			return;
		}

		// What finds no room would lie on the ground again.
		if (player.getInventory().getFreeSlot() < 0) {
			player.sendOverlayMessage(Component.literal("There is no room in your bag").withStyle(ChatFormatting.GOLD));
			return;
		}

		ServerLevel level = player.level();

		for (ItemEntity e : level.getEntitiesOfClass(ItemEntity.class, player.getBoundingBox().inflate(Scale.blocks(ARM), 1, Scale.blocks(ARM)))) {
			e.playerTouch(player);
		}

		int own = Surfaces.of(level);

		for (int surface : own >= 0 ? new int[] {own} : Surfaces.in(level).stream().mapToInt(Surfaces.Sheet::surface).toArray()) {
			double up = player.getY() - Surfaces.partY(surface);

			if (up > -1 && up < ABOVE) {
				send(player, Action.gather(surface, (int) Math.floor(Scale.tiles(player.getX()) * Layout.FX), (int) Math.floor(Scale.tiles(player.getZ()) * Layout.FX),
						(int) (ARM * Layout.FX)));
			}
		}
	}

	/** A build in an ordinary world. The level it is on becomes a surface of the core with the first machine that fits there. */
	public void place(ServerPlayer player, PlacePayload what) {
		ServerLevel level = player.level();
		String name = Surfaces.name(level.dimension(), what.y());

		if (this.closing || failure() != null || player.isSpectator() || Surfaces.of(level) >= 0 || level.dimension() == Gallery.DIMENSION) {
			return;
		}

		Protos.EntityProto p = this.protos.entity(what.proto());

		if (p != null && p.letGo()) {
			// Whichever height it is given: the core finds it a roboport on any of them.
			Surfaces.Sheet to = Surfaces.in(level).stream().min(Comparator.comparingInt(h -> Math.abs(h.y() - what.y()))).orElse(null);

			if (to == null) {
				player.sendOverlayMessage(Component.literal("No robot can fly here before something of your factory stands in this world").withStyle(ChatFormatting.GOLD));
			} else {
				push(player, Action.build(to.surface(), what.proto(), what.x(), what.z(), 0, what.quality(), 0), false);
			}

			return;
		}

		for (Surfaces.Sheet s : Surfaces.in(level)) {
			if (s.y() == what.y()) {
				push(player, Action.build(s.surface(), what.proto(), what.x(), what.z(), what.dir(), what.quality(), 0), false);
				return;
			}
		}

		double dy = Scale.tiles(player.getEyeY() - what.y());

		if (p == null || what.y() <= level.getMinY() || what.y() > level.getMaxY() || Math.abs(dy) > reach(player) || this.protos.surfaces.size() >= Surfaces.MOST
				|| Math.hypot(Scale.tiles(player.getX()) - what.x() / 256.0, Scale.tiles(player.getZ()) - what.z() / 256.0) > reach(player) + Math.max(p.w(), p.h())) {
			return;
		}

		if (p.entityClass() == Layout.CLASS_STOCK) {
			// Nor does a carriage: there can be no track.
			player.sendOverlayMessage(Component.literal(reason(Layout.REJECT_NO_TRACK)).withStyle(ChatFormatting.GOLD));
			return;
		}

		if (p.entityClass() == Layout.CLASS_STOCK) {
			// Nor does a carriage: there can be no track.
			player.sendOverlayMessage(Component.literal(reason(Layout.REJECT_NO_TRACK)).withStyle(ChatFormatting.GOLD));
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

		// A robot flies: how high the ground is where it is let go is nothing to it, nor whether anybody has surveyed it.
		if (p == null || !(p.letGo() ? over(player, surface, x / 256.0, z / 256.0) : near(player, surface, x / 256.0, z / 256.0, Math.max(p.w(), p.h()) / 2.0))) {
			return;
		}

		// Past the edge of what has been explored there are hills and seas the core has never heard of.
		if (!p.letGo() && Surfaces.sheet(surface) == null && chunk(surface, x >> 13, z >> 13).data().tile(x >> 8, z >> 8) == Layout.TILE_NONE && this.rules.planet(surface) != Planet.SPACE) {
			player.sendOverlayMessage(Component.literal("Nobody has surveyed this land yet").withStyle(ChatFormatting.GOLD));
			return;
		}

		ChunkData.Entity e = new ChunkData.Entity(-1, proto, x, z, dir, quality, 0);

		if (!p.letGo() && !Obstacles.clear(player.level(), Surfaces.partY(surface), e, p, (tx, tz) -> at(surface, tx, tz) != null)) {
			player.sendOverlayMessage(Component.literal(reason(Layout.REJECT_BLOCKED)).withStyle(ChatFormatting.GOLD));
			return;
		}

		if (!p.letGo() && (Surfaces.sheet(surface) != null && dry(player, Surfaces.partY(surface), e, p) || taken(player, Surfaces.partY(surface), e, p))) {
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

			if (cost == null && p.entityClass() == Layout.CLASS_TRACK && p.given() > 0) {
				// No item places a bend of its own: it is made of as many as one gets for it.
				int n = this.purse.take(player, p.gives(), quality, p.given(), false);

				if (n == p.given()) {
					cost = new Ledger.Stack(p.gives(), quality, n);
				} else if (n > 0) {
					this.purse.give(this.players.id(player), new Ledger.Stack(p.gives(), quality, n), false);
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

	/** See {@link NativeWorld#queryCopying}. Any thread; may wait for a tick. */
	public int copying(int from, int to) {
		return this.world.queryCopying(from, to);
	}

	/** See {@link NativeWorld#queryWiring}. Any thread; may wait for a tick. */
	public @Nullable WirePlaces wiring(int kind, int from, int to) {
		return this.world.queryWiring(kind, from, to);
	}

	/** One item to a tile. What the core does not lay it gives back. */
	private void layFloor(ServerPlayer player, ByteBuffer b) {
		int surface = Short.toUnsignedInt(b.getShort());
		int item = Short.toUnsignedInt(b.getShort());
		int quality = Byte.toUnsignedInt(b.get());
		int turns = Byte.toUnsignedInt(b.get());
		List<Action.Spot> on = spots(player, surface, b);
		on.removeIf(s -> Bodies.buried(player.level(), s.x(), s.z()));
		Ledger.Stack cost = null;

		if (!player.hasInfiniteMaterials()) {
			int n = this.purse.take(player, item, quality, on.size(), false);
			on = on.subList(0, n);
			cost = new Ledger.Stack(item, quality, n);
		}

		if (!on.isEmpty()) {
			carry(player, Action.layFloor(surface, item, quality, turns, on), cost, false);
		}
	}

	/** The tiles an action names, of those that the player reaches. */
	private static List<Action.Spot> spots(ServerPlayer player, int surface, ByteBuffer b) {
		int n = b.getInt();
		List<Action.Spot> out = new ArrayList<>();

		for (int i = 0; i < n && i < Layout.FLOORS_AT_ONCE; i++) {
			Action.Spot s = new Action.Spot(b.getInt(), b.getInt());

			if (inReach(player, surface, s.x(), s.z())) {
				out.add(s);
			}
		}

		return out;
	}

	/** What a player's side has seen of a surface: all that a map may show them. */
	public Seen seen(ServerPlayer player, int surface) {
		return this.world.querySeen(forceOf(player), surface);
	}

	/** The same from any thread but the server's; null for a player who is not here. */
	public @Nullable Seen seen(UUID player, int surface) {
		Side side = this.sides.get(player);
		return side == null ? null : this.world.querySeen(side.force, surface);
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
		wake();

		if (failure() == null && !this.world.pushAction(action.encode(0, Layout.HOST, this.nextSeq++))) {
			Throughput.LOG.warn("The core could not read what it was told (kind {})", action.kind());
		}
	}

	/** The action's sequence number, or -1 if the core would not even queue it. */
	private int send(ServerPlayer player, Action action) {
		int seq = this.nextSeq++;
		wake();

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
	@Override
	public ChunkData.@Nullable Entity at(int surface, BlockPos block) {
		return at(surface, Scale.tile(block.getX()), Scale.tile(block.getZ()));
	}

	/** The entity a block belongs to in a level, whatever surface it is on, or null. */
	public ChunkData.@Nullable Entity at(Level level, BlockPos block) {
		int surface = Surfaces.at(level, block.getY(), s -> at(s, block) != null);
		return surface < 0 ? null : at(surface, block);
	}

	// ---- reads, any thread ----

	@Override
	public Protos protos() {
		return this.protos;
	}

	public Goods goods() {
		return this.goods;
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

	/** The same, without what reaches in from the chunks round it, and nothing of it is kept: for a map, which goes through them all. */
	public Tiles bare(int surface, int cx, int cz) {
		return new Tiles(this.world.queryChunk(surface, cx, cz), this.protos);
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

	/** What a force knows; null when there is no such force. */
	public @Nullable ForceDetail force(int force) {
		return this.world.queryForce(force);
	}

	/** What is to be built and taken away in a sim chunk, as the core has it this moment. Any thread; may wait for a tick. */
	public Planned planned(int surface, int cx, int cz) {
		return this.world.queryPlanned(surface, cx, cz);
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

	/** The number of the force a player belongs to. */
	public int force(ServerPlayer player) {
		return forceOf(player);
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
