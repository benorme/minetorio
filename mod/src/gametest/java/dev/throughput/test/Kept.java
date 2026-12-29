package dev.throughput.test;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import dev.throughput.Throughput;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.test.mixin.MinecraftServerAccessor;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.BooleanSupplier;
import java.util.stream.IntStream;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.minecraft.client.InactivityFpsLimit;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.AlertScreen;
import net.minecraft.client.gui.screens.BackupConfirmScreen;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.PauseScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/**
 * Whether the statistics are there again after leaving a world, after ending the game, and after a game that was killed:
 * {@code ./gradlew kept [-Pworld=<file.tps>]}. The game is started four times, as a player has it. The first time plays in each world,
 * leaves it, opens it again, and is quit in the middle of the last. The second time opens them all, lets the game save by itself in one,
 * plays on and is killed. The third time looks at what is left, and is killed while it writes a save. The fourth finds the save before
 * that one, and can save again. What the core answers to every question there is, over every span,
 * is written down when a world is saved and compared when it opens, before a tick has run.
 */
public final class Kept implements ClientModInitializer {
	private static final String PART = System.getProperty("throughput.kept");
	private static final Path NOTES = Path.of(System.getProperty("throughput.kept.notes", "kept"));
	private static final String FACTORY = System.getProperty("throughput.kept.world");
	private static final List<String> KINDS = List.of("items", "fluids", "machines", "kills", "science", "pollution", "power");
	private static final List<String> SPANS = List.of("5s", "1m", "10m", "1h", "10h", "50h", "250h", "1000h", "all");
	/** By name: what opens it, or nothing for a new world by the rules of the one before; and what has to be counted there. */
	private static final Map<String, World> WORLDS = new TreeMap<>();

	private record World(String file, List<String> counted) {
	}

	private final List<Step> steps = new ArrayList<>();
	private int at;
	private int waited;
	private String world = "";
	/** What to call the answers of the next save, or null for one that is not looked at. */
	private volatile String note;
	/** As a world is left there may be more than one save: the last counts. */
	private volatile boolean leaving;
	private volatile boolean noted;
	/** What the answers at the next opening must be. */
	private volatile String expected;
	private volatile boolean compared;
	private volatile Throwable wrong;

	/** {@code done} is asked every tick after {@code begin}, for at most so many seconds. */
	private record Step(String what, int seconds, Runnable begin, BooleanSupplier done) {
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void log(String text, Object... args) {
		Throughput.LOG.info("KEPT " + PART + ": " + text, args);
	}

	@Override
	public void onInitializeClient() {
		if (PART == null) {
			return;
		}

		WORLDS.put("figures", new World(System.getProperty("throughput.kept.figures"), List.of("items", "fluids", "machines", "kills", "pollution", "power")));
		WORLDS.put("new", new World(null, List.of("machines", "items")));

		if (FACTORY != null) {
			WORLDS.put("factory", new World(FACTORY, List.of("items", "fluids", "power")));
		}

		// Before the mod's own listener the world stands still, so that the answers are of the tick it was saved in.
		ServerLifecycleEvents.SERVER_STARTED.addPhaseOrdering(Throughput.id("before"), Event.DEFAULT_PHASE);
		ServerLifecycleEvents.SERVER_STARTED.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("after"));
		ServerLifecycleEvents.SERVER_STARTED.register(Throughput.id("before"), Kept::freeze);
		ServerLifecycleEvents.SERVER_STARTED.register(Throughput.id("after"), s -> guarded(() -> {
			opened();
			s.tickRateManager().setFrozen(false);
		}));
		ServerLifecycleEvents.AFTER_SAVE.addPhaseOrdering(Throughput.id("before"), Event.DEFAULT_PHASE);
		ServerLifecycleEvents.AFTER_SAVE.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("after"));
		ServerLifecycleEvents.AFTER_SAVE.register(Throughput.id("before"), (s, flush, force) -> guarded(() -> saving(s)));
		ServerLifecycleEvents.AFTER_SAVE.register(Throughput.id("after"), (s, flush, force) -> s.tickRateManager().setFrozen(false));
		ClientTickEvents.END_CLIENT_TICK.register(this::tick);
	}

	/** What goes wrong on the server's thread ends the test and not only the server. */
	private void guarded(Runnable what) {
		try {
			what.run();
		} catch (Throwable t) {
			this.wrong = t;
		}
	}

	// ---- what the core says ----

	private static JsonObject ask() {
		SimHost host = SimHost.active();
		JsonObject all = new JsonObject();
		all.addProperty("tick", host.ticks());

		for (String kind : KINDS) {
			for (String span : SPANS) {
				String q = "kind=" + kind + "&span=" + span + "&points=1" + (kind.equals("items") ? "&quality=each" : "");
				all.addProperty(q, host.statistics(q));
			}
		}

		return all;
	}

	/** Before the copy is made that goes to the disk: nothing moves until then. */
	private void saving(MinecraftServer s) {
		String name = this.note;

		if (name == null || SimHost.active() == null) {
			return;
		}

		freeze(s);
		settle();
		write(name, ask());
		this.note = this.leaving ? name : null;
		this.noted = true;
		log("{} is saved at tick {}", name, SimHost.active().ticks());
	}

	/** The core asks the manager whether to run, and that takes a freeze over only in its next tick, which does not come while the server saves. */
	private static void freeze(MinecraftServer s) {
		s.tickRateManager().setFrozen(true);
		s.tickRateManager().tick();
	}

	/** The core may be in the middle of a tick. */
	private static void settle() {
		int tries = 0;

		for (long last = -1; last != SimHost.active().ticks();) {
			check(tries++ < 100, "the core stands still while the world is saved");
			last = SimHost.active().ticks();

			try {
				Thread.sleep(100);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}
	}

	private void opened() {
		String name = this.expected;

		if (name == null) {
			return;
		}

		check(SimHost.active() != null, "the factory of " + this.world + " must be there: " + SimHost.unopened());
		JsonObject before = read(name);
		JsonObject now = ask();
		check(before.keySet().equals(now.keySet()), "the same questions");

		for (String q : before.keySet()) {
			check(before.get(q).equals(now.get(q)), this.world + ", " + q + ": when it was saved " + before.get(q) + ", and now " + now.get(q));
		}

		for (String kind : WORLDS.get(this.world).counted) {
			check(counted(now, kind, "all") > 0, "there must be something to keep: " + kind + " in " + this.world);
		}

		log("{} opens as it was saved: {} answers the same, at tick {}", this.world, before.size() - 1, before.get("tick"));
		this.compared = true;
	}

	/** How many things of a kind there are figures of. */
	private static int counted(JsonObject answers, String kind, String span) {
		String q = answers.keySet().stream().filter(k -> k.startsWith("kind=" + kind + "&span=" + span + "&")).findFirst().orElseThrow();
		return new Gson().fromJson(answers.get(q).getAsString(), JsonObject.class).getAsJsonArray("rows").size();
	}

	private static void write(String name, JsonObject what) {
		try {
			Files.createDirectories(NOTES);
			Files.writeString(NOTES.resolve(name + ".json"), new Gson().toJson(what));
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private static JsonObject read(String name) {
		try {
			return new Gson().fromJson(Files.readString(NOTES.resolve(name + ".json")), JsonObject.class);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	// ---- what the player does ----

	private void step(String what, int seconds, Runnable begin, BooleanSupplier done) {
		this.steps.add(new Step(what, seconds, begin, done));
	}

	private void plan(Minecraft mc) {
		boolean first = PART.equals("plays");
		step("the game has begun", 300, () -> {
			mc.options.pauseOnLostFocus = false;
			mc.options.renderDistance().set(6);
			mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
		}, () -> mc.gui.overlay() == null);

		if (PART.equals("last")) {
			open(mc, "figures", "figures-by-itself");
			step("what was lost is told", 5, () -> {
				long saved = read("figures-by-itself").get("tick").getAsLong();
				long killed = read("figures-killed").get("tick").getAsLong();
				check(killed > saved, "it was played on after the save");
				log("killed {} s after it was saved: these {} s of play are gone, from the figures as from the factory", (killed - saved) / 60, (killed - saved) / 60);
			}, () -> true);
			savesByItself(mc, "figures-whole");
			play(mc, 10);
			step("it is killed while it writes", 60, () -> {
				note("figures-torn", false);
				check(!Files.exists(beside(mc)), "nothing is being written yet");
				tear = beside(mc);
				onServer(mc, () -> ((MinecraftServerAccessor) mc.getSingleplayerServer()).saveIn(1));
			}, () -> false);
			return;
		}

		if (PART.equals("torn")) {
			step("half a save lies there", 5, () -> check(Files.exists(beside(mc)), "the game was killed in the middle of writing"), () -> true);
			open(mc, "figures", "figures-whole");
			play(mc, 10);
			leave(mc, "figures");
			step("it ends", 60, () -> {
				check(!Files.exists(beside(mc)), "the save after that is whole");
				log("all well: what a save holds is there after leaving, after ending the game, after a killed game, and after one killed while it wrote");
				mc.stop();
			}, () -> false);
			return;
		}

		for (String name : WORLDS.keySet()) {
			if (first) {
				create(mc, name);
				play(mc, 15);
				leave(mc, name);
			}

			open(mc, name, name + "-left");
			play(mc, 10);

			if (!name.equals("new")) {
				leave(mc, name);
			}
		}

		if (first) {
			// Quit in the middle of the world that is open, by closing the window.
			step("the game ends", 60, () -> {
				note(this.world + "-left", true);
				log("quit in {}", this.world);
				mc.stop();
			}, () -> false);
			return;
		}

		leave(mc, "new");
		open(mc, "figures", "figures-left");
		savesByItself(mc, "figures-by-itself");
		play(mc, 20);
		step("it is killed", 60, () -> onServer(mc, () -> {
			write("figures-killed", ask());
			log("killed at tick {}", SimHost.active().ticks());
			Runtime.getRuntime().halt(0);
		}), () -> false);
	}

	/** Minecraft does it every 6,000 ticks of the server, five minutes where it keeps up. Nobody waits for that here: it is told that they are over. */
	private void savesByItself(Minecraft mc, String as) {
		FileTime[] before = {null};
		step("the game saves by itself", 60, () -> {
			note(as, false);
			before[0] = written(mc);
			onServer(mc, () -> {
				MinecraftServerAccessor s = (MinecraftServerAccessor) mc.getSingleplayerServer();
				log("it would save in {} ticks, {}", s.ticksUntilAutosave(), server(mc));
				s.saveIn(1);
			});
		}, () -> this.noted && !Files.exists(beside(mc)) && written(mc).compareTo(before[0]) > 0);
	}

	/** What the game is killed over while it writes it, or null. */
	private static volatile Path tear;

	/** All of a save is written, and nothing of it has taken the place of the one before. */
	public static void written() {
		if (tear == null) {
			return;
		}

		// As much of it as if it had been killed half way.
		try (FileChannel c = FileChannel.open(tear, StandardOpenOption.WRITE)) {
			c.truncate(c.size() / 2);
			c.force(true);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Runtime.getRuntime().halt(0);
	}

	/** The factory of the world with the figures, on the disk. */
	private static Path saved(Minecraft mc) {
		return mc.gameDirectory.toPath().resolve("saves").resolve("figures").resolve("throughput").resolve("core.tps");
	}

	/** What is being written, until it takes the place of the save before. */
	private static Path beside(Minecraft mc) {
		return saved(mc).resolveSibling("core.tps.tmp");
	}

	private static FileTime written(Minecraft mc) {
		try {
			return Files.getLastModifiedTime(saved(mc));
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void create(Minecraft mc, String name) {
		World w = WORLDS.get(name);
		step("a new world " + name, 300, () -> {
			this.world = name;
			this.note = null;
			this.expected = null;
			mc.createWorldOpenFlows().createFreshLevel(name,
					new LevelSettings(name, GameType.CREATIVE, new LevelSettings.DifficultySettings(Difficulty.PEACEFUL, false, false), true, WorldDataConfiguration.DEFAULT),
					new WorldOptions(1, false, false), WorldPresets::createNormalWorldDimensions, mc.gui.screen());
		}, () -> plays(mc));
		step("its factory", 300, () -> onServer(mc, () -> {
			MinecraftServer s = mc.getSingleplayerServer();

			if (w.file != null) {
				s.getCommands().performPrefixedCommand(s.createCommandSourceStack(), "throughput open " + w.file);
			} else {
				build(SimHost.active(), s.getPlayerList().getPlayers().getFirst());
			}
		}), () -> SimHost.active() != null && SimHost.active().stats().entities() > 0);

		if (w.file == null) {
			step("something made by hand", 5, () -> onServer(mc, () -> make(SimHost.active(), mc.getSingleplayerServer().getPlayerList().getPlayers().getFirst())), () -> true);
		}
	}

	/** In a new world whose rules are those of the factory before it: chests beside the player, as a click puts them there. */
	private static void build(SimHost host, ServerPlayer player) {
		check(host != null, "a new world begins by the rules that are there");
		Protos p = host.protos();
		int chest = IntStream.range(0, p.entities.size()).filter(i -> p.entity(i).entityClass() == Layout.CLASS_CHEST && p.entity(i).w() == 1).findFirst().orElseThrow();

		// One starts at another place each time, and beside it may be a slope or a pond.
		for (BlockPos at : BlockPos.betweenClosed(player.blockPosition().offset(2, -1, -2), player.blockPosition().offset(12, 3, 3))) {
			player.level().setBlockAndUpdate(at, at.getY() < player.getBlockY() ? Blocks.DIRT.defaultBlockState() : Blocks.AIR.defaultBlockState());
		}

		for (int i = 0; i < 3; i++) {
			host.place(player, new PlacePayload(player.getBlockY(), chest, (Scale.tile(player.getBlockX()) + 2 + i) * 256 + 128, Scale.tile(player.getBlockZ()) * 256 + 128,
					(byte) 0, (byte) p.baseQuality));
		}
	}

	/** Something made by hand there. */
	private static void make(SimHost host, ServerPlayer player) {
		Protos p = host.protos();
		int recipe = IntStream.range(0, p.recipes.size()).filter(i -> p.recipes.get(i).byHand() && p.recipes.get(i).enabled()).findFirst().orElseThrow();
		host.tell(Action.handmade(Surfaces.at(player.level(), player.getBlockY(), s -> true), recipe, p.baseQuality, 3));
	}

	private void open(Minecraft mc, String name, String as) {
		step("the world " + name + " opens", 300, () -> {
			this.world = name;
			this.note = null;
			this.expected = as;
			this.compared = false;
			mc.createWorldOpenFlows().openWorld(name, () -> this.wrong = new AssertionError("the world " + name + " did not open"));
		}, () -> plays(mc) && this.compared);
	}

	private void play(Minecraft mc, int seconds) {
		long[] from = {0};
		step("playing", seconds + 60, () -> from[0] = SimHost.active().ticks(), () -> SimHost.active().ticks() >= from[0] + 60L * seconds);
	}

	/** By the button in the menu. */
	private void leave(Minecraft mc, String name) {
		step("leaving " + name, 120, () -> {
			note(name + "-left", true);
			mc.gui.setScreen(new PauseScreen(true));
			mc.disconnectFromWorld(ClientLevel.DEFAULT_QUIT_MESSAGE);
		}, () -> mc.level == null && mc.gui.screen() instanceof TitleScreen && this.noted);
	}

	private void note(String name, boolean leaving) {
		this.noted = false;
		this.leaving = leaving;
		this.note = name;
	}

	private static boolean plays(Minecraft mc) {
		return mc.level != null && mc.player != null && mc.getSingleplayerServer() != null && mc.gui.screen() == null;
	}

	private static String server(Minecraft mc) {
		MinecraftServer s = mc.getSingleplayerServer();
		return s == null ? "no server" : "the server at its tick " + s.getTickCount() + ", " + s.getAverageTickTimeNanos() / 1000 + " us a tick, " + s.tickRateManager().tickrate()
				+ " a second" + (s.isPaused() ? ", paused" : "") + (s.tickRateManager().isFrozen() ? ", frozen" : "");
	}

	private static void onServer(Minecraft mc, Runnable what) {
		mc.getSingleplayerServer().execute(what);
	}

	private void tick(Minecraft mc) {
		try {
			if (this.steps.isEmpty()) {
				plan(mc);
				log("{}", this.steps.stream().map(Step::what).toList());
				this.steps.getFirst().begin.run();
			}

			if (this.wrong != null) {
				throw this.wrong;
			}

			Screen screen = mc.gui.screen();
			check(!(screen instanceof ConfirmScreen || screen instanceof BackupConfirmScreen || screen instanceof AlertScreen),
					"nothing is asked when a world opens, but this is: " + (screen == null ? "" : screen.getTitle().getString()));

			if (this.steps.get(this.at).done.getAsBoolean()) {
				this.waited = 0;
				Step next = this.steps.get(++this.at);
				log("{}", next.what);
				next.begin.run();
			} else {
				check(this.waited++ < 20 * this.steps.get(this.at).seconds, "too long until: " + this.steps.get(this.at).what + ", with this open: " + screen + ", " + server(mc));
			}
		} catch (Throwable t) {
			Throughput.LOG.error("KEPT " + PART + ": FAILED", t);
			Runtime.getRuntime().halt(1);
		}
	}
}
