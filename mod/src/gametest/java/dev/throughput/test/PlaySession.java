package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.CreativeTab;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.AltView;
import dev.throughput.client.Hands;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Wiring;
import dev.throughput.client.bar.Bar;
import dev.throughput.client.map.BigMap;
import dev.throughput.client.map.FreeMouse;
import dev.throughput.client.screen.HandScreen;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.RulesScreen;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Volume;
import java.io.IOException;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.creativetab.v1.FabricCreativeModeInventoryScreen;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.fabric.impl.client.gametest.context.TestSingleplayerContextImpl;
import net.fabricmc.fabric.impl.client.gametest.world.TestWorldSaveImpl;
import net.fabricmc.fabric.mixin.client.gametest.input.MouseHandlerAccessor;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.screens.ChatScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.Vec3;

/**
 * Plays as somebody does who has read nothing: by keys and mouse, with a picture at every step. It judges little. What it
 * measures goes to the log behind "QA", the pictures to {@code run/screenshots/qa-*}, and somebody looks at both.
 *
 * <p>{@code -Pplay=<file.tps>} gives the factory; {@code -Pwhich=placing,picking} plays only these sessions. The mod is
 * asked where things are and what came of a click, never to do what a click should do; only the scenery is set up by command.
 */
public final class PlaySession implements FabricClientGameTest {
	private static final List<String> WHICH = Arrays.stream(System.getProperty("throughput.test.which", "").split(",")).filter(s -> !s.isEmpty()).toList();
	private static final Path OUT = Path.of("../../../run/screenshots");
	/** Between the machines of the base, in tiles. */
	private static final int BASE_X = -190;
	private static final int BASE_Z = -480;
	/** The mod itself has 0 and 1, and there are four. */
	private static final int QA_VIEW = 3;
	/** Things to run into, one of each kind that is seen often. */
	private static final List<String> BUMPS = List.of("small-electric-pole", "medium-electric-pole", "solar-panel", "inserter", "transport-belt", "iron-chest", "stone-wall",
			"assembling-machine-1", "assembling-machine-2", "electric-mining-drill", "lab", "steam-engine", "gun-turret");
	/** What one points at and wants the item of. The names are those of the core's tables. */
	private static final List<String> PICKS = List.of("turbo-transport-belt", "turbo-underground-belt", "turbo-splitter", "bulk-inserter", "assembling-machine-3", "steel-chest", "medium-electric-pole",
			"beacon", "pipe", "pipe-to-ground", "stone-wall", "laser-turret", "roboport", "straight-rail", "curved-rail-a", "half-diagonal-rail", "rail-signal", "train-stop", "big-mining-drill");

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;

	private static void say(String format, Object... args) {
		Throughput.LOG.info("QA {}", String.format(Locale.ROOT, format, args));
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static boolean wanted(String... names) {
		return WHICH.isEmpty() || Arrays.stream(names).anyMatch(WHICH::contains);
	}

	/** One session failing does not end the others. */
	private void play(String name, Runnable r) {
		if (!wanted(name) && !WHICH.equals(List.of("evening"))) {
			return;
		}

		long from = System.nanoTime();
		command("gamemode creative @a");

		try {
			r.run();
			say("PLAYED %s in %.0f s", name, (System.nanoTime() - from) / 1e9);
		} catch (AssertionError | RuntimeException e) {
			say("BROKE OFF %s: %s", name, e);
			Throughput.LOG.error("session {}", name, e);
			shot("broke-off-" + name);
		}

		letGo();
	}

	private void letGo() {
		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keyDown);
		this.input.releaseKey(o -> o.keyUse);
		this.input.releaseKey(o -> o.keyAttack);
		escape();
	}

	private boolean escape() {
		boolean open = false;

		for (int i = 0; i < 4 && client(mc -> mc.gui.screen() != null); i++) {
			open = true;
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			this.context.waitTicks(2);
		}

		return open;
	}

	private <T> T client(Function<Minecraft, T> f) {
		return this.context.computeOnClient(f::apply);
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("qa-" + name).disableCounterPrefix().withDestinationDir(OUT));
	}

	private void window(int w, int h, int scale) {
		this.input.resizeWindow(w, h);
		this.context.runOnClient(mc -> {
			mc.options.guiScale().set(scale);
			mc.resizeGui();
		});
		this.context.waitTicks(3);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.play");

		if (factory == null || !Which.runs(this, false)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		window(1280, 720, 2);

		if (wanted("first", "wild", "field", "fresh", "power", "alt", "placing", "shapes", "strokes", "floors", "building", "turnkey", "keys", "turning", "breaking", "bumping", "riding", "bend", "sweeps", "rideall", "carried", "poles", "cables", "port", "again", "engine", "previews", "gathering", "wires", "bigmap", "shelves", "robots", "tracks", "trackwalk", "corners", "workshop")) {
			ordinary(factory);
		}

		if (!WHICH.contains("evening") && wanted("sight", "pickbig", "ridebig", "picking", "survivalpicking", "menus", "chat", "ten", "trainbyfoot", "stroll", "bigmapreal")) {
			real(factory);
		}

		if (WHICH.contains("flat")) {
			flat(factory);
		}

		if (WHICH.contains("olddemo")) {
			oldDemo(factory);
		}

		if (WHICH.contains("drillcreative")) {
			creativeDrill(factory);
		}

		if (WHICH.contains("evening")) {
			try {
				evening(factory);
			} catch (AssertionError | RuntimeException e) {
				say("BROKE OFF evening: %s", e);
				Throughput.LOG.error("evening", e);
			}
		}

		say("done");
	}

	/** An ordinary world, as somebody makes it who has just put the mod in. */
	private void ordinary(String factory) {
		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
			s.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			s.setAllowCommands(true);
			s.setSeed("throughput");
		}).create()) {
			this.game = g;
			this.context.waitTicks(40);
			play("first", this::first);
			type("/throughput start " + factory);
			this.context.waitFor(mc -> SimHost.active() != null, 2400);
			this.context.waitTicks(20);
			command("time set noon");
			command("weather clear 1d");
			command("gamerule spawn_mobs false");
			command("gamerule send_command_feedback false");
			play("wild", this::wild);
			play("field", this::field);
			ground();
			play("fresh", this::fresh);
			play("alt", this::altFresh);
			play("power", this::power);
			play("placing", this::placing);
			play("shapes", this::shapes);
			play("strokes", this::strokes);
			play("floors", this::floors);
			play("building", this::building);
			play("bend", this::bend);
			play("sweeps", this::sweeps);
			play("rideall", this::rideAll);
			play("carried", this::carriedThings);
			play("poles", this::poles);
			play("cables", this::cables);
			play("port", this::port);
			play("wires", this::wiresByHand);
			play("previews", this::previews);
			play("gathering", this::gathering);
			play("bigmap", this::bigMap);
			play("engine", this::engine);
			play("again", this::again);
			play("shelves", this::shelves);
			play("robots", this::robots);
			play("tracks", this::tracks);
			play("trackwalk", this::trackWalk);
			play("corners", this::corners);
			play("workshop", this::workshop);
			play("turnkey", this::turnkey);
			play("keys", this::keys);
			play("turning", this::turning);
			play("breaking", this::breaking);
			play("bumping", this::bumping);
			play("riding", this::riding);
		}
	}

	private void real(String factory) {
		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
			s.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			s.setAllowCommands(true);
		}).create()) {
			this.game = g;
			this.context.waitTicks(20);
			type("/throughput open " + factory);
			this.context.waitFor(mc -> SimHost.active() != null, 2400);
			type("/throughput goto nauvis");
			this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 400);
			command("weather clear 1d");
			command("gamerule send_command_feedback false");
			fly();
			play("bigmapreal", this::bigMap);
			play("sight", this::firstSight);
			play("pickbig", this::pickBig);
			play("ridebig", this::rideBig);
			play("picking", this::picking);
			play("survivalpicking", this::survivalPicking);
			play("menus", this::menus);
			play("chat", this::chat);

			// Else in the evening, where the line is built first.
			if (!WHICH.contains("evening")) {
				play("ten", this::tenMachines);
				play("trainbyfoot", this::trainByFoot);
				play("stroll", this::stroll);
			}
		}
	}

	// ---- hands ----

	/** T, the command, Enter. */
	private void type(String command) {
		this.input.pressKey(o -> o.keyChat);
		this.context.waitForScreen(ChatScreen.class);
		this.input.typeChars(command);
		this.context.waitTicks(2);
		this.input.pressKey(InputConstants.KEY_RETURN);
		this.context.waitFor(mc -> mc.gui.screen() == null);
	}

	private void flying(boolean on) {
		this.context.runOnClient(mc -> {
			mc.player.getAbilities().flying = on;
			mc.player.onUpdateAbilities();
		});
	}

	private void fly() {
		flying(true);
	}

	private void walk() {
		flying(false);
	}

	/** Puts the player somewhere, in blocks, and waits until it is drawn. */
	private void stand(double x, double y, double z) {
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.3f %.3f %.3f", x, y, z));
		this.context.waitTicks(8);

		try {
			this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 200);
		} catch (AssertionError e) {
			say("not everything was drawn after 10 s at %.0f %.0f", x, z);
		}
	}

	private void look(Vec3 at) {
		float[] turn = client(mc -> {
			Vec3 d = at.subtract(mc.player.getEyePosition());
			return new float[] {(float) Math.toDegrees(Math.atan2(-d.x, d.z)), (float) -Math.toDegrees(Math.atan2(d.y, Math.hypot(d.x, d.z)))};
		});
		this.input.lookAt(turn[0], turn[1]);
		this.context.waitTicks(3);
	}

	private void slot(int index) {
		this.input.pressKey(InputConstants.KEY_1 + index);
		this.context.waitTicks(2);
	}

	private static String called(ItemStack s) {
		String sim = s.get(Throughput.SIM_ITEM);
		String quality = s.get(Throughput.SIM_QUALITY);
		// Coal, logs, stone, ingots and raw ore are Minecraft's own in most worlds, and stand for the factory's.
		String same = s.isEmpty() || sim != null ? null : Exchange.name(s);
		return s.isEmpty() ? "nothing" : same != null ? same : sim == null ? s.getItem().toString() : quality == null ? sim : sim + " (" + quality + ")";
	}

	private String inHand() {
		return client(mc -> called(mc.player.getMainHandItem()));
	}

	/** What the game says above the bar, and the last line of the chat; what a player can read after a click. */
	private String told() {
		return client(mc -> {
			String screen = mc.gui.screen() == null ? "no menu" : "the menu \"" + mc.gui.screen().getTitle().getString() + "\"";
			return screen;
		});
	}

	/**
	 * Finds something as one does who knows its name: E, T for the search, the name, the pointer on it, a number for the place
	 * in the bar, Escape. Returns the name of what came of it.
	 */
	private String fetch(String words, String item, int bar) {
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.waitTicks(2);
		this.input.pressKey(o -> o.keyChat);
		this.context.waitTicks(2);
		this.input.typeChars(words);
		this.context.waitTicks(4);
		double[] at = client(mc -> {
			CreativeModeInventoryScreen s = (CreativeModeInventoryScreen) mc.gui.screen();
			List<Slot> slots = s.getMenu().slots;
			int left = (s.width - 195) / 2;
			int top = (s.height - 136) / 2;

			for (int i = 0; i < Math.min(45, slots.size()); i++) {
				if (item.equals(slots.get(i).getItem().get(Throughput.SIM_ITEM))) {
					return new double[] {left + slots.get(i).x + 8, top + slots.get(i).y + 8, i};
				}
			}

			return null;
		});
		say("search for \"%s\": %s", words, at == null ? item + " is not among the first 45" : item + " is number " + (int) (at[2] + 1));

		if (at != null) {
			double scale = client(mc -> (double) mc.getWindow().getGuiScale());
			this.input.setCursorPos(at[0] * scale, at[1] * scale);
			this.context.waitTicks(2);
			shot("search-" + words.replace(' ', '-'));
			this.input.pressKey(InputConstants.KEY_1 + bar);
			this.context.waitTicks(2);
		} else {
			shot("search-" + words.replace(' ', '-'));
		}

		escape();
		slot(bar);
		return inHand();
	}

	// ---- scenery ----

	/** The corner of a flat place high above the hills, in tiles, and the height machines stand on there. */
	private int ox;
	private int oz;
	private int y;

	/** A wide lawn, so that hills are in nobody's way. */
	private void ground() {
		int[] at = host(s -> new int[] {player(s).getBlockX(), player(s).getBlockZ(), s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, player(s).getBlockX(), player(s).getBlockZ())});
		this.ox = Scale.tile(at[0]);
		this.oz = Scale.tile(at[1]);
		this.y = Math.max(at[2], 70) + 24;
		fly();

		// The game fills at most 32,768 blocks at once, and only where it is loaded.
		for (int i = 0; i < 5; i++) {
			stand(x(26), this.y + 1, z(3 + i * 16));
			int z0 = Scale.block(this.oz) - 10 + i * 32;
			boolean whole = false;

			for (int n = 0; n < 40 && !whole; n++) {
				command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:grass_block", Scale.block(this.ox) - 10, this.y - 1, z0, Scale.block(this.ox) + 130, this.y - 1, z0 + 31));
				this.context.waitTicks(5);
				whole = host(s -> Stream.of(-10, 60, 130).allMatch(x -> s.overworld().getBlockState(new BlockPos(Scale.block(this.ox) + x, this.y - 1, z0)).is(Blocks.GRASS_BLOCK)
						&& s.overworld().getBlockState(new BlockPos(Scale.block(this.ox) + x, this.y - 1, z0 + 31)).is(Blocks.GRASS_BLOCK)));
			}

			check(whole, "strip " + i + " of the lawn is not there");
		}

		this.context.waitTicks(10);
		stand(x(4), this.y + 1, z(4));
		walk();
		this.context.waitTicks(10);
		say("the lawn is %s", this.<String>host(s -> s.overworld().getBlockState(new BlockPos(Scale.block(this.ox) + 129, this.y - 1, Scale.block(this.oz) + 148)).toString()));
	}

	private double x(double tile) {
		return Scale.blocks(this.ox + tile);
	}

	private double z(double tile) {
		return Scale.blocks(this.oz + tile);
	}

	private boolean stands(int tx, int tz) {
		return host(s -> SimHost.active().at(player(s).level(), new BlockPos(Scale.block(this.ox + tx), this.y, Scale.block(this.oz + tz))) != null);
	}

	/** Part of the scenery: put there by the server, not by hand. */
	private boolean scenery(String name, int tx, int tz, int dir) {
		this.game.getServer().runOnServer(s -> {
			Protos protos = SimHost.active().protos();
			int proto = IntStream.range(0, protos.entities.size()).filter(i -> protos.entities.get(i).name().equals(name)).findFirst().orElseThrow();
			Protos.EntityProto p = protos.entity(proto);
			SimHost.active().place(player(s), new PlacePayload(this.y, proto, (this.ox + tx) * 256 + p.w() * 128, (this.oz + tz) * 256 + p.h() * 128, (byte) dir, (byte) protos.baseQuality));
		});

		for (int i = 0; i < 20 && !stands(tx, tz); i++) {
			this.context.waitTick();
		}

		this.context.waitTicks(3);
		return stands(tx, tz);
	}

	private int[] size(String name) {
		return host(s -> SimHost.active().protos().entities.stream().filter(p -> p.name().equals(name)).map(p -> new int[] {p.w(), p.h()}).findFirst().orElseThrow());
	}

	// ---- sessions ----

	/** What there is of the mod for somebody who has only put it in. */
	private void first() {
		shot("first-1-arrived");
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.waitTicks(4);
		shot("first-2-inventory");
		escape();
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(4);
		shot("first-5-p-without-a-factory");
		say("P before a factory is begun: %s", told());
		escape();
		say("before a factory is begun, searching for a belt gives %s", fetch("transport belt", "transport-belt", 0));
		type("/throughput");
		this.context.waitTicks(4);
		shot("first-3-command-alone");
		type("/throughput start nothing");
		this.context.waitTicks(6);
		shot("first-4-command-wrong");
	}

	/** One, then a row while walking, then where it cannot go. */
	private void placing() {
		command("clear @a");
		say("from the search into the hand: %s", fetch("transport belt", "transport-belt", 0));
		say("and %s", fetch("inserter", "inserter", 1));
		say("and %s", fetch("iron chest", "iron-chest", 2));
		say("and %s", fetch("assembling machine 1", "assembling-machine-1", 3));
		slot(0);

		// One.
		stand(x(5.5), this.y, z(12));
		look(new Vec3(x(5.5), this.y, z(10.5)));
		shot("place-1-before");
		this.input.pressKey(o -> o.keyUse);
		int ticks = 0;

		while (ticks < 40 && !client(mc -> mc.level.getBlockState(new BlockPos(Scale.block(this.ox + 5), this.y, Scale.block(this.oz + 10))).is(Throughput.PART))) {
			this.context.waitTick();
			ticks++;
		}

		say("a belt is there %d ticks after the click", ticks);
		shot("place-2-after");
		this.context.waitTicks(10);
		shot("place-3-half-a-second-later");
		escape();

		// A row with the button held down, walking backwards as one does with blocks.
		AtomicInteger refused = new AtomicInteger();
		Consumer<SimEvent> count = e -> refused.addAndGet(e instanceof SimEvent.Rejected ? 1 : 0);
		this.game.getServer().runOnServer(s -> SimHost.active().addListener(count));
		stand(x(22.5), this.y, z(22));
		look(new Vec3(x(22.5), this.y, z(20.5)));
		this.input.holdKey(o -> o.keyUse);
		this.input.holdKey(o -> o.keyDown);
		int stopped = -1;

		for (int i = 0; i < 110 && stopped < 0; i++) {
			this.context.waitTick();
			stopped = client(mc -> mc.gui.screen() != null) ? i : -1;
		}

		this.input.releaseKey(o -> o.keyUse);
		this.input.releaseKey(o -> o.keyDown);
		this.context.waitTicks(4);
		this.game.getServer().runOnServer(s -> SimHost.active().removeListener(count));
		StringBuilder row = new StringBuilder();

		for (int i = 0; i < 30; i++) {
			row.append(stands(22, 18 + i) ? '#' : '.');
		}

		say("walking backwards with the button held: %s, %d refused by the core, %s", row, refused.get(), stopped < 0 ? "no menu came up" : "after " + stopped + " ticks " + told());
		shot("place-4-row");
		escape();

		// The same with a click for each, one tile further each time.
		int menus = 0;

		for (int i = 0; i < 8; i++) {
			stand(x(16.5), this.y, z(22 + i));
			look(new Vec3(x(16.5), this.y, z(20.5 + i)));
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(4);
			menus += escape() ? 1 : 0;
		}

		row.setLength(0);

		for (int i = 0; i < 10; i++) {
			row.append(stands(16, 20 + i) ? '#' : '.');
		}

		say("eight clicks, a step back after each: %s, %d menus came up", row, menus);

		// Beside a machine with something in hand: does a click build, or open?
		stand(x(31.5), this.y, z(24));
		check(scenery("assembling-machine-1", 30, 18, 0), "an assembler for the scenery");
		look(new Vec3(x(31.5), this.y + 1.2, z(21)));
		slot(1);
		int[] promised = ghost();
		shot("against-1-before");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("against-2-after");
		say("against the side of a machine an outline %s; the click gives %s, and %s", promised == null ? "is not shown" : promised[1] != 0 ? "says it can be built" : "says it cannot be built", told(),
				stands(31, 21) ? "it is built" : "nothing is built");
		escape();

		// The same crouching, as one builds against a chest.
		this.input.holdShift();
		this.context.waitTicks(4);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		this.input.releaseShift();
		shot("against-3-crouching");
		say("crouching, the same click gives %s, and %s", told(), stands(31, 21) ? "it is built" : "nothing is built");
		escape();

		// On top of a belt that has just been laid.
		slot(0);
		stand(x(35.5), this.y, z(24));
		look(new Vec3(x(35.5), this.y, z(22.5)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		say("a belt is laid at the feet: %s; the outline is now %.1f blocks above the ground and %s", stands(35, 22) ? "yes" : "no", client(mc -> Interaction.ghost(mc) == null ? Double.NaN : Interaction.ghost(mc).y() - (double) this.y),
				ghost() == null ? "gone" : ghost()[1] != 0 ? "says it can be built" : "says it cannot be built");
		this.input.holdShift();
		this.context.waitTicks(4);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		this.input.releaseShift();
		stand(x(37.5), this.y, z(24.5));
		look(new Vec3(x(35.5), this.y + 0.5, z(22.5)));
		shot("on-top-of-a-belt");
		say("crouching and clicking again builds one on top: %s", this.<Boolean>host(s -> s.overworld().getBlockState(new BlockPos(Scale.block(this.ox + 35), this.y + 1, Scale.block(this.oz + 22))).is(Throughput.PART)));
		escape();

		// Where it cannot go: a big machine half on the other.
		slot(3);
		stand(x(31.5), this.y, z(24.5));
		look(new Vec3(x(31.5), this.y, z(21.6)));
		promised = ghost();
		shot("wrong-1-before");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(4);
		shot("wrong-2-after");
		say("half on another machine an outline %s; the click gives %s", promised == null ? "is not shown" : promised[1] != 0 ? "says it can be built" : "says it cannot be built", told());
		escape();
	}

	/** What one sees of a thing before it is built, from where one builds it, and which way it then works. */
	private void shapes() {
		command("clear @a");
		slot(0);

		for (String item : List.of("transport-belt", "underground-belt", "splitter", "inserter", "long-handed-inserter", "pipe", "pipe-to-ground", "small-electric-pole", "electric-mining-drill", "assembling-machine-2",
				"steam-engine", "boiler", "storage-tank", "gun-turret", "rail", "train-stop")) {
			inBag(0, item);
			stand(x(20.5), this.y, z(66));
			look(new Vec3(x(20.5), this.y, z(62.5)));
			this.context.waitTicks(3);
			int[] at = ghost();
			shot("shape-" + item);
			say("%s in hand (%s): %s", item, inHand(), at == null ? "no shape" : "facing " + at[0] + (at[1] != 0 ? ", can be built" : ", cannot be built"));
		}

		// The same arm, built as its arrow shows, between two chests.
		inBag(0, "inserter");
		check(scenery("iron-chest", 29, 62, 0) && scenery("iron-chest", 31, 62, 0), "two chests");
		stand(x(30.5), this.y, z(65));
		look(new Vec3(x(30.5), this.y, z(62.5)));

		for (int i = 0; i < 4 && facing() != 4; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		shot("shape-arm-pointing-right");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		escape();
		slot(8);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("shape-arm-built");
		say("an arm built with its arrow at %d, to the right: %s", standing(30, 62), told());
		escape();

		slot(0);
		check(scenery("iron-chest", 40, 62, 0), "a chest");
		stand(x(40.5), this.y, z(66));
		look(new Vec3(x(40.5), this.y + 0.5, z(63)));
		double[] first = place();
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		double[] then = place();
		shot("shape-after-one-click");
		say("against a chest the arm goes to tile %s; after the click, the mouse not moved, the next one would go to %s; one stands at %.1f", Arrays.toString(first), Arrays.toString(then), 66.0);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		field("after two clicks on the same spot", 38, 61, 5, 6);
		shot("shape-after-two-clicks");
		escape();
	}

	/** The button held: back, a turn with the key without letting go, and on to the side; then a wall by looking along it. */
	private void strokes() {
		command("clear @a");
		slot(0);
		inBag(0, "transport-belt");
		stand(x(45.5), this.y, z(56));
		look(new Vec3(x(45.5), this.y, z(54.5)));

		for (int i = 0; i < 4 && facing() != 8; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(4);
		this.input.holdKeyFor(o -> o.keyDown, 30);
		this.context.waitTicks(4);
		shot("stroke-1-back");
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(4);
		this.input.holdKeyFor(o -> o.keyLeft, 30);
		this.context.waitTicks(4);
		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(6);
		shot("stroke-2-turned-and-left");
		field("belts, back and then to the left", 36, 52, 12, 14);
		say("after it %s", told());
		escape();

		inBag(1, "stone-wall");
		slot(1);
		stand(x(56), this.y, z(58));
		look(new Vec3(x(53.5), this.y, z(54.5)));
		this.input.holdKey(o -> o.keyUse);

		for (int i = 0; i <= 10; i++) {
			look(new Vec3(x(53.5 + i * 0.5), this.y, z(54.5)));
			this.context.waitTick();
		}

		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("stroke-3-wall");
		field("a wall by looking along it", 50, 52, 12, 5);
		escape();
	}

	/** What stands on part of the lawn: a letter for the way it faces, or a dot. */
	private void field(String what, int tx, int tz, int w, int h) {
		StringBuilder out = new StringBuilder();

		for (int j = 0; j < h; j++) {
			out.append("\n    ");

			for (int i = 0; i < w; i++) {
				int dir = standing(tx + i, tz + j);
				out.append(dir < 0 ? '.' : dir % 4 != 0 ? '?' : "NESW".charAt(dir / 4));
			}
		}

		say("%s:%s", what, out);
	}

	/** Ground to lay: found by its name, laid by a click. */
	private void floors() {
		int tx = 24;

		for (String[] f : new String[][] {{"landfill", "landfill"}, {"refined concrete", "refined-concrete"}}) {
			command("clear @a");
			fetch(f[0], f[1], 0);
			double at = x(tx + 0.5);
			tx += 4;
			stand(at, this.y, z(24));
			look(new Vec3(at, this.y, z(22.5)));
			int[] promised = ghost();
			String under = client(mc -> mc.level.getBlockState(BlockPos.containing(at, this.y - 1, z(22.5))).toString());
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(8);
			shot("floor-" + f[1]);
			say("%s in hand: outline %s; the ground was %s and is %s", inHand(), promised == null ? "none" : "shown", under,
					client(mc -> mc.level.getBlockState(BlockPos.containing(at, this.y - 1, z(22.5))).toString()));
		}
	}

	private int clicks;
	private int keys;

	/** Takes what is in the bar, points at a tile, turns it with the key until it faces that way, and clicks. */
	private void put(int bar, int tx, int tz, int dir) {
		slot(bar);
		this.keys++;
		stand(x(tx + 0.5), this.y, z(tz + 2.5));
		look(new Vec3(x(tx + 0.5), this.y, z(tz + 0.5)));

		for (int i = 0; i < 4 && dir >= 0 && facing() != dir; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
			this.keys++;
		}

		this.input.pressKey(o -> o.keyUse);
		this.clicks++;
		this.context.waitTicks(6);

		if (escape()) {
			say("at %d %d the click opened a menu instead", tx, tz);
		}

		if (!stands(tx, tz)) {
			say("at %d %d nothing was built", tx, tz);
		}
	}

	private int inside(int tx, int tz, String item) {
		return host(s -> {
			ChunkData.Entity e = SimHost.active().at(player(s).level(), new BlockPos(Scale.block(this.ox + tx), this.y, Scale.block(this.oz + tz)));
			return e == null ? -1 : SimHost.active().entity(e.id()).inventories().stream().flatMap(i -> i.slots().stream()).filter(i -> i.item() == SimHost.active().protos().itemId(item))
					.mapToInt(EntityDetail.Slot::count).sum();
		});
	}

	/** Opens what stands there with an empty hand and sends one stack of the bag into it, as with a chest. */
	private void fill(int tx, int tz, int from, String name) {
		feed(tx, tz, from, name, tx + 0.5, tz + 2.5);
	}

	private void feed(int tx, int tz, int from, String name, double sx, double sz) {
		slot(8);
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(tx + 0.5), this.y + 0.3, z(tz + 0.5)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);

		if (!client(mc -> mc.gui.screen() instanceof SimScreen)) {
			say("%s did not open", name);
			return;
		}

		double[] at = client(mc -> {
			SimScreen s = (SimScreen) mc.gui.screen();

			for (int i = 0; i < 36; i++) {
				double[] c = s.playerSlotCentre(i);

				if (s.getMenu().slots.get(i).getItem() == mc.player.getInventory().getItem(from) && !s.getMenu().slots.get(i).getItem().isEmpty()) {
					return c;
				}
			}

			return null;
		});
		check(at != null, "the stack is not among the player's slots");
		double scale = client(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(2);
		shiftClick();
		shot("build-filled-" + name);
		escape();
		this.clicks += 2;
	}

	/** The tool for tests sends every click as one without shift, whatever is held. */
	private void shiftClick() {
		for (int action : new int[] {InputConstants.PRESS, InputConstants.RELEASE}) {
			this.context.runOnClient(mc -> ((MouseHandlerAccessor) mc.mouseHandler).invokeOnButton(mc.getWindow().handle(), new MouseButtonInfo(InputConstants.MOUSE_BUTTON_LEFT, InputConstants.MOD_SHIFT), action));
			this.context.waitTicks(4);
		}
	}

	/** The sim keeps real time. */
	private void rest(double seconds) {
		long end = System.nanoTime() + (long) (seconds * 1e9);

		while (System.nanoTime() < end) {
			this.context.waitTick();
		}
	}

	/** From nothing: a chest, an arm, a belt, an arm, a chest, and iron going from one to the other. The mark of an arm is where it takes from. */
	private void building() {
		command("clear @a");
		this.clicks = 0;
		this.keys = 0;
		long from = System.nanoTime();
		fetch("iron chest", "iron-chest", 0);
		fetch("burner inserter", "burner-inserter", 1);
		fetch("transport belt", "transport-belt", 2);
		fetch("coal", "coal", 3);
		fetch("iron plate", "iron-plate", 4);
		int tx = 6;
		int tz = 30;
		put(0, tx, tz, -1);
		put(1, tx + 1, tz, 12);
		shot("build-1-arm");

		for (int i = 0; i < 4; i++) {
			put(2, tx + 2 + i, tz, 4);
		}

		put(1, tx + 6, tz, 12);
		put(0, tx + 7, tz, -1);
		stand(x(tx + 4), this.y, z(tz + 5));
		look(new Vec3(x(tx + 4), this.y, z(tz + 0.5)));
		shot("build-2-line");
		fill(tx + 1, tz, 3, "first-arm");
		fill(tx + 6, tz, 3, "second-arm");
		int coal = inside(tx + 1, tz, "coal");
		fill(tx, tz, 4, "first-chest");
		int left = inside(tx, tz, "iron-plate");
		rest(20);
		stand(x(tx + 4), this.y, z(tz + 4));
		look(new Vec3(x(tx + 4), this.y, z(tz + 0.5)));
		shot("build-3-at-work");
		say("a line by hand: %d clicks and %d keys besides fetching, played in %.0f s; coal in the first arm %d; iron in the first chest %d, after 20 s %d, in the last %d", this.clicks, this.keys, (System.nanoTime() - from) / 1e9,
				coal, left, inside(tx, tz, "iron-plate"), inside(tx + 7, tz, "iron-plate"));

		// The arm from two steps away, over a whole swing.
		stand(x(tx + 1.5) + 2, this.y, z(tz + 0.5) + 3);
		look(new Vec3(x(tx + 1.5), this.y + 1, z(tz + 0.5)));

		for (int i = 0; i < 6; i++) {
			shot("build-4-swing-" + i);
			rest(0.2);
		}
	}

	/** As the game's own controls screen does it. */
	private void bind(Function<Options, KeyMapping> which, int key) {
		this.context.runOnClient(mc -> {
			which.apply(mc.options).setKey(key < 0 ? InputConstants.UNKNOWN : Interaction.ROTATE.getDefaultKey().getType().getOrCreate(key));
			KeyMapping.resetMapping();
		});
	}

	private String hands() {
		return client(mc -> called(mc.player.getMainHandItem()) + " / " + called(mc.player.getOffhandItem()));
	}

	private void inBag(int place, String item) {
		command("item replace entity @a container." + place + " with throughput:item[throughput:sim_item=\"" + item + "\"]");
	}

	/** Picking with F: alone on that key, and together with the game's own swapping of hands. */
	private void keys() {
		stand(x(40.5), this.y, z(42.5));
		command("gamemode creative @a");
		check(scenery("assembling-machine-1", 39, 38, 0), "an assembler to pick");
		say("keys from the start: pick %s, swap hands %s, turn %s, repeat recipe %s", client(mc -> mc.options.keyPickItem.getTranslatedKeyMessage().getString()),
				client(mc -> mc.options.keySwapOffhand.getTranslatedKeyMessage().getString()), client(mc -> Interaction.ROTATE.getTranslatedKeyMessage().getString()),
				client(mc -> mc.options.keyRepeatRecipeOrTrade.getTranslatedKeyMessage().getString()));
		bind(o -> o.keyPickItem, InputConstants.KEY_F);

		for (boolean both : new boolean[] {false, true}) {
			bind(o -> o.keySwapOffhand, both ? InputConstants.KEY_F : InputConstants.KEY_G);

			for (String mode : List.of("creative", "survival")) {
				for (String had : List.of("nothing", "cobblestone in hand", "it in the bar", "it in the bag", "cobblestone in hand and it in the bag")) {
					command("gamemode creative @a");
					command("clear @a");
					command("gamemode " + mode + " @a");
					slot(4);

					if (had.startsWith("cobblestone")) {
						command("item replace entity @a hotbar.4 with minecraft:cobblestone 5");
					}

					if (had.endsWith("it in the bar")) {
						inBag(0, "assembling-machine-1");
					} else if (had.endsWith("it in the bag")) {
						inBag(20, "assembling-machine-1");
					}

					look(new Vec3(x(40.5), this.y + 1.2, z(41)));
					boolean meant = client(mc -> Interaction.target() != null);
					this.input.pressKey(InputConstants.KEY_F);
					this.context.waitTicks(5);
					String once = hands();
					this.input.pressKey(InputConstants.KEY_F);
					this.context.waitTicks(5);
					say("F%s, %s, %s%s: main / other hand: %s; pressed again: %s", both ? " also swaps hands" : " only picks", mode, had, meant ? "" : " (NOT POINTED AT)", once, hands());
				}
			}

			shot(both ? "keys-f-both" : "keys-f-alone");
		}

		bind(o -> o.keyPickItem, InputConstants.KEY_F);
		bind(o -> o.keySwapOffhand, InputConstants.KEY_G);
	}

	/** R as it is with Iris beside us: a turn is to be one turn, and nothing else is to happen. */
	private void turnkey() {
		command("gamemode creative @a");
		command("clear @a");
		bind(o -> o.keyRepeatRecipeOrTrade, InputConstants.KEY_R);
		inBag(0, "transport-belt");
		slot(0);
		stand(x(46.5), this.y, z(44));
		look(new Vec3(x(46.5), this.y, z(42.5)));
		say("on R: %s", this.<List<String>>client(mc -> Arrays.stream(mc.options.keyMappings).filter(k -> k.matches(Interaction.ROTATE.getDefaultKey())).map(KeyMapping::getName).toList()));

		for (int i = 0; i < 4; i++) {
			int before = facing();
			long from = System.nanoTime();
			this.input.pressKey(InputConstants.KEY_R);
			this.context.waitTicks(3);
			double took = (System.nanoTime() - from) / 1e6;
			this.context.waitTicks(10);
			say("R: from %d to %d, %.0f ms for the press and three ticks, %s", before, facing(), took, told());
			shot("keys-r-" + i);
		}
		say("R while a belt that stands is pointed at, with an empty hand");
		check(scenery("transport-belt", 46, 42, 0), "a belt to turn");
		slot(8);
		look(new Vec3(x(46.5), this.y + 0.3, z(42.5)));
		int was = standing(46, 42);
		this.input.pressKey(InputConstants.KEY_R);
		this.context.waitTicks(12);
		say("a belt that stands: from %d to %d, %s", was, standing(46, 42), told());
		shot("keys-r-standing");
	}

	/** Which way a thing would face, by key and by looking, and what the next thing makes of it. */
	private void turning() {
		command("clear @a");
		fetch("transport belt", "transport-belt", 0);
		fetch("inserter", "inserter", 1);
		slot(0);
		stand(x(20.5), this.y, z(36));
		look(new Vec3(x(20.5), this.y, z(34.5)));
		int[] before = ghost();
		shot("turn-1-before");
		StringBuilder turns = new StringBuilder();

		for (int i = 0; i < 4; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
			turns.append(' ').append(facing());

			if (i == 0) {
				shot("turn-2-after-one");
			}
		}

		say("a belt faces %s; pressing the turning key four times:%s", before == null ? "nowhere" : before[0], turns);
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(2);
		int belt = facing();
		slot(1);
		shot("turn-3-another-thing-in-hand");
		say("a belt turned to %d; an inserter taken up after it faces %d", belt, facing());
		slot(0);

		// Only by looking round.
		StringBuilder looks = new StringBuilder();
		double[][] round = {{0, -1.5}, {1.5, 0}, {0, 1.5}, {-1.5, 0}};

		for (double[] d : round) {
			stand(x(20.5), this.y, z(36));
			look(new Vec3(x(20.5 + d[0]), this.y, z(36 + d[1])));
			looks.append(' ').append(facing());
		}

		say("the same belt while looking north, east, south, west faces%s", looks);

		// Something that stands already.
		stand(x(24.5), this.y, z(36));
		check(scenery("transport-belt", 24, 34, 0), "a belt to turn");
		look(new Vec3(x(24.5), this.y + 0.3, z(34.5)));
		this.input.pressKey(InputConstants.KEY_9);
		this.context.waitTicks(2);
		int was = standing(24, 34);
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(6);
		int now = standing(24, 34);
		shot("turn-4-one-that-stands");
		this.input.holdShift();
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(6);
		this.input.releaseShift();
		say("a belt that stands, with an empty hand, faces %d, after the key %d, after it with shift %d", was, now, standing(24, 34));
		slot(1);
		look(new Vec3(x(24.5), this.y + 0.3, z(34.5)));
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(6);
		say("and with an inserter in hand, pointing at it, after the key %d", standing(24, 34));
	}

	private int facing() {
		int[] g = ghost();
		return g == null ? -1 : g[0];
	}

	private int standing(int tx, int tz) {
		return host(s -> {
			ChunkData.Entity e = SimHost.active().at(player(s).level(), new BlockPos(Scale.block(this.ox + tx), this.y, Scale.block(this.oz + tz)));
			return e == null ? -1 : (int) e.dir();
		});
	}

	/** Where the thing in hand would go, in tiles of the lawn. */
	private double[] place() {
		return client(mc -> Interaction.ghost(mc) == null ? null : new double[] {Interaction.ghost(mc).x() / 256.0 - this.ox, Interaction.ghost(mc).z() / 256.0 - this.oz});
	}

	/** Which way the thing in hand would face, and whether it could be built; null without an outline. */
	private int[] ghost() {
		return client(mc -> Interaction.ghost(mc) == null ? null : new int[] {Interaction.ghost(mc).dir(), Interaction.ghost(mc).clear() ? 1 : 0});
	}

	/** Breaking in creative and in survival: how long, and what one gets. */
	private void breaking() {
		for (String mode : List.of("creative", "survival")) {
			int at = mode.equals("creative") ? 40 : 46;

			for (String name : List.of("transport-belt", "assembling-machine-1", "iron-chest")) {
				command("gamemode creative @a");
				int[] size = size(name);
				stand(x(at + size[0] / 2.0), this.y, z(10 + size[1] + 1));
				check(scenery(name, at, 10, 0), "scenery: " + name);
				command("clear @a");
				command("gamemode " + mode + " @a");
				look(new Vec3(x(at + size[0] / 2.0), this.y + 0.3, z(10 + size[1] - 0.2)));
				this.input.holdKey(o -> o.keyAttack);
				int ticks = 0;

				while (ticks < 200 && stands(at, 10)) {
					this.context.waitTick();
					ticks++;

					if (ticks == 4) {
						shot("break-" + mode + "-" + name);
					}
				}

				this.input.releaseKey(o -> o.keyAttack);
				this.context.waitTicks(6);
				say("breaking %s in %s: %s after %d ticks; in the bag afterwards: %s", name, mode, stands(at, 10) ? "still there" : "gone", ticks,
						client(mc -> IntStream.range(0, 36).mapToObj(i -> mc.player.getInventory().getItem(i)).filter(i -> !i.isEmpty()).map(i -> i.getCount() + " " + called(i)).toList()));

				if (stands(at, 10)) {
					return;
				}
			}
		}

		command("gamemode creative @a");
	}

	/** Walks into things from all four sides and says where one is stopped. {@code BumpReport} says where one should be. */
	private void bumping() {
		int at = 0;
		command("clear @a");

		for (String name : BUMPS) {
			int tx = 4 + at % 5 * 11;
			int tz = 44 + at / 5 * 10;
			at++;
			fly();
			stand(x(tx - 3), this.y + 3, z(tz - 3));

			if (!scenery(name, tx, tz, 0)) {
				say("bump %s: could not be put there", name);
				continue;
			}

			int[] size = size(name);
			Map<String, String> ends = new LinkedHashMap<>();
			double[][] ways = {{0, 1}, {1, 0}, {0, -1}, {-1, 0}};
			String[] names = {"south", "east", "north", "west"};

			for (int w = 0; w < 4; w++) {
				double[] way = ways[w];
				// Not through its very middle, as nobody walks so.
				double cx = x(tx + size[0] / 2.0) + 0.35 * way[1];
				double cz = z(tz + size[1] / 2.0) + 0.35 * way[0];
				double half = way[0] != 0 ? Scale.blocks(size[0]) / 2.0 : Scale.blocks(size[1]) / 2.0;
				command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.3f %d %.3f", cx + way[0] * (half + 2.5), this.y, cz + way[1] * (half + 2.5)));
				walk();
				this.context.waitTicks(6);
				double eye = client(mc -> mc.player.getEyeY());
				look(new Vec3(cx, eye, cz));
				this.input.holdKey(o -> o.keyUp);
				this.context.waitTicks(30);
				this.input.releaseKey(o -> o.keyUp);
				this.context.waitTicks(4);
				double[] end = client(mc -> new double[] {mc.player.getX(), mc.player.getY(), mc.player.getZ()});
				double from = way[0] != 0 ? (end[0] - cx) * way[0] - half : (end[2] - cz) * way[1] - half;
				ends.put(names[w], String.format(Locale.ROOT, "%.2f (up %.2f)", from, end[1] - this.y));

				if (w == 0) {
					shot("bump-" + name + "-in-the-eye");
				}
			}

			// The same place from the side, to see how far off it is.
			fly();
			stand(x(tx + size[0] / 2.0) + 5, this.y + 2.2, z(tz + size[1] / 2.0) + 5 + size[1]);
			look(new Vec3(x(tx + size[0] / 2.0), this.y + 0.8, z(tz + size[1] / 2.0)));
			shot("bump-" + name + "-whole");
			say("bump %s: middle of the body from the edge of the footprint, in blocks: %s", name, ends);
		}

		// On an arm.
		fly();
		stand(x(54), this.y + 3, z(74));
		check(scenery("bulk-inserter", 54, 70, 0), "an arm");
		stand(x(54.5), this.y + 3, z(70.5));
		walk();
		this.context.waitTicks(20);
		look(new Vec3(x(54.5), client(mc -> mc.player.getEyeY()), z(60)));
		shot("inside-an-arm");
		say("dropped onto an arm one stands %.2f blocks above the ground", client(mc -> mc.player.getY()) - this.y);
	}

	/** Stands on a running belt and waits to be taken along. */
	private void riding() {
		fly();
		stand(x(46), this.y + 1, z(33));

		for (int i = 0; i < 10; i++) {
			check(scenery("transport-belt", 40 + i, 30, 4), "a belt");
		}

		for (int i = 0; i < 8; i++) {
			check(scenery("transport-belt", 50, 30 + i, 8), "a belt round the bend");
		}

		stand(x(41), this.y + 1, z(30.5));
		walk();
		this.context.waitTicks(10);
		StringBuilder way = new StringBuilder();

		for (int i = 0; i <= 12; i++) {
			way.append(this.<String>client(mc -> String.format(Locale.ROOT, " %.1f/%.1f", mc.player.getX() / Scale.BLOCKS_PER_TILE - this.ox, mc.player.getZ() / Scale.BLOCKS_PER_TILE - this.oz)));

			if (i % 4 == 0) {
				shot("ride-" + i / 2 + "s");
			}

			rest(0.5);
		}

		say("standing still on a belt with a bend, tile by tile each half second:%s", way);

		// Against it, at a walk.
		stand(x(48), this.y + 1, z(30.5));
		look(new Vec3(x(40), this.y + 1, z(30.5)));
		double before = client(mc -> mc.player.getX());
		this.input.holdKeyFor(o -> o.keyUp, 40);
		say("40 ticks of walking against it: %.1f blocks forward; on grass it would be 8.6", before - client(mc -> mc.player.getX()));
	}

	private List<ChunkData.Entity> near(int x, int z, int chunks, Predicate<ChunkData.Entity> want) {
		return host(s -> {
			List<ChunkData.Entity> found = new ArrayList<>();

			for (int cz = (z >> 5) - chunks; cz <= (z >> 5) + chunks; cz++) {
				for (int cx = (x >> 5) - chunks; cx <= (x >> 5) + chunks; cx++) {
					for (ChunkData.Entity e : SimHost.active().chunk(0, cx, cz).entities()) {
						if (want.test(e)) {
							found.add(e);
						}
					}
				}
			}

			found.sort(Comparator.comparingDouble(e -> Math.hypot(e.x() / 256.0 - x, e.z() / 256.0 - z)));
			return found;
		});
	}

	private List<ChunkData.Entity> named(String name, int chunks) {
		return near(BASE_X, BASE_Z, chunks, e -> SimHost.active().protos().entity(e.proto()).name().equals(name));
	}

	/** Above something, looking down at it; whether it is the thing pointed at. */
	private boolean over(ChunkData.Entity e) {
		double top = host(s -> Volume.of(SimHost.active().protos().entity(e.proto())).top());
		fly();
		stand(Scale.blocks(e.x() / 256.0) + 0.4, Surfaces.PART_Y + top + 1.2, Scale.blocks(e.z() / 256.0) + 0.4);
		look(new Vec3(Scale.blocks(e.x() / 256.0) + 0.3, Surfaces.PART_Y + 0.1, Scale.blocks(e.z() / 256.0) + 0.3));
		this.context.waitTicks(4);
		return client(mc -> Interaction.target() != null && Interaction.target().entity().id() == e.id());
	}

	/** The middle button on everything, with empty hands, in creative. */
	private void picking() {
		say("the key for picking is %s", this.<String>client(mc -> mc.options.keyPickItem.getTranslatedKeyMessage().getString()));

		for (String name : PICKS) {
			List<ChunkData.Entity> all = named(name, 8);

			if (all.isEmpty()) {
				all = named(name, 40);
			}

			if (all.isEmpty()) {
				say("pick %s: there is none", name);
				continue;
			}

			command("gamemode creative @a");
			boolean meant = false;

			for (int i = 0; i < Math.min(4, all.size()) && !meant; i++) {
				meant = over(all.get(i));
			}

			command("clear @a");
			slot(0);
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			say("pick %s%s in creative: %s", name, meant ? "" : " (never under the crosshair)", inHand());
			shot("pick-" + name);
		}
	}

	/** In survival one stands on the thing and looks down at it. The item is the very one that picking gave in creative. */
	private void survivalPicking() {
		for (String name : List.of("steel-chest", "assembling-machine-3", "turbo-transport-belt", "medium-electric-pole")) {
			command("gamemode creative @a");
			boolean meant = false;
			List<ChunkData.Entity> all = named(name, 8);

			for (int i = 0; i < Math.min(4, all.size()) && !meant; i++) {
				meant = over(all.get(i));
			}

			command("clear @a");
			slot(0);
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			String item = inHand();
			command("gamemode survival @a");
			walk();
			this.context.waitTicks(20);
			this.input.lookAt(0, 90);
			this.context.waitTicks(4);
			String under = client(mc -> Interaction.target() == null ? "nothing" : ThroughputClient.any().entity(Interaction.target().entity().proto()).name());
			slot(4);
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			String bar = inHand();
			command("execute as @a run item replace entity @s container.20 from entity @s container.0");
			command("execute as @a run item replace entity @s container.0 with minecraft:air");
			slot(4);
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			String bag = inHand();
			// Something else in hand, and the item in the bag.
			command("clear @a");
			command("item replace entity @a hotbar.4 with minecraft:cobblestone 5");
			command("item replace entity @a container.20 with throughput:item[throughput:sim_item=\"" + item + "\"]");
			slot(4);
			boolean carried = client(mc -> item.equals(called(mc.player.getInventory().getItem(20))));
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			String other = inHand() + (carried ? "" : " (the item had not come into the bag)");
			command("item replace entity @a container.20 with minecraft:air");
			command("clear @a");
			slot(4);
			this.input.pressKey(o -> o.keyPickItem);
			this.context.waitTicks(5);
			shot("pick-survival-" + name);
			say("pick %s in survival, pointing at %s; creative gave %s; with it in the bar: %s; with it in the bag: %s; with cobblestone in hand and it in the bag: %s; without one: %s", name, under, item, bar, bag, other, inHand());
		}

		command("gamemode creative @a");
		fly();
	}

	/** Every kind of screen, and the ones used most at every size there is. */
	private void menus() {
		for (String name : List.of("assembling-machine-3", "steel-chest", "bulk-inserter", "turbo-transport-belt", "medium-electric-pole", "big-mining-drill", "biolab", "train-stop", "roboport",
				"requester-chest", "beacon", "pump", "storage-tank", "electric-furnace", "laser-turret", "nuclear-reactor", "constant-combinator", "decider-combinator", "rocket-silo")) {
			List<ChunkData.Entity> all = named(name, 24);

			if (all.isEmpty()) {
				all = named(name, 90);
			}

			boolean open = false;

			for (int i = 0; i < Math.min(6, all.size()) && !open; i++) {
				if (over(all.get(i))) {
					this.input.pressKey(o -> o.keyUse);
					this.context.waitTicks(6);
					open = client(mc -> mc.gui.screen() instanceof SimScreen);
				}
			}

			say("menu of %s: %s", name, open ? "opens" : "did not open, " + all.size() + " near");

			if (!open) {
				escape();
				continue;
			}

			this.input.setCursorPos(2, 2);
			this.context.waitTicks(2);
			shot("menu-" + name);

			if (name.equals("assembling-machine-3") || name.equals("steel-chest") || name.equals("train-stop")) {
				for (int[] size : new int[][] {{854, 480, 1}, {854, 480, 2}, {1280, 720, 1}, {1280, 720, 3}, {1920, 1080, 2}, {1920, 1080, 4}, {960, 720, 3}}) {
					window(size[0], size[1], size[2]);
					shot("menu-" + name + "-" + size[0] + "x" + size[1] + "-scale" + size[2]);
				}

				window(1280, 720, 2);
			}

			if (name.equals("assembling-machine-3")) {
				recipes();
			}

			escape();
		}
	}

	/** From the machine's screen to another recipe: what one sees of the list, and what typing does. */
	private void recipes() {
		double[] at = client(mc -> {
			SimScreen s = (SimScreen) mc.gui.screen();
			int recipe = Interaction.target() == null ? -1 : Interaction.target().recipe();
			return recipe < 0 ? null : s.buttonCentre(Names.of(Names.Kind.RECIPE, ThroughputClient.any().protos().recipes.get(recipe).name()).getString());
		});

		if (at == null) {
			say("the machine has no recipe to click on");
			return;
		}

		double scale = client(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(3);
		shot("menu-recipe-pointed-at");
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(5);
		shot("menu-recipes");
		this.input.typeChars("gear");
		this.context.waitTicks(5);
		shot("menu-recipes-gear");
		say("a click on the recipe and typing \"gear\": %s", told());
	}

	/** What the pictures cost while something goes on, taken once a tick. */
	private final List<Double> pace = new ArrayList<>();

	private void tick() {
		this.context.waitTick();
		this.pace.add(client(mc -> mc.getFrameTimeNs() / 1e6));
	}

	private void paced(String what) {
		double[] all = this.pace.stream().mapToDouble(d -> d).sorted().toArray();
		say("%s: a picture took %.1f ms in the middle, %.1f in one of twenty, %.1f at worst, of %d looked at", what, all[all.length / 2], all[all.length * 19 / 20], all[all.length - 1], all.length);
		this.pace.clear();
	}

	/** On foot along the main belts, as fast as one runs, and round whatever stands in the way. */
	private void walkBelts() {
		List<ChunkData.Entity> belts = named("turbo-transport-belt", 8);
		int[] ways = new int[16];
		belts.forEach(e -> ways[e.dir() & 15]++);
		int way = IntStream.range(0, 16).boxed().max(Comparator.comparingInt(i -> ways[i])).orElseThrow();
		ChunkData.Entity first = belts.stream().filter(e -> e.dir() == way).findFirst().orElseThrow();
		double dx = way == 4 ? 1 : way == 12 ? -1 : 0;
		double dz = way == 8 ? 1 : way == 0 ? -1 : 0;
		stand(Scale.blocks(first.x() / 256.0), Surfaces.PART_Y + 1.5, Scale.blocks(first.z() / 256.0));
		walk();
		this.context.waitTicks(20);
		this.input.lookAt((float) Math.toDegrees(Math.atan2(-dx, dz)), 8);
		Vec3 from = client(mc -> mc.player.position());
		int stuck = 0;
		int lost = 0;
		Vec3 last = from;
		Map<String, Integer> blocked = new LinkedHashMap<>();
		this.input.holdKey(o -> o.keyUp);
		this.input.holdKey(o -> o.keySprint);

		for (int i = 0; i < 1200; i++) {
			tick();

			if (i % 120 == 0) {
				shot("evening-walk-" + i / 120);
			}

			if (i % 10 != 9) {
				continue;
			}

			Vec3 now = client(mc -> mc.player.position());

			if (now.distanceTo(last) < 0.5) {
				lost += 10;
				stuck++;
				String at = client(mc -> Interaction.target() == null ? "nothing one points at" : ThroughputClient.any().entity(Interaction.target().entity().proto()).name());
				blocked.merge(at, 1, Integer::sum);

				if (stuck == 1 || stuck == 5) {
					shot("evening-stuck-" + stuck);
				}

				// First a jump, then a few steps to the side.
				this.input.holdKeyFor(o -> o.keyJump, 6);

				if (client(mc -> mc.player.position()).distanceTo(now) < 1) {
					this.input.holdKeyFor(stuck % 4 < 2 ? o -> o.keyRight : o -> o.keyLeft, 14);
				}
			}

			last = now;
		}

		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);
		Vec3 to = client(mc -> mc.player.position());
		say("60 s on foot along the belts, way %d: %.0f blocks got, stopped %d times by %s, height at the end %.1f above the ground", way, to.distanceTo(from), stuck, blocked, to.y - Surfaces.PART_Y);
		paced("on foot along the belts");
		shot("evening-walk-end");
	}

	/** A place two steps before a machine with nothing between, in blocks, or null. */
	private double[] free(ChunkData.Entity e, int[] size, double angle) {
		double x = Scale.blocks(e.x() / 256.0);
		double z = Scale.blocks(e.z() / 256.0);
		double near = Math.max(size[0], size[1]) * 1.45;

		return host(s -> {
			for (double d = near; d < near + 5; d += 0.5) {
				ChunkData.Entity o = SimHost.active().at(player(s).level(), BlockPos.containing(x + Math.sin(angle) * d, Surfaces.PART_Y, z + Math.cos(angle) * d));

				if (o != null && o.id() != e.id()) {
					return null;
				}
			}

			return new double[] {x + Math.sin(angle) * (near + 4), z + Math.cos(angle) * (near + 4)};
		});
	}

	/** From the ground, two steps away, as one walks up to them. */
	private void tenMachines() {
		command("effect give @a minecraft:night_vision infinite 0 true");

		for (String name : List.of("assembling-machine-3", "beacon", "electric-furnace", "chemical-plant", "bulk-inserter", "roboport", "big-mining-drill", "rocket-silo", "oil-refinery", "laser-turret")) {
			List<ChunkData.Entity> all = named(name, 40);

			if (all.isEmpty()) {
				say("no %s far and wide", name);
				continue;
			}

			ChunkData.Entity e = all.getFirst();
			int[] size = size(name);
			double[] free = null;

			for (int k = 0; k < Math.min(60, all.size()) && free == null; k++) {
				e = all.get(k);

				for (int a = 0; a < 16 && free == null; a++) {
					free = free(e, size, a * Math.PI / 8);
				}
			}

			if (free == null) {
				say("no free place before a %s", name);
				continue;
			}

			fly();
			stand(free[0], Surfaces.PART_Y + 0.2, free[1]);
			look(new Vec3(Scale.blocks(e.x() / 256.0), Surfaces.PART_Y + 1.6, Scale.blocks(e.z() / 256.0)));
			shot("evening-machine-" + name);
			rest(0.4);
			shot("evening-machine-" + name + "-later");
		}
	}

	/** Free ground, ten long and nine deep, near the base; the line is built there by hand. */
	private void lineInTheFactory() {
		int[] free = host(s -> {
			for (int far = 0; far < 160; far += 4) {
				for (int side = 0; side < 4; side++) {
					for (int along = -far; along <= far; along += 4) {
						int tx = BASE_X + (side == 0 ? far : side == 1 ? -far : along);
						int tz = BASE_Z + (side == 2 ? far : side == 3 ? -far : along);
						boolean clear = true;

						for (int i = 0; i < 90 && clear; i++) {
							clear = SimHost.active().at(player(s).level(), new BlockPos(Scale.block(tx + i % 10), Surfaces.PART_Y, Scale.block(tz - 1 + i / 10))) == null;
						}

						if (clear) {
							return new int[] {tx, tz};
						}
					}
				}
			}

			return null;
		});
		check(free != null, "no free ground near the base");
		this.ox = free[0] - 5;
		this.oz = free[1] - 30;
		this.y = Surfaces.PART_Y;
		building();
	}

	/** Up to a train: what it says, what a click does, whether one can stand on it. */
	/** A walk through the whole factory as its owner takes it: low over the machines, then on foot among them; by day, and the last way by night. */
	private void stroll() {
		double[][] ways = {{-64, -660, -64, 60}, {-190, -600, -190, 120}, {-330, -480, 60, -480}, {-330, -300, 60, -300}, {-330, -120, 60, -120}};

		for (int w = 0; w < ways.length; w++) {
			command("time set " + (w == ways.length - 1 ? "midnight" : "noon"));
			double[] a = ways[w];
			double far = Math.hypot(a[2] - a[0], a[3] - a[1]);
			int steps = (int) (far / 45);
			fly();

			for (int i = 0; i < steps; i++) {
				double k = i / (double) steps;
				double bx = Scale.blocks(a[0] + (a[2] - a[0]) * k);
				double bz = Scale.blocks(a[1] + (a[3] - a[1]) * k);
				stand(bx, Surfaces.PART_Y + 9, bz);
				look(new Vec3(bx + (a[2] - a[0]) / far * 20, Surfaces.PART_Y + 1, bz + (a[3] - a[1]) / far * 20));
				rest(1.2);
				shot(String.format(Locale.ROOT, "stroll-%d-%02d-over", w, i));

				if (i % 3 == 1) {
					// Down to where one lands, and a look round at the height of one's eyes.
					walk();
					this.context.waitTicks(30);

					for (int yaw = 0; yaw < 360; yaw += 120) {
						this.input.lookAt(yaw, 5);
						this.context.waitTicks(6);
						shot(String.format(Locale.ROOT, "stroll-%d-%02d-foot-%d", w, i, yaw));
					}

					fly();
				}
			}
		}

		command("time set noon");
	}

	private void trainByFoot() {
		SectionFrame frame = new SectionFrame();
		double[] found = null;

		for (ChunkData.Entity stop : named("train-stop", 40).stream().limit(40).toList()) {
			SimHost.active().setView(QA_VIEW, 0, stop.x() >> 13, stop.z() >> 13, 1, 0);
			this.context.waitTicks(3);
			SimHost.active().copySections(QA_VIEW, frame);

			for (SectionFrame.Section s : frame.sections) {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES) && found == null; i++) {
					SectionFrame.Carriage c = s.carriage(i);

					if (c.speed() == 0 && c.height() == 0) {
						found = new double[] {c.x() / 256.0, c.z() / 256.0, c.orientation() / 65536.0 * Math.TAU};
					}
				}
			}

			if (found != null) {
				break;
			}
		}

		check(found != null, "no train stands at a stop near the base");
		double bx = Scale.blocks(found[0]);
		double bz = Scale.blocks(found[1]);
		// Beside it, across its length.
		fly();
		stand(bx + Math.cos(found[2]) * 5, Surfaces.PART_Y + 0.5, bz + Math.sin(found[2]) * 5);
		look(new Vec3(bx, Surfaces.PART_Y + 2, bz));
		this.context.waitTicks(4);
		shot("evening-train");
		String name = client(mc -> Interaction.target() == null ? "nothing" : ThroughputClient.any().entity(Interaction.target().entity().proto()).name());
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("evening-train-clicked");
		say("pointing at a train one points at %s; a click gives %s", name, told());
		escape();
		walk();
		this.context.waitTicks(10);
		Vec3 from = client(mc -> mc.player.position());
		look(new Vec3(bx, from.y + 1.6, bz));
		this.input.holdKeyFor(o -> o.keyUp, 30);
		Vec3 to = client(mc -> mc.player.position());
		shot("evening-into-a-train");
		say("walking at a train from 5 blocks beside its middle one gets %.2f blocks, to %.2f from its middle", to.distanceTo(from), Math.hypot(to.x - bx, to.z - bz));
		fly();
		stand(bx, Surfaces.PART_Y + 9, bz);
		walk();
		this.context.waitTicks(40);
		this.input.pressKey(o -> o.keyTogglePerspective);
		this.context.waitTicks(4);
		shot("evening-on-a-train-from-outside");
		this.input.pressKey(o -> o.keyTogglePerspective);
		this.input.pressKey(o -> o.keyTogglePerspective);
		double up = client(mc -> mc.player.getY()) - Surfaces.PART_Y;
		shot("evening-on-a-train");
		say("dropped onto a train one stands %.2f blocks above the ground", up);
		fly();
	}

	// ---- a row with a bend, sweeps, riding, what one carries ----

	/** The keys as somebody has them who picks with F: that key does nothing else. */
	private void own() {
		bind(o -> o.keySwapOffhand, InputConstants.KEY_G);
		bind(o -> o.keyPickItem, InputConstants.KEY_F);
	}

	/** Part of the scenery by its middle, in tiles, for what is not square. */
	private void set(String name, double cx, double cz, int dir) {
		this.game.getServer().runOnServer(s -> {
			Protos protos = SimHost.active().protos();
			int proto = IntStream.range(0, protos.entities.size()).filter(i -> protos.entities.get(i).name().equals(name)).findFirst().orElseThrow();
			SimHost.active().place(player(s), new PlacePayload(this.y, proto, (int) Math.round((this.ox + cx) * 256), (int) Math.round((this.oz + cz) * 256), (byte) dir, (byte) protos.baseQuality));
		});
		this.context.waitTicks(4);
	}

	/** R until the shape points that way, as one presses it while looking at it. Returns how often. */
	private int turnTo(int dir) {
		int n = 0;

		while (n < 4 && facing() != dir) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
			n++;
		}

		return n;
	}

	/** A row that runs east is picked and carried on with a bend to the south, in the three ways one can stand to it. */
	private void bend() {
		own();
		command("clear @a");

		for (int i = 0; i < 4; i++) {
			check(scenery("transport-belt", 4 + i, 50, 4) && scenery("transport-belt", 24 + i, 50, 4), "a row to go on with");
		}

		// From the side, walking sideways, the look not turned.
		walk();
		slot(0);
		stand(x(7.5), this.y, z(53));
		look(new Vec3(x(7.5), this.y + 0.3, z(50.5)));
		shot("bend-side-0");
		this.input.pressKey(InputConstants.KEY_F);
		this.context.waitTicks(5);
		look(new Vec3(x(8.5), this.y, z(50.5)));
		shot("bend-side-1-picked");
		say("bend from the side: picked %s from a belt that runs 4, the shape points %d", inHand(), facing());
		int turns = turnTo(4);
		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(4);
		this.input.holdKeyFor(o -> o.keyRight, 50);
		this.context.waitTicks(2);
		shot("bend-side-2-row");
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		shot("bend-side-3-turned");
		this.input.holdKeyFor(o -> o.keyDown, 34);
		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("bend-side-4-done");
		field("bend from the side, " + turns + " turns before and 1 at the bend", 3, 49, 16, 10);
		say("after it %s", told());
		escape();

		// Along it, on top of the row, looking where it goes; at the bend one turns round oneself.
		command("clear @a");
		slot(0);
		stand(x(27.5), this.y, z(53));
		look(new Vec3(x(27.5), this.y + 0.3, z(50.5)));
		this.input.pressKey(InputConstants.KEY_F);
		this.context.waitTicks(5);
		int picked = facing();
		stand(x(25.6), this.y + 0.5, z(50.5));
		look(new Vec3(x(28.6), this.y, z(50.5)));
		int then = facing();
		shot("bend-along-1-picked-and-turned");
		turns = turnTo(4);
		say("bend along it: when picked the shape points %d, having turned to the row %d; R pressed %d times to make it run on", picked, then, turns);
		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(3);
		this.input.holdKeyFor(o -> o.keyUp, 24);
		shot("bend-along-2-row");
		Vec3 at = client(mc -> mc.player.position());
		this.input.releaseKey(o -> o.keyUse);
		look(new Vec3(at.x, this.y, at.z + 5));
		say("having turned to the south at the corner, no key pressed, the shape points %d", facing());
		shot("bend-along-3-turned");
		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(3);
		this.input.holdKeyFor(o -> o.keyUp, 24);
		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("bend-along-4-done");
		field("bend along it", 23, 49, 14, 12);
		escape();

		// Picked, then looked at from all round: what each rule makes of it.
		command("clear @a");
		slot(0);
		stand(x(5.5), this.y, z(53));
		look(new Vec3(x(5.5), this.y + 0.3, z(50.5)));
		this.input.pressKey(InputConstants.KEY_F);
		this.context.waitTicks(5);
		StringBuilder round = new StringBuilder();
		double[][] ways = {{0, -2}, {2, 0}, {0, 2}, {-2, 0}};

		for (int i = 0; i < 4; i++) {
			stand(x(10.5), this.y, z(47));
			look(new Vec3(x(10.5 + ways[i][0]), this.y, z(47 + ways[i][1])));
			round.append(' ').append(facing());
			shot("bend-round-" + "nesw".charAt(i));
		}

		say("picked from a belt that runs 4; looking north, east, south, west the shape points%s", round);
	}

	/** Rows in one sweep: with the mouse, slowly and in a jerk, and flying sideways as fast as one can. */
	private void sweeps() {
		own();
		command("clear @a");
		inBag(0, "transport-belt");
		inBag(1, "small-electric-pole");
		slot(0);

		for (double[] s : new double[][] {{0.4, 20}, {1.5, 23}, {5, 26}}) {
			walk();
			stand(x(46), this.y, z(s[1] + 4));
			look(new Vec3(x(41.5), this.y, z(s[1] + 0.5)));
			turnTo(4);
			this.input.holdKey(o -> o.keyUse);
			this.context.waitTicks(2);
			double at = 41.5;

			while (at < 50.5) {
				at = Math.min(50.5, at + s[0]);
				float[] turn = aim(new Vec3(x(at), this.y, z(s[1] + 0.5)));
				this.input.lookAt(turn[0], turn[1]);
				this.context.waitTick();
			}

			this.input.releaseKey(o -> o.keyUse);
			this.context.waitTicks(10);
			shot("sweep-mouse-" + (int) (s[0] * 10));
			field(String.format(Locale.ROOT, "swept with the mouse, %.1f tiles a tick, meant 41 to 50", s[0]), 40, (int) s[1] - 1, 13, 4);
			escape();
		}

		fly();
		stand(x(30), this.y + 3, z(46));
		look(new Vec3(x(30), this.y, z(42.5)));
		turnTo(4);
		this.input.holdKey(o -> o.keyUse);
		this.input.holdKey(o -> o.keySprint);
		this.input.holdKeyFor(o -> o.keyRight, 40);
		this.input.releaseKey(o -> o.keySprint);
		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(15);
		shot("sweep-flying");
		say("flown sideways for 40 ticks, to tile %.1f", client(mc -> mc.player.getX()) / Scale.BLOCKS_PER_TILE - this.ox);
		field("flown sideways with the button held", 28, 40, 34, 5);
		walk();
	}

	private float[] aim(Vec3 at) {
		return client(mc -> {
			Vec3 d = at.subtract(mc.player.getEyePosition());
			return new float[] {(float) Math.toDegrees(Math.atan2(-d.x, d.z)), (float) -Math.toDegrees(Math.atan2(d.y, Math.hypot(d.x, d.z)))};
		});
	}

	/** Standing still on belts that go through a splitter, round two bends and under the ground. */
	private void rideAll() {
		fly();
		stand(x(50), this.y + 4, z(68));

		for (int i = 0; i < 5; i++) {
			scenery("transport-belt", 45 + i, 66, 4);
		}

		set("splitter", 50.5, 67, 4);

		for (int i = 0; i < 4; i++) {
			scenery("transport-belt", 51 + i, 66, 4);
			scenery("transport-belt", 51 + i, 67, 4);
		}

		scenery("transport-belt", 55, 66, 8);
		scenery("transport-belt", 55, 67, 8);
		scenery("transport-belt", 55, 68, 8);
		scenery("transport-belt", 55, 69, 12);

		for (int i = 0; i < 4; i++) {
			scenery("transport-belt", 54 - i, 69, 12);
		}

		scenery("underground-belt", 50, 69, 12);
		scenery("underground-belt", 46, 69, 12);
		scenery("transport-belt", 45, 69, 12);
		stand(x(50), this.y + 5, z(72));
		look(new Vec3(x(50.5), this.y, z(67.5)));
		shot("rideall-0-from-above");
		stand(x(45.5), this.y + 1, z(66.5));
		walk();
		this.context.runOnClient(mc -> mc.options.setCameraType(net.minecraft.client.CameraType.FIRST_PERSON));
		look(new Vec3(x(60), this.y + 1, z(66.5)));
		StringBuilder way = new StringBuilder();

		for (int i = 0; i < 48; i++) {
			way.append(this.<String>client(mc -> String.format(Locale.ROOT, " %.1f/%.1f^%.1f", mc.player.getX() / Scale.BLOCKS_PER_TILE - this.ox, mc.player.getZ() / Scale.BLOCKS_PER_TILE - this.oz, mc.player.getY() - this.y)));

			if (i % 4 == 0) {
				shot(String.format(Locale.ROOT, "rideall-%02d", i / 4));
			}

			rest(0.25);
		}

		say("standing still, tile by tile each quarter of a second (and blocks above the ground):%s", way);
	}

	private static final List<String> CARRIED = List.of("transport-belt", "splitter", "inserter", "assembling-machine-1", "small-electric-pole", "big-electric-pole", "stone-furnace", "steam-engine", "rail", "locomotive",
			"iron-chest", "pipe", "gun-turret", "stone-wall", "radar", "nuclear-reactor", "solar-panel", "train-stop", "iron-plate", "coal");

	/** What one carries: in the hand, in the other, seen by others, dropped with Q, in frames. */
	private void carriedThings() {
		own();
		command("clear @a");
		walk();
		slot(0);
		stand(x(12.5), this.y, z(70));

		for (String item : CARRIED) {
			inBag(0, item);
			this.input.lookAt(180, 10);
			this.context.waitTicks(12);
			shot("hand-" + item);
		}

		command("item replace entity @a weapon.offhand with throughput:item[throughput:sim_item=\"assembling-machine-1\"]");
		inBag(0, "inserter");
		this.context.waitTicks(12);
		shot("hand-both");
		this.context.runOnClient(mc -> mc.options.setCameraType(net.minecraft.client.CameraType.THIRD_PERSON_FRONT));
		this.context.waitTicks(4);
		shot("hand-from-outside");
		this.context.runOnClient(mc -> mc.options.setCameraType(net.minecraft.client.CameraType.FIRST_PERSON));
		command("item replace entity @a weapon.offhand with air");

		for (int i = 0; i < 9; i++) {
			inBag(i, CARRIED.get(i));
		}

		for (int i = 0; i < 9; i++) {
			slot(i);
			this.input.lookAt(140 + i * 10, 20);
			this.context.waitTicks(2);
			this.input.pressKey(o -> o.keyDrop);
			this.context.waitTicks(3);
		}

		rest(1.5);

		for (double[] far : new double[][] {{1.5, 0}, {5, 1}, {12, 3}, {24, 6}}) {
			hang(x(12.5), this.y + far[1], z(70) + far[0]);
			look(new Vec3(x(12.5), this.y, z(69)));
			shot("dropped-from-" + (int) far[0]);
		}

		int bx = (int) x(28);
		int bz = (int) z(68);
		command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:smooth_stone", bx, this.y, bz, bx + 9, this.y + 1, bz));

		for (int i = 0; i < CARRIED.size(); i++) {
			command(String.format(Locale.ROOT, "summon minecraft:item_frame %d %d %d {Facing:3b,Item:{id:\"throughput:item\",count:1,components:{\"throughput:sim_item\":\"%s\"}}}", bx + i % 10, this.y + 1 - i / 10, bz + 1, CARRIED.get(i)));
		}

		hang(bx + 5, this.y + 0.2, bz + 5);
		look(new Vec3(bx + 5, this.y + 1, bz));
		rest(0.5);
		shot("frames");
		walk();
	}

	// ---- the same in the big factory ----

	/** F on a belt that runs, on bent track and on carriages, from the ground, and what the shape does then. */
	private void pickBig() {
		own();

		for (int way : new int[] {4, 0}) {
			List<ChunkData.Entity> belts = near(BASE_X, BASE_Z, 8, e -> SimHost.active().protos().entity(e.proto()).name().equals("turbo-transport-belt") && e.dir() == way);

			if (belts.isEmpty() || !over(belts.getFirst())) {
				say("no belt that runs %d could be pointed at", way);
				continue;
			}

			command("clear @a");
			slot(0);
			shot("pickbig-belt-" + way + "-before");
			this.input.pressKey(InputConstants.KEY_F);
			this.context.waitTicks(5);
			say("F on a belt that runs %d: %s in hand; the shape points %d", way, inHand(), facing());
			shot("pickbig-belt-" + way + "-after");
		}

		for (String name : List.of("curved-rail-a", "curved-rail-b", "half-diagonal-rail", "straight-rail")) {
			List<ChunkData.Entity> all = named(name, 40);
			boolean meant = false;

			for (int i = 0; i < Math.min(6, all.size()) && !meant; i++) {
				meant = over(all.get(i));
			}

			command("clear @a");
			slot(0);
			this.input.pressKey(InputConstants.KEY_F);
			this.context.waitTicks(5);
			say("F on %s%s: %s in hand; the shape points %d", name, meant ? "" : " (never under the crosshair)", inHand(), facing());
			shot("pickbig-" + name);
		}

		SectionFrame frame = new SectionFrame();
		double[] found = null;

		for (ChunkData.Entity stop : named("train-stop", 40).stream().limit(40).toList()) {
			SimHost.active().setView(QA_VIEW, 0, stop.x() >> 13, stop.z() >> 13, 1, 0);
			this.context.waitTicks(3);
			SimHost.active().copySections(QA_VIEW, frame);

			for (SectionFrame.Section s : frame.sections) {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES) && found == null; i++) {
					SectionFrame.Carriage c = s.carriage(i);

					if (c.speed() == 0 && c.height() == 0) {
						found = new double[] {c.x() / 256.0, c.z() / 256.0, c.orientation() / 65536.0 * Math.TAU};
					}
				}
			}

			if (found != null) {
				break;
			}
		}

		check(found != null, "no train stands at a stop near the base");
		double bx = Scale.blocks(found[0]);
		double bz = Scale.blocks(found[1]);

		for (String mode : List.of("creative", "survival")) {
			command("gamemode creative @a");
			hang(bx + Math.cos(found[2]) * 4, Surfaces.PART_Y + 0.5, bz + Math.sin(found[2]) * 4);
			command("clear @a");
			slot(3);

			if (mode.equals("survival")) {
				inBag(20, "locomotive");
				inBag(21, "cargo-wagon");
				inBag(22, "fluid-wagon");
				command("gamemode survival @a");
			}

			look(new Vec3(bx, Surfaces.PART_Y + 2, bz));
			this.context.waitTicks(4);
			this.input.pressKey(InputConstants.KEY_F);
			this.context.waitTicks(5);
			say("F on a carriage in %s: %s in hand", mode, inHand());
			shot("pickbig-carriage-" + mode);
			look(new Vec3(bx + Math.cos(found[2]) * 7, Surfaces.PART_Y, bz + Math.sin(found[2]) * 7));
			shot("pickbig-carriage-over-the-ground-" + mode);
		}

		command("gamemode creative @a");
	}

	/** Standing still on the main belts of the factory. */
	private void rideBig() {
		List<ChunkData.Entity> belts = named("turbo-transport-belt", 8);
		ChunkData.Entity first = belts.get(belts.size() / 3);
		stand(Scale.blocks(first.x() / 256.0), Surfaces.PART_Y + 1.5, Scale.blocks(first.z() / 256.0));
		walk();
		StringBuilder way = new StringBuilder();
		Vec3 last = client(mc -> mc.player.position());
		int still = 0;

		for (int i = 0; i < 60; i++) {
			rest(0.5);
			Vec3 now = client(mc -> mc.player.position());
			way.append(String.format(Locale.ROOT, " %.1f", now.distanceTo(last) * 2));
			still = now.distanceTo(last) < 0.1 ? still + 1 : 0;
			last = now;

			if (i % 5 == 0) {
				shot(String.format(Locale.ROOT, "ridebig-%02d", i / 5));
			}

			if (still == 6) {
				String at = client(mc -> Interaction.target() == null ? "nothing one points at" : ThroughputClient.any().entity(Interaction.target().entity().proto()).name());
				say("carried no further after %.0f s, pointing at %s", i / 2.0, at);
				shot("ridebig-stopped");
				break;
			}
		}

		say("carried by the main belts, blocks a second each half second:%s", way);
		fly();
	}

	/** From one place to another far off: what is there at the first sight, and how soon the rest. */
	private void firstSight() {
		for (String name : List.of("big-electric-pole", "medium-electric-pole", "stone-wall", "substation")) {
			List<ChunkData.Entity> all = near(BASE_X + 300, BASE_Z + 200, 10, e -> SimHost.active().protos().entity(e.proto()).name().equals(name));

			if (all.isEmpty()) {
				say("no %s there", name);
				continue;
			}

			ChunkData.Entity e = all.get(all.size() / 2);
			fly();
			stand(Scale.blocks(BASE_X), Surfaces.PART_Y + 20, Scale.blocks(BASE_Z));
			this.input.lookAt(0, 5);
			command(String.format(Locale.ROOT, "teleport @a %.2f %d %.2f", Scale.blocks(e.x() / 256.0) + 1, Surfaces.PART_Y + 2, Scale.blocks(e.z() / 256.0) - 9));
			long from = System.nanoTime();
			int n = 0;

			for (double at : new double[] {0, 0.3, 0.7, 1.5, 3}) {
				while ((System.nanoTime() - from) / 1e9 < at) {
					this.context.waitTick();
				}

				shot("sight-" + name + "-" + n++);
			}
		}
	}

	// ---- statistics ----

	private static StatisticsScreen page(Minecraft mc) {
		return mc.gui.screen() instanceof StatisticsScreen s ? s : null;
	}

	/** The mouse to a place in the page's own pixels. */
	private void to(double x, double y) {
		double k = client(mc -> (double) mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth() * page(mc).scale());
		this.input.setCursorPos(x * k, y * k);
		this.context.waitTicks(3);
	}

	private void click(double x, double y, int button) {
		to(x, y);
		this.input.pressMouse(button);
		this.context.waitTicks(2);
	}

	private boolean answered(String what) {
		long from = System.nanoTime();

		try {
			this.context.waitFor(mc -> page(mc) != null && page(mc).ready(), 200);
			this.context.waitTicks(4);
			double took = (System.nanoTime() - from) / 1e9;

			if (took > 1) {
				say("%s: %.1f s until it was there", what, took);
			}

			return true;
		} catch (AssertionError e) {
			say("%s: no answer after 10 s", what);
			return false;
		}
	}

	/** By a click on it, as one finds it. */
	private void tab(StatisticsScreen.Tab t) {
		int[] at = client(mc -> {
			try {
				Method m = StatisticsScreen.class.getDeclaredMethod("tabAt", StatisticsScreen.Tab.class);
				Field top = StatisticsScreen.class.getDeclaredField("top");
				m.setAccessible(true);
				top.setAccessible(true);
				return new int[] {(int) m.invoke(page(mc), t) + 13, top.getInt(page(mc)) - 14};
			} catch (ReflectiveOperationException e) {
				throw new IllegalStateException(e);
			}
		});
		click(at[0], at[1], InputConstants.MOUSE_BUTTON_LEFT);
		answered("page " + t);
	}

	/** A click on what is called so. */
	private boolean button(String name) {
		int[] at = client(mc -> page(mc).children().stream().filter(c -> c instanceof AbstractWidget w && w.getMessage().getString().equals(name)).map(c -> (AbstractWidget) c)
				.map(w -> new int[] {w.getX() + w.getWidth() / 2, w.getY() + w.getHeight() / 2}).findFirst().orElse(null));

		if (at == null) {
			say("there is no button %s", name);
			return false;
		}

		click(at[0], at[1], InputConstants.MOUSE_BUTTON_LEFT);
		return true;
	}

	private String lists() {
		return client(mc -> "left " + page(mc).names(0).stream().limit(6).toList() + " of " + page(mc).names(0).size() + ", right " + page(mc).names(1).stream().limit(6).toList() + " of " + page(mc).names(1).size());
	}

	private void statistics() {
		walk();
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(1);
		shot("stat-00-first-look");
		check(client(mc -> page(mc) != null), "P does not open them");
		answered("the first page");
		shot("stat-01-items");
		say("items: %s", lists());

		for (StatisticsScreen.Tab t : StatisticsScreen.Tab.values()) {
			tab(t);
			this.input.setCursorPos(2, 2);
			this.context.waitTicks(3);
			shot("stat-02-" + t.name().toLowerCase(Locale.ROOT));
		}

		tab(StatisticsScreen.Tab.ITEMS);

		for (String span : List.of("5s", "1h", "50h", "All")) {
			button(span);
			answered("span " + span);
			shot("stat-03-span-" + span);
		}

		button("10m");
		answered("span 10m");

		// Another planet, from the list.
		int[] planets = client(mc -> page(mc).planets());
		click(planets[0], planets[1], InputConstants.MOUSE_BUTTON_LEFT);
		shot("stat-04-planets-open");
		click(planets[0], planets[1] + 14 * 3, InputConstants.MOUSE_BUTTON_LEFT);
		answered("another planet");
		shot("stat-05-another-planet");
		say("another planet: %s", lists());
		planets = client(mc -> page(mc).planets());
		click(planets[0], planets[1], InputConstants.MOUSE_BUTTON_LEFT);
		click(planets[0], planets[1] + 14 * 2, InputConstants.MOUSE_BUTTON_LEFT);
		answered("back");
		shot("stat-06-planet-again");

		// One line alone, then with others, then all again.
		int[] row = client(mc -> page(mc).rowAt(0, 1));
		click(row[0], row[1], InputConstants.MOUSE_BUTTON_LEFT);
		answered("one line");
		shot("stat-07-one-line");
		say("one click on a row: %d lines are drawn", this.<Integer>client(mc -> page(mc).drawn()));
		click(row[0], row[1], InputConstants.MOUSE_BUTTON_LEFT);
		answered("all lines");
		say("a second click on it: %d lines are drawn", this.<Integer>client(mc -> page(mc).drawn()));
		click(row[0], row[1], InputConstants.MOUSE_BUTTON_RIGHT);
		answered("without one");
		say("a right click: %d lines are drawn", this.<Integer>client(mc -> page(mc).drawn()));
		shot("stat-08-without-one");
		click(row[0], row[1], InputConstants.MOUSE_BUTTON_LEFT);
		int[] graph = client(mc -> page(mc).graphAt(0));
		to(graph[0], graph[1]);
		shot("stat-09-over-the-graph");
		to(row[0], row[1]);
		shot("stat-10-over-a-row");

		// The search: P is a letter in it.
		button("Search");
		this.input.typeChars("copper p");
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(4);
		answered("search");
		shot("stat-11-search");
		say("typing in the search and pressing P: the page is %s; %s", client(mc -> page(mc) != null) ? "still open" : "CLOSED", client(mc -> page(mc) != null) ? lists() : "");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		say("Escape out of the search: the page is %s", client(mc -> page(mc) != null) ? "still open" : "closed");
		escape();
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		answered("opened again");
		shot("stat-12-opened-again");
		say("opened again: %s", lists());
		button("Search");

		for (int i = 0; i < 12; i++) {
			this.input.pressKey(InputConstants.KEY_BACKSPACE);
		}

		int[] free = client(mc -> page(mc).graphAt(0));
		click(free[0], free[1], InputConstants.MOUSE_BUTTON_LEFT);
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		say("P with the mouse on the graph: the page is %s", client(mc -> page(mc) != null) ? "still open" : "closed");
		escape();

		// The electricity as a pole tells it, and as the page does.
		for (ChunkData.Entity e : named("medium-electric-pole", 24).stream().limit(6).toList()) {
			if (over(e)) {
				this.input.pressKey(o -> o.keyUse);
				this.context.waitTicks(10);
				shot("stat-13-pole");
				say("the pole: %s", told());
				this.input.pressKey(InputConstants.KEY_P);
				this.context.waitTicks(6);
				say("P with a machine's menu open: %s", client(mc -> page(mc) != null) ? "the statistics" : "nothing new");
				shot("stat-14-p-over-a-menu");
				escape();
				break;
			}
		}

		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		tab(StatisticsScreen.Tab.POWER);
		button("5s");
		answered("electricity");
		shot("stat-15-electricity-now");
		button("10m");
		answered("electricity");

		for (int[] size : new int[][] {{3024, 1898, 5}, {854, 480, 2}, {1280, 720, 3}}) {
			window(size[0], size[1], size[2]);

			for (StatisticsScreen.Tab t : size[0] > 3000 ? List.of(StatisticsScreen.Tab.POWER, StatisticsScreen.Tab.MACHINES, StatisticsScreen.Tab.IDLE, StatisticsScreen.Tab.ITEMS)
					: List.of(StatisticsScreen.Tab.POWER, StatisticsScreen.Tab.ITEMS)) {
				tab(t);
				this.input.setCursorPos(2, 2);
				this.context.waitTicks(3);
				shot("stat-20-" + size[0] + "-" + t.name().toLowerCase(Locale.ROOT));
			}

			say("in %d x %d, scale %d: %d rows of a list", size[0], size[1], size[2], this.<Integer>client(mc -> page(mc).rows()));
		}

		window(1280, 720, 2);
		escape();
	}

	/** What has been built by hand must be what the page says was built. */
	private void built() {
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		answered("after building");
		tab(StatisticsScreen.Tab.MACHINES);
		button("10m");
		answered("after building");
		shot("stat-30-built");
		say("built in the last 10 min: %s", lists());
		escape();
	}

	// ---- smoke and steam ----

	private int status(ChunkData.Entity e) {
		return host(s -> SimHost.active().entity(e.id()).status());
	}

	/** One that works, or one that does not, with free ground before it. */
	private ChunkData.Entity one(String name, boolean works, double[] at) {
		int[] size = size(name);

		for (ChunkData.Entity e : named(name, 50).stream().limit(120).toList()) {
			if ((status(e) == Layout.STATUS_WORKING) != works) {
				continue;
			}

			for (int a = 0; a < 16; a++) {
				double[] free = free(e, size, a * Math.PI / 8);

				if (free != null) {
					at[0] = free[0];
					at[1] = free[1];
					return e;
				}
			}
		}

		return null;
	}

	private void before(ChunkData.Entity e, String name, double[] at, String picture) {
		double top = host(s -> Volume.of(SimHost.active().protos().entity(e.proto())).top());
		fly();
		stand(at[0], Surfaces.PART_Y + 0.2, at[1]);
		look(new Vec3(Scale.blocks(e.x() / 256.0), Surfaces.PART_Y + top * 0.8, Scale.blocks(e.z() / 256.0)));
		rest(0.6);
		shot(picture + name);
	}

	/** From further off, and from above. */
	private void from(ChunkData.Entity e, String name, double away, double up, String picture) {
		double x = Scale.blocks(e.x() / 256.0);
		double z = Scale.blocks(e.z() / 256.0);
		fly();
		stand(x + away * 0.7, Surfaces.PART_Y + up, z + away * 0.7);
		look(new Vec3(x, Surfaces.PART_Y + 3, z));
		rest(0.6);
		shot(picture + name);
	}

	private void sky(String when) {
		say("%s: the clock of this sky stands at %d of 24000", when, this.<Long>client(mc -> Math.floorMod(mc.level.getDefaultClockTime(), 24_000L)));
	}

	private void smoke() {
		sky("smoke");

		for (String name : List.of("boiler", "steam-engine", "steam-turbine", "heat-exchanger", "stone-furnace", "steel-furnace", "electric-furnace", "foundry", "oil-refinery", "chemical-plant", "big-mining-drill",
				"assembling-machine-3", "rocket-silo")) {
			double[] at = new double[2];
			ChunkData.Entity e = one(name, true, at);

			if (e == null) {
				say("no %s that works and stands free", name);
			} else {
				before(e, name, at, "smoke-near-");

				if (name.equals("boiler") || name.equals("steam-turbine") || name.equals("steel-furnace") || name.equals("electric-furnace")) {
					from(e, name, 45, 16, "smoke-45-");
					from(e, name, 75, 24, "smoke-75-");
				}
			}

			if (List.of("boiler", "steam-engine", "steam-turbine", "steel-furnace", "chemical-plant").contains(name)) {
				e = one(name, false, at);

				if (e == null) {
					say("no %s that stands still and is free", name);
				} else {
					before(e, name, at, "smoke-still-");
				}
			}
		}

		// The same with the shader pack, by the key Iris has for it.
		if (!shaders()) {
			return;
		}

		for (String name : List.of("boiler", "steam-turbine", "steel-furnace")) {
			double[] at = new double[2];
			ChunkData.Entity e = one(name, true, at);

			if (e != null) {
				before(e, name, at, "shader-smoke-near-");
				from(e, name, 45, 16, "shader-smoke-45-");
			}
		}

		shaders();
	}

	private boolean shaders() {
		KeyMapping key = client(mc -> Arrays.stream(mc.options.keyMappings).filter(k -> k.getName().equals("iris.keybind.toggleShaders")).findFirst().orElse(null));

		if (key == null) {
			say("Iris is not there");
			return false;
		}

		this.input.pressKey(key);
		rest(6);
		return true;
	}

	// ---- the way into the distance ----

	/** The server sends no more land than it has been told of. */
	private void chunks(int chunks) {
		this.context.runOnClient(mc -> {
			mc.options.renderDistance().set(chunks);
			mc.options.broadcastOptions();
		});
	}

	private void render(int chunks) {
		chunks(chunks);
		this.context.waitTicks(20);

		try {
			this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 600);
		} catch (AssertionError e) {
			say("at %d chunks not everything was drawn after 30 s", chunks);
		}

		rest(2);
	}

	private void distance() {
		sky("distance");
		say("Distant Horizons is %s; the game is set to %d chunks", FabricLoader.getInstance().isModLoaded("distanthorizons") ? "there" : "NOT there", client(mc -> mc.options.renderDistance().get()));
		fly();
		double x = Scale.blocks(BASE_X);
		double z = Scale.blocks(BASE_Z);
		render(8);
		stand(x, Surfaces.PART_Y + 60, z);
		rest(15);

		for (int yaw = 0; yaw < 360; yaw += 90) {
			this.input.lookAt(yaw, 16);
			rest(2);
			shot("far-8-" + yaw);
		}

		// Nothing moves but the factory: what differs between these is flicker.
		for (int i = 0; i < 6; i++) {
			shot("far-still-" + i);
			this.context.waitTicks(4);
		}

		// The same places drawn as near ones: they should have the same colours.
		render(24);

		for (int yaw = 0; yaw < 360; yaw += 90) {
			this.input.lookAt(yaw, 16);
			rest(1);
			shot("far-24-" + yaw);
		}

		render(8);
		stand(x, Surfaces.PART_Y + 28, z);
		this.input.lookAt(90, 10);
		Vec3 from = client(mc -> mc.player.position());
		this.input.holdKey(o -> o.keySprint);
		this.input.holdKey(o -> o.keyUp);

		for (int i = 0; i < 30; i++) {
			shot(String.format(Locale.ROOT, "far-fly-%02d", i));
			rest(1.4);
		}

		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);
		say("flown %.0f blocks to the west", client(mc -> mc.player.position()).distanceTo(from));

		if (shaders()) {
			shot("shader-far-low");
			stand(x, Surfaces.PART_Y + 60, z);
			this.input.lookAt(90, 16);
			rest(3);
			shot("shader-far-90");
			shaders();
		}

		chunks(12);
	}

	// ---- electricity from nothing ----

	/** Hanging in the air: one who took off from the ground has landed again before being brought up. */
	private void hang(double x, double y, double z) {
		stand(x, y, z);
		fly();
		stand(x, y, z);
		double now = client(mc -> mc.player.getY());

		if (Math.abs(now - y) > 0.6) {
			say("meant to hang at %.1f, but is at %.1f", y, now);
		}
	}

	private double top(String name) {
		return host(s -> Volume.of(SimHost.active().protos().entities.stream().filter(p -> p.name().equals(name)).findFirst().orElseThrow()).top());
	}

	/** As a player lays a thing: looks where its middle shall be, turns it with R, looks once more, clicks. */
	private void lay(int bar, String name, int tx, int tz, int dir, double sx, double sz) {
		int[] size = size(name);
		double cx = tx + size[0] / 2.0;
		double cz = tz + size[1] / 2.0;
		slot(bar);
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(cx), this.y, z(cz)));
		int turns = 0;

		for (; turns < 4 && facing() != dir; turns++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		double[] at = place();
		int[] g = ghost();
		shot("power-" + name + "-before");
		say("%s in hand: after %d turns it faces %d and would stand round %s (meant: %.1f %.1f), %s", name, turns, facing(), at == null ? "nowhere" : String.format(Locale.ROOT, "%.1f %.1f", at[0], at[1]), cx, cz,
				g == null ? "no outline" : g[1] == 1 ? "free" : "NOT free");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("power-" + name + "-after");

		if (escape()) {
			say("%s: the click opened a menu", name);
		}

		say("%s %s", name, stands(tx, tz) ? "stands" : "does NOT stand");
	}

	private ChunkData.Entity thing(int tx, int tz) {
		return host(s -> SimHost.active().at(player(s).level(), new BlockPos((int) x(tx), this.y, (int) z(tz))));
	}

	private void points(String what, int tx, int tz, double sx, double sz) {
		slot(8);
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(tx + 0.5), this.y + 1.5, z(tz + 0.5)));
		shot("power-" + what);
		ChunkData.Entity e = thing(tx, tz);
		say("%s: status %s", what, e == null ? "not there" : "" + status(e));
	}

	/** A pump at the shore, a pipe, a boiler, a steam engine, a pole and something that needs electricity. All by hand but the pond. */
	private void power() {
		int bx = 40;
		int bz = 40;
		stand(x(bx + 2), this.y, z(bz + 3));
		command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:dirt", (int) x(bx - 6), this.y - 4, (int) z(bz - 9), (int) x(bx + 10), this.y - 1, (int) z(bz) - 1));
		command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:water", (int) x(bx - 5), this.y - 2, (int) z(bz - 8), (int) x(bx + 9), this.y - 1, (int) z(bz) - 1));
		this.context.waitTicks(10);
		command("clear @a");
		fetch("offshore pump", "offshore-pump", 0);
		fetch("pipe", "pipe", 1);
		fetch("boiler", "boiler", 2);
		fetch("steam engine", "steam-engine", 3);
		fetch("small electric pole", "small-electric-pole", 4);
		fetch("radar", "radar", 5);
		give(6, "coal", 20);

		// Inland first, as one tries it who does not know.
		slot(0);
		stand(x(bx + 5.5), this.y, z(bz + 6));
		look(new Vec3(x(bx + 5.5), this.y, z(bz + 4.5)));
		shot("power-pump-inland");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
		shot("power-pump-inland-clicked");
		say("a pump away from the water: %s", stands(bx + 5, bz + 4) ? "built" : "not built");
		escape();
		lay(0, "offshore-pump", bx, bz, 0, bx + 0.5, bz + 2.2);

		for (int i = 1; i < 10; i++) {
			put(1, bx, bz + i, -1);
		}

		shot("power-pipes");
		lay(2, "boiler", bx + 1, bz + 8, 0, bx + 2.5, bz + 11);
		lay(3, "steam-engine", bx + 1, bz + 3, 0, bx + 4.7, bz + 5.5);
		points("boiler-cold", bx + 2, bz + 8, bx + 2.5, bz + 12);
		points("engine-cold", bx + 2, bz + 5, bx + 6, bz + 5.5);
		lay(4, "small-electric-pole", bx + 4, bz + 8, -1, bx + 5.5, bz + 8.5);
		lay(5, "radar", bx + 5, bz + 9, -1, bx + 6.5, bz + 13);
		points("radar-dark", bx + 6, bz + 10, bx + 6.5, bz + 14);
		fill(bx + 2, bz + 9, 6, "boiler");
		ChunkData.Entity engine = thing(bx + 2, bz + 5);
		ChunkData.Entity boiler = thing(bx + 2, bz + 8);

		if (engine == null || boiler == null) {
			say("no boiler or no engine: broken off");
			return;
		}

		long from = System.nanoTime();

		while (status(engine) != Layout.STATUS_WORKING && System.nanoTime() - from < 40e9) {
			rest(0.5);
		}

		say("the engine %s %.0f s after the coal", status(engine) == Layout.STATUS_WORKING ? "runs" : "does NOT run", (System.nanoTime() - from) / 1e9);
		rest(4);

		for (String when : List.of("noon", "midnight")) {
			command("time set " + when);
			this.context.waitTicks(4);
			String p = when.equals("noon") ? "day-" : "night-";
			points(p + "engine", bx + 2, bz + 5, bx + 7, bz + 4);
			points(p + "boiler", bx + 2, bz + 8, bx + 3, bz + 13);
			points(p + "radar", bx + 6, bz + 10, bx + 6.5, bz + 14);

			for (int far : new int[] {8, 15, 22, 28, 35}) {
				hang(x(bx + 2.5 + far * 0.7), this.y + 3 + far * 0.4, z(bz + 7 + far * 0.7));
				look(new Vec3(x(bx + 2.5), this.y + 4, z(bz + 7)));
				rest(0.5);
				shot("power-" + p + "far-" + far * 2);
			}

			// Overhead: does it go up through what is above, and where does it come out?
			hang(x(bx + 2.5), this.y + 14, z(bz + 13));
			look(new Vec3(x(bx + 2.5), this.y + 3, z(bz + 7)));
			rest(0.5);
			shot("power-" + p + "above");

			// A roof a block above them, seen from over it and from under it.
			int roof = this.y + 1 + (int) Math.ceil(Math.max(top("boiler"), top("steam-engine")));
			String box = String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:", (int) x(bx - 2), roof, (int) z(bz), (int) x(bx + 7), roof, (int) z(bz + 12));
			command(box + "oak_planks");
			hang(x(bx + 2.5), roof + 5, z(bz + 15));
			look(new Vec3(x(bx + 2.5), roof + 1, z(bz + 7)));
			rest(4);
			shot("power-" + p + "over-the-roof");
			walk();
			stand(x(bx + 6), this.y, z(bz + 14));
			look(new Vec3(x(bx + 2.5), roof - 1, z(bz + 7)));
			rest(0.5);
			shot("power-" + p + "under-the-roof");
			command(box + "air");
		}

		command("time set noon");
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		answered("power in a fresh world");

		for (StatisticsScreen.Tab t : List.of(StatisticsScreen.Tab.POWER, StatisticsScreen.Tab.POLLUTION, StatisticsScreen.Tab.FLUIDS, StatisticsScreen.Tab.MACHINES, StatisticsScreen.Tab.IDLE)) {
			tab(t);
			button("1m");
			answered("power in a fresh world");
			this.input.setCursorPos(2, 2);
			this.context.waitTicks(2);
			shot("power-page-" + t.name().toLowerCase(Locale.ROOT));
			say("page %s: %s", t.name().toLowerCase(Locale.ROOT), lists());
		}

		tab(StatisticsScreen.Tab.ITEMS);
		escape();

		// The only thing that needs it is taken away: does the engine stop, and what it gives off?
		slot(8);
		stand(x(bx + 6.5), this.y, z(bz + 13));
		look(new Vec3(x(bx + 6.5), this.y + 1, z(bz + 11.5)));
		rest(0.5);
		shot("power-before-taking-the-radar");
		this.input.holdKey(o -> o.keyAttack);

		for (int i = 0; i < 100 && stands(bx + 6, bz + 10); i++) {
			this.context.waitTick();
		}

		this.input.releaseKey(o -> o.keyAttack);
		say("the radar is %s", stands(bx + 6, bz + 10) ? "still there" : "gone");
		stand(x(bx + 8), this.y, z(bz + 12));
		look(new Vec3(x(bx + 2.5), this.y + 4, z(bz + 7)));
		from = System.nanoTime();

		for (double at : new double[] {0, 1, 2, 4, 8, 20}) {
			while ((System.nanoTime() - from) / 1e9 < at) {
				this.context.waitTick();
			}

			shot("power-stopped-" + (int) at);
			say("%.0f s after that: engine status %d, boiler status %d", at, status(engine), status(boiler));
		}
	}

	// ---- the Alt view, and the first minutes on real land ----

	private void alt(String what) {
		this.input.pressKey(AltView.KEY);
		rest(0.8);
		say("Alt, %s: the marks are %s", what, this.<Boolean>client(mc -> AltView.on()) ? "on" : "off");
	}

	/** Ore as somebody finds it who has just begun: told of by the command, seen from afar, dug by hand, then by a drill into a furnace. */
	private void field() {
		shot("field-0-spawn");
		this.input.pressKey(AltView.KEY);
		rest(0.5);
		shot("field-0-alt-with-nothing-built");
		this.input.pressKey(AltView.KEY);
		command("gamerule send_command_feedback true");
		type("/throughput field");
		rest(4);
		shot("field-1-told");
		command("gamerule send_command_feedback false");
		double[] from = client(mc -> new double[] {mc.player.getX(), mc.player.getZ()});
		List<Sites.Field> all = host(s -> Sites.fields(s.overworld(), (int) from[0] - 700, (int) from[1] - 700, (int) from[0] + 700, (int) from[1] + 700));
		Sites.Field iron = all.stream().filter(f -> f.ore() == Land.Ore.IRON).min(Comparator.comparingDouble(f -> Math.hypot(f.x() - from[0], f.z() - from[1]))).orElse(null);
		say("fields within 700 blocks: %s", all.stream().map(f -> String.format(Locale.ROOT, "%s %.0f", f.ore(), Math.hypot(f.x() - from[0], f.z() - from[1]))).toList());

		if (iron == null) {
			say("no iron");
			return;
		}

		hang(iron.x() + 70, iron.y() + 35, iron.z() + 70);
		look(new Vec3(iron.x(), iron.y(), iron.z()));
		rest(2);
		shot("field-2-from-afar");
		hang(iron.x() + iron.reach() * 0.7 + 8, iron.y() + 1.2, iron.z() + iron.reach() * 0.7 + 8);
		walk();
		look(new Vec3(iron.x(), iron.y() + 1, iron.z()));
		rest(1);
		shot("field-3-beside");

		// By hand: nothing, wood, stone, iron.
		for (String tool : List.of("air", "iron_pickaxe")) {
			command("gamemode survival @a");
			command("clear @a");

			if (!tool.equals("air")) {
				command("give @a " + tool);
			}

			slot(0);
			stand(iron.x() - 1.5, iron.y() + 1, iron.z() + 0.5);
			look(new Vec3(iron.x() + 0.5, iron.y() + 1, iron.z() + 0.5));
			this.input.holdKey(o -> o.keyAttack);
			rest(4);
			shot("field-4-by-hand-" + tool);
			this.input.releaseKey(o -> o.keyAttack);
			this.context.waitTicks(10);
			say("4 s of digging with %s: in the bag %s", tool, client(mc -> IntStream.range(0, 36).mapToObj(i -> mc.player.getInventory().getItem(i)).filter(i -> !i.isEmpty()).map(i -> i.getCount() + " " + called(i)).toList()));
		}

		// A drill, a furnace before it, coal in both, as everybody begins.
		command("gamemode creative @a");
		command("clear @a");
		this.ox = Scale.tile(iron.x());
		this.oz = Scale.tile(iron.z());
		this.y = iron.y() + 1;
		fetch("burner mining drill", "burner-mining-drill", 0);
		fetch("stone furnace", "stone-furnace", 1);
		give(3, "coal", 10);
		give(4, "coal", 10);
		command("item replace entity @a hotbar.5 with minecraft:raw_iron 8");
		lay(0, "burner-mining-drill", 0, 0, 8, 1, -1.5);
		lay(1, "stone-furnace", 0, 2, -1, -1.5, 3);
		feed(0, 0, 3, "drill", 1, -1.5);
		feed(0, 2, 4, "furnace", -1.5, 3);
		rest(20);
		slot(8);
		stand(x(-2), this.y, z(4.5));
		look(new Vec3(x(1), this.y + 1.5, z(1.5)));
		shot("field-5-drill-and-furnace");
		ChunkData.Entity drill = thing(0, 0);
		say("after 20 s: the drill's status %s; plates in the furnace %d, ore in it %d", drill == null ? "not there" : "" + status(drill), inside(0, 2, "iron-plate"), inside(0, 2, "iron-ore"));
		alt("at the first drill");
		shot("field-6-alt");
		alt("again");

		// What one has dug with Minecraft's pickaxe: does the furnace take it?
		feed(0, 2, 5, "furnace-raw-iron", -1.5, 3);
		say("Minecraft's raw iron sent into the furnace: %s left in the bag", this.<Integer>client(mc -> mc.player.getInventory().getItem(5).getCount()));
	}

	/** A line built by hand, looked at with Alt: what a beginner has, near and far, and building while it is on. */
	private void altFresh() {
		building();
		int tx = 6;
		int tz = 30;
		check(scenery("assembling-machine-1", tx, tz + 6, 0), "an assembling machine");
		stand(x(tx + 4), this.y, z(tz + 5));
		look(new Vec3(x(tx + 4), this.y, z(tz + 0.5)));
		slot(8);
		shot("alt-0-off");
		alt("before a line");
		shot("alt-1-line");
		stand(x(tx + 1.5), this.y, z(tz + 2));
		look(new Vec3(x(tx + 1), this.y + 0.6, z(tz + 0.5)));
		shot("alt-2-arm-near");

		for (int far : new int[] {8, 16, 30}) {
			hang(x(tx + 4), this.y + 1 + far * 0.5, z(tz) + far);
			look(new Vec3(x(tx + 4), this.y + 1, z(tz)));
			rest(0.5);
			shot("alt-3-line-from-" + far);
		}

		walk();
		// An arm in hand, pointing at the machine and at the belt, with the marks on.
		slot(1);
		stand(x(tx + 1.5), this.y, z(tz + 11));
		look(new Vec3(x(tx + 1.5), this.y + 0.5, z(tz + 8.9)));
		rest(0.5);
		shot("alt-4-building-at-a-machine");
		this.input.pressKey(o -> o.keyUse);
		rest(1);
		shot("alt-5-built");
		escape();
		slot(2);
		stand(x(tx + 4), this.y, z(tz + 4));
		look(new Vec3(x(tx + 4), this.y, z(tz + 1.5)));
		rest(0.5);
		shot("alt-6-belt-in-hand");
		slot(8);
		look(new Vec3(x(tx + 0.5), this.y + 0.5, z(tz + 0.5)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);
		shot("alt-7-a-menu-open");
		boolean was = client(mc -> AltView.on());
		this.input.pressKey(AltView.KEY);
		this.context.waitTicks(4);
		say("Alt with a menu open: %s", this.<Boolean>client(mc -> AltView.on()) == was ? "changes nothing" : "switches it");
		escape();

		if (!client(mc -> AltView.on())) {
			alt("on again");
		}

		command("time set midnight");
		stand(x(tx + 4), this.y, z(tz + 5));
		look(new Vec3(x(tx + 4), this.y, z(tz + 0.5)));
		rest(1);
		shot("alt-8-night");
		command("time set noon");
		alt("off");
		shot("alt-9-off");
	}

	/** One of a kind near the base that has free ground before it, whatever it does. */
	private ChunkData.Entity any(String name, double[] at) {
		ChunkData.Entity e = one(name, true, at);
		return e == null ? one(name, false, at) : e;
	}

	/** The marks over the whole factory, from where one arrives, near each kind, from further and further off, from above. */
	private void altBig() {
		shot("altbig-0-off");
		this.input.pressKey(AltView.KEY);
		this.context.waitTicks(2);
		shot("altbig-0-on-at-once");
		rest(2);
		shot("altbig-0-on");

		for (String name : List.of("assembling-machine-3", "electric-furnace", "chemical-plant", "oil-refinery", "beacon", "steel-chest", "requester-chest", "buffer-chest", "storage-tank", "bulk-inserter", "turbo-splitter",
				"big-mining-drill", "lab", "train-stop", "laser-turret", "steam-turbine", "decider-combinator")) {
			double[] at = new double[2];
			ChunkData.Entity e = any(name, at);

			if (e == null) {
				say("no %s that stands free", name);
				continue;
			}

			before(e, name, at, "altbig-near-");

			if (name.equals("assembling-machine-3")) {
				for (int far : new int[] {12, 25, 45, 80, 130}) {
					from(e, name, far, 2 + far * 0.4, "altbig-from-" + far + "-");
				}

				before(e, name, at, "altbig-again-");
				this.input.pressKey(o -> o.keyUse);
				this.context.waitTicks(8);
				shot("altbig-menu");
				escape();
				window(3024, 1898, 5);
				this.context.waitTicks(10);
				shot("altbig-3024");
				from(e, name, 45, 20, "altbig-3024-from-45-");
				window(854, 480, 2);
				this.context.waitTicks(10);
				shot("altbig-854-from-45");
				window(1280, 720, 2);
			}
		}

		fly();
		stand(Scale.blocks(BASE_X), Surfaces.PART_Y + 30, Scale.blocks(BASE_Z));

		for (int pitch : new int[] {10, 40, 85}) {
			this.input.lookAt(90, pitch);
			rest(1.5);
			shot("altbig-above-" + pitch);
		}

		// The same without: how much is hidden.
		alt("off, above");
		this.input.lookAt(90, 40);
		rest(0.5);
		shot("altbig-above-40-off");
		alt("on, above");
		this.input.holdKey(o -> o.keySprint);
		this.input.holdKey(o -> o.keyUp);

		for (int i = 0; i < 8; i++) {
			shot("altbig-fly-" + i);
			rest(0.5);
		}

		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);
	}

	// ---- by day in the big factory ----

	private static boolean onlyRails(ChunkData.Entity e, Protos p) {
		return e == null || p.entity(e.proto()).name().contains("rail");
	}

	/** Walking at a standing train where nothing else is in the way. */
	private void trainFromTheSide() {
		SectionFrame frame = new SectionFrame();
		int tried = 0;

		for (ChunkData.Entity stop : named("train-stop", 50).stream().limit(80).toList()) {
			SimHost.active().setView(QA_VIEW, 0, stop.x() >> 13, stop.z() >> 13, 1, 0);
			this.context.waitTicks(3);
			SimHost.active().copySections(QA_VIEW, frame);

			for (SectionFrame.Section s : frame.sections) {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
					SectionFrame.Carriage c = s.carriage(i);

					if (c.speed() != 0 || c.height() != 0) {
						continue;
					}

					double bx = Scale.blocks(c.x() / 256.0);
					double bz = Scale.blocks(c.z() / 256.0);
					double a = c.orientation() / 65536.0 * Math.TAU;

					for (int side = -1; side <= 1; side += 2) {
						double dx = Math.cos(a) * side;
						double dz = Math.sin(a) * side;
						boolean clear = host(srv -> {
							for (double d = 0; d <= 8; d += 0.5) {
								for (double w = -1; w <= 1; w += 0.5) {
									BlockPos p = BlockPos.containing(bx + dx * d - dz * w, Surfaces.PART_Y, bz + dz * d + dx * w);

									if (!onlyRails(SimHost.active().at(player(srv).level(), p), SimHost.active().protos())) {
										return false;
									}
								}
							}

							return true;
						});

						if (!clear) {
							continue;
						}

						tried++;
						fly();
						stand(bx + dx * 7, Surfaces.PART_Y + 0.2, bz + dz * 7);
						walk();
						this.context.waitTicks(15);
						Vec3 from = client(mc -> mc.player.position());
						look(new Vec3(bx, from.y + 1.6, bz));
						shot("side-" + tried + "-before");
						this.input.holdKeyFor(o -> o.keyUp, 50);
						Vec3 to = client(mc -> mc.player.position());
						shot("side-" + tried + "-after");
						say("walking at a carriage from 7 blocks beside it: stopped after %.2f blocks, %.2f from its middle, %.2f above the ground", to.distanceTo(from), Math.hypot(to.x - bx, to.z - bz), to.y - Surfaces.PART_Y);
						this.input.pressKey(o -> o.keyTogglePerspective);
						this.context.waitTicks(3);
						shot("side-" + tried + "-outside");
						this.input.pressKey(o -> o.keyTogglePerspective);
						this.input.pressKey(o -> o.keyTogglePerspective);

						if (tried == 3) {
							fly();
							return;
						}

						break;
					}
				}
			}
		}

		say("%d trains stood free", tried);
		fly();
	}

	/** The pack that lies beside the game's folder, which is emptied before each run. */
	private boolean pack(boolean on) {
		Path from = Path.of("../../../run/shaderpacks");
		Path game = FabricLoader.getInstance().getGameDir();

		if (!Files.isDirectory(from) || !FabricLoader.getInstance().isModLoaded("iris")) {
			say("no shader pack to be had");
			return false;
		}

		try (Stream<Path> packs = Files.list(from)) {
			Path pack = packs.filter(Files::isDirectory).findFirst().orElseThrow();
			Path to = game.resolve("shaderpacks").resolve(pack.getFileName().toString());

			if (!Files.exists(to)) {
				try (Stream<Path> all = Files.walk(pack)) {
					for (Path p : all.toList()) {
						Path t = to.resolve(pack.relativize(p).toString());
						Files.createDirectories(Files.isDirectory(p) ? t : t.getParent());

						if (!Files.isDirectory(p)) {
							Files.copy(p, t);
						}
					}
				}
			}

			String name = pack.getFileName().toString();
			this.context.runOnClient(mc -> {
				try {
					Class<?> iris = Class.forName("net.irisshaders.iris.Iris");
					Object config = iris.getMethod("getIrisConfig").invoke(null);
					config.getClass().getMethod("setShaderPackName", String.class).invoke(config, name);
					config.getClass().getMethod("setShadersEnabled", boolean.class).invoke(config, on);
					config.getClass().getMethod("save").invoke(config);
					iris.getMethod("reload").invoke(null);
				} catch (ReflectiveOperationException e) {
					say("Iris: %s", e);
				}
			});
		} catch (IOException e) {
			say("the shader pack: %s", e);
			return false;
		}

		rest(8);
		return true;
	}

	/** What the last game showed at night only: machines, and the way from near to far. */
	private void day() {
		for (int i = 0; i < 150; i++) {
			long at = this.<Long>client(mc -> Math.floorMod(mc.level.getDefaultClockTime(), 24_000L));

			if (at > 300 && at < 11_000) {
				break;
			}

			rest(1);
		}

		sky("day");

		for (String name : WHICH.contains("far") ? List.<String>of() : List.of("steam-turbine", "oil-refinery", "chemical-plant", "electric-furnace", "big-mining-drill", "heat-exchanger")) {
			double[] at = new double[2];
			ChunkData.Entity e = one(name, true, at);

			if (e == null) {
				say("no %s that works and stands free", name);
				continue;
			}

			before(e, name, at, "day-near-");
			from(e, name, 30, 14, "day-30-");
			from(e, name, 50, 20, "day-50-");
			from(e, name, 80, 28, "day-80-");
		}

		double x = Scale.blocks(BASE_X);
		double z = Scale.blocks(BASE_Z);

		for (int chunks : new int[] {8, 12}) {
			render(chunks);
			stand(x, Surfaces.PART_Y + 40, z);
			rest(8);

			for (int yaw = 0; yaw < 360; yaw += 90) {
				this.input.lookAt(yaw, 14);
				rest(1);
				shot("day-far-" + chunks + "-" + yaw);
			}
		}

		// More chunks asked for than are there: how long is there nothing between near and far?
		chunks(24);
		long from = System.nanoTime();

		for (int at : new int[] {0, 2, 5, 10, 20}) {
			while ((System.nanoTime() - from) / 1e9 < at) {
				this.context.waitTick();
			}

			shot("day-more-" + at);
		}

		render(12);
		stand(x, Surfaces.PART_Y + 7, z);
		rest(10);
		this.input.lookAt(90, 4);
		this.input.holdKey(o -> o.keySprint);
		this.input.holdKey(o -> o.keyUp);

		for (int i = 0; i < 24; i++) {
			shot(String.format(Locale.ROOT, "day-low-%02d", i));
			rest(0.8);
		}

		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);

		if (!pack(true)) {
			return;
		}

		stand(x, Surfaces.PART_Y + 40, z);
		rest(5);

		for (int yaw = 0; yaw < 360; yaw += 90) {
			this.input.lookAt(yaw, 14);
			rest(1);
			shot("pack-far-" + yaw);
		}

		for (String name : List.of("steam-turbine", "oil-refinery")) {
			double[] at = new double[2];
			ChunkData.Entity e = one(name, true, at);

			if (e != null) {
				before(e, name, at, "pack-near-");
				from(e, name, 30, 14, "pack-30-");
			}
		}

		pack(false);
	}

	// ---- a fresh world ----

	private void give(int slot, String item, int count) {
		command("item replace entity @a hotbar." + slot + " with throughput:item[throughput:sim_item=\"" + item + "\"] " + count);
	}

	/** Six ores in a furnace: does it smoke while it works, what does a roof do, when does it stop, and do the figures agree? */
	private void fresh() {
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		answered("in a fresh world");
		shot("fresh-01-items");
		say("in a fresh world: %s", lists());

		for (StatisticsScreen.Tab t : List.of(StatisticsScreen.Tab.POWER, StatisticsScreen.Tab.IDLE, StatisticsScreen.Tab.SCIENCE)) {
			tab(t);
			shot("fresh-02-" + t.name().toLowerCase(Locale.ROOT));
		}

		tab(StatisticsScreen.Tab.ITEMS);
		escape();
		int tx = 20;
		int tz = 30;

		for (boolean night : new boolean[] {false, true}) {
			command("time set " + (night ? "midnight" : "noon"));
			command("clear @a");
			command("fill " + ((int) x(tx) - 3) + " " + (this.y + 6) + " " + ((int) z(tz) - 3) + " " + ((int) x(tx) + 7) + " " + (this.y + 6) + " " + ((int) z(tz) + 7) + " minecraft:air");
			give(3, "coal", 5);
			give(4, "iron-ore", 6);

			stand(x(tx + 1), this.y, z(tz + 5));

			if (!night) {
				check(scenery("stone-furnace", tx, tz, 0), "a furnace");
			}

			ChunkData.Entity e = host(s -> SimHost.active().at(player(s).level(), new BlockPos((int) x(tx) + 1, this.y, (int) z(tz) + 1)));

			if (e == null) {
				say("the furnace is not there");
				return;
			}

			if (!night) {
				fill(tx, tz + 1, 3, "coal");
			}

			fill(tx, tz + 1, 4, "ore");
			String when = night ? "night-" : "day-";
			stand(x(tx + 1), this.y, z(tz + 6));
			look(new Vec3(x(tx + 1), this.y + 4.5, z(tz + 1)));
			rest(3);
			shot("furnace-" + when + "works");
			say("the furnace %s: status %d, %d ore and %d plates in it", when, status(e), inside(tx, tz, "iron-ore"), inside(tx, tz, "iron-plate"));

			// A roof a block and a bit above it, seen from below and from above.
			command("fill " + ((int) x(tx) - 3) + " " + (this.y + 6) + " " + ((int) z(tz) - 3) + " " + ((int) x(tx) + 7) + " " + (this.y + 6) + " " + ((int) z(tz) + 7) + " minecraft:oak_planks");
			rest(2);
			shot("furnace-" + when + "roof-below");
			fly();
			stand(x(tx + 1), this.y + 9, z(tz + 6));
			look(new Vec3(x(tx + 1), this.y + 7.5, z(tz + 1)));
			rest(1);
			shot("furnace-" + when + "roof-above");
			command("fill " + ((int) x(tx) - 3) + " " + (this.y + 6) + " " + ((int) z(tz) - 3) + " " + ((int) x(tx) + 7) + " " + (this.y + 6) + " " + ((int) z(tz) + 7) + " minecraft:air");
			walk();
			stand(x(tx + 1), this.y, z(tz + 6));
			look(new Vec3(x(tx + 1), this.y + 4.5, z(tz + 1)));

			for (int i = 0; i < 60 && status(e) == Layout.STATUS_WORKING; i++) {
				rest(0.5);
			}

			long from = System.nanoTime();

			for (double at : new double[] {0, 1, 2, 4, 6}) {
				while ((System.nanoTime() - from) / 1e9 < at) {
					this.context.waitTick();
				}

				shot("furnace-" + when + "stopped-" + (int) at);
			}

			say("the furnace has stopped: status %d, %d ore and %d plates in it", status(e), inside(tx, tz, "iron-ore"), inside(tx, tz, "iron-plate"));
		}

		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitTicks(3);
		answered("after 12 plates");
		shot("fresh-03-after-twelve-plates");
		say("after 12 plates: %s", lists());
		button("All");
		answered("after 12 plates, all");
		shot("fresh-04-after-twelve-plates-all");
		tab(StatisticsScreen.Tab.IDLE);
		shot("fresh-05-idle");
		escape();
		command("time set noon");
	}

	/** Opens the factory as one does, plays, leaves, and comes back. */
	private void evening(String factory) {
		TestWorldSave save;
		int[] line;
		Vec3 left;
		int iron;

		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
			s.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			s.setAllowCommands(true);
		}).create()) {
			this.game = g;
			save = g.getWorldSave();
			this.context.waitTicks(20);
			long from = System.nanoTime();
			type("/throughput open " + factory);
			this.context.waitFor(mc -> SimHost.active() != null, 2400);
			say("the factory is open after %.1f s", (System.nanoTime() - from) / 1e9);
			from = System.nanoTime();
			type("/throughput goto nauvis");
			this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 400);
			say("and one is there after %.1f s more", (System.nanoTime() - from) / 1e9);
			shot("evening-arrived-0");
			rest(1);
			shot("evening-arrived-1");
			rest(3);
			shot("evening-arrived-4");
			rest(6);
			shot("evening-arrived-10");
			command("gamerule send_command_feedback false");
			play("statistics", this::statistics);
			play("smoke", this::smoke);
			play("distance", this::distance);
			play("walk", this::walkBelts);
			play("ten", this::tenMachines);
			play("line", this::lineInTheFactory);
			play("trainbyfoot", this::trainByFoot);
			play("built", this::built);
			play("altbig", this::altBig);
			play("side", this::trainFromTheSide);
			play("day", this::day);
			line = new int[] {this.ox + 13, this.oz + 30};
			iron = SimHost.active() == null || this.y != Surfaces.PART_Y ? -1 : inside(13, 30, "iron-plate");
			left = client(mc -> mc.player.position());
			shot("evening-before-leaving");
			from = System.nanoTime();
		}

		long gone = System.nanoTime();

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && mc.player != null, 2400);
			boolean there;

			try {
				this.context.waitFor(mc -> ThroughputClient.sim() != null, 1200);
				there = true;
			} catch (AssertionError e) {
				there = false;
			}

			say("back in the world %.1f s after leaving it; the factory is %s; one stands %.2f blocks from where one left", (System.nanoTime() - gone) / 1e9, there ? "there" : "NOT there",
					client(mc -> mc.player.position()).distanceTo(left));
			shot("evening-back-0");
			rest(5);
			shot("evening-back-5");
			say("the last chest of the line at %d %d held %d iron plates, and now holds %d", line[0], line[1], iron, there && iron >= 0 ? inside(13, 30, "iron-plate") : -1);
		}
	}

	/** A long line typed while all of it runs: every letter must arrive, and the player must not move. */
	private void chat() {
		fly();
		stand(Scale.blocks(BASE_X), Surfaces.PART_Y + 12, Scale.blocks(BASE_Z));
		fly();
		look(new Vec3(Scale.blocks(BASE_X - 20), Surfaces.PART_Y, Scale.blocks(BASE_Z - 20)));
		this.context.waitTicks(20);
		Vec3 before = client(mc -> mc.player.position());
		String line = "words with e and r and wasd in them, typed while the factory runs: 1234567890 /throughput";
		this.input.pressKey(o -> o.keyChat);
		this.context.waitForScreen(ChatScreen.class);

		for (int i = 0; i < line.length(); i++) {
			char c = line.charAt(i);
			this.input.typeChar(c);

			// A real keyboard sends the key as well as the letter; these are walking, turning, dropping and the inventory.
			if ("wasderq".indexOf(c) >= 0) {
				this.input.pressKey(o -> switch (c) {
					case 'w' -> o.keyUp;
					case 'a' -> o.keyLeft;
					case 's' -> o.keyDown;
					case 'd' -> o.keyRight;
					case 'e' -> o.keyInventory;
					case 'q' -> o.keyDrop;
					default -> Interaction.ROTATE;
				});
			}

			if (i % 3 == 0) {
				this.context.waitTick();
			}
		}

		String typed = client(mc -> mc.gui.screen() == null ? "the chat is closed" : "the chat is open");

		shot("chat-open");
		this.input.pressKey(InputConstants.KEY_RETURN);
		this.context.waitTicks(10);
		shot("chat-sent");
		Vec3 after = client(mc -> mc.player.position());
		say("typing in the chat, keys and letters: %s at the end, moved %.3f sideways and %.3f up or down", typed, Math.hypot(after.x - before.x, after.z - before.z), after.y - before.y);
	}

	// ---- the first evening in the flat land ----

	/** What the game has told the player, newest last. */
	private final List<String> heard = new CopyOnWriteArrayList<>();
	private long begun;

	private void heardSo(String when) {
		say("told %s: %s", when, this.heard);
		this.heard.clear();
	}

	private static double[] widget(List<? extends GuiEventListener> all, String words) {
		for (GuiEventListener c : all) {
			if (c instanceof AbstractWidget w && w.isActive() && w.getMessage().getString().equals(words)) {
				return new double[] {w.getX() + w.getWidth() / 2.0, w.getY() + w.getHeight() / 2.0};
			}

			double[] in = c instanceof ContainerEventHandler h ? widget(h.children(), words) : null;

			if (in != null) {
				return in;
			}
		}

		return null;
	}

	private void point(double[] at) {
		double scale = client(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(3);
	}

	/** A click of the mouse on what is called so, whatever the screen is. */
	private boolean press(String words) {
		double[] at = client(mc -> mc.gui.screen() == null ? null : widget(mc.gui.screen().children(), words));

		if (at == null) {
			say("there is no button \"%s\" in %s", words, told());
			return false;
		}

		point(at);
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(3);
		return true;
	}

	/** From the list of worlds into the flat land, by the buttons, and there the first evening with what one has on one. */
	private void flat(String factory) {
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.heard.add((overlay ? "(above the bar) " : "") + text.getString()));

		// The guide says to copy a save first, and then the machines are known on this computer. This stands for it.
		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
			s.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			s.setAllowCommands(true);
		}).create()) {
			this.game = g;
			this.context.waitTicks(20);
			type("/throughput start " + factory);
			this.context.waitFor(mc -> SimHost.active() != null, 2400);
			rest(5);
		}

		this.heard.clear();
		this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
		this.context.waitTicks(20);
		shot("flat-01-worlds");
		press("Create New World");
		this.context.waitForScreen(KindScreen.class);
		this.context.waitTicks(5);
		shot("flat-02-kinds");
		press("Factorio flat");
		this.context.waitTicks(5);

		if (client(mc -> mc.gui.screen() instanceof RulesScreen)) {
			say("it asks for the machines although a factory was begun on this computer");
			shot("flat-03-rules");
			press("Go on without machines");
		}

		this.context.waitForScreen(CreateWorldScreen.class);
		this.context.waitTicks(3);
		shot("flat-03-create");
		press("World");
		shot("flat-04-create-world");
		press("Game");
		this.context.runOnClient(mc -> ((CreateWorldScreen) mc.gui.screen()).getUiState().setSeed("4711"));
		long from = System.nanoTime();
		press("Create New World");
		this.context.waitFor(mc -> mc.level != null && mc.player != null && mc.gui.screen() == null, 2400);
		say("one is in the flat land %.1f s after the click", (System.nanoTime() - from) / 1e9);
		MinecraftServer server = client(mc -> mc.getSingleplayerServer());
		Path folder = server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize();
		this.begun = System.nanoTime();

		try (TestSingleplayerContext g = new TestSingleplayerContextImpl(this.context, new TestWorldSaveImpl(this.context, folder), server)) {
			this.game = g;

			for (Runnable part : WHICH.contains("steam") ? List.<Runnable>of(this::firstOre, this::whileItSmelts, this::steam) : List.<Runnable>of(this::arrives, this::search, this::bar, this::firstOre, this::whileItSmelts, this::firstCrafts)) {
				try {
					part.run();
				} catch (AssertionError | RuntimeException e) {
					say("BROKE OFF a part of the flat land: %s", e);
					Throughput.LOG.error("flat", e);
					shot("flat-broke-off-" + (System.nanoTime() - this.begun) / 1_000_000_000);
				}

				letGo();
			}

			say("PLAYED flat in %.0f s", (System.nanoTime() - this.begun) / 1e9);
		}
	}

	private void state(String when) {
		say("%s, %.0f s after the beginning: %s", when, (System.nanoTime() - this.begun) / 1e9, this.<String>client(mc -> {
			Map<String, Integer> all = new LinkedHashMap<>();

			for (int i = 0; i < 36; i++) {
				ItemStack s = mc.player.getInventory().getItem(i);

				if (!s.isEmpty()) {
					all.merge(called(s), s.getCount(), Integer::sum);
				}
			}

			return String.format(Locale.ROOT, "at %.0f %.0f %.0f, health %.0f, food %d, clock %d, bag %s", mc.player.getX(), mc.player.getY(), mc.player.getZ(), mc.player.getHealth(),
					mc.player.getFoodData().getFoodLevel(), Math.floorMod(mc.level.getDefaultClockTime(), 24_000L), all);
		}));
	}

	private int has(String item) {
		return client(mc -> IntStream.range(0, 36).mapToObj(mc.player.getInventory()::getItem).filter(s -> called(s).equals(item)).mapToInt(ItemStack::getCount).sum());
	}

	/** The place of something in the bag, or -1. */
	private int where(String item) {
		return client(mc -> IntStream.range(0, 36).filter(i -> called(mc.player.getInventory().getItem(i)).equals(item)).findFirst().orElse(-1));
	}

	/** Takes something in hand that is in the bar, or is brought there by E and a number. */
	private boolean takes(String item) {
		int at = where(item);

		if (at < 0) {
			say("there is no %s in the bag", item);
			return false;
		}

		if (at > 8) {
			this.input.pressKey(o -> o.keyInventory);
			this.context.waitTicks(4);
			double[] c = client(mc -> {
				if (!(mc.gui.screen() instanceof InventoryScreen s)) {
					return null;
				}

				Slot slot = s.getMenu().slots.stream().filter(o -> called(o.getItem()).equals(item)).findFirst().orElse(null);
				return slot == null ? null : new double[] {(s.width - 176) / 2 + slot.x + 8, (s.height - 166) / 2 + slot.y + 8};
			});

			if (c != null) {
				point(c);
				this.input.pressKey(InputConstants.KEY_1 + 7);
				this.context.waitTicks(3);
			}

			escape();
			at = where(item);
		}

		if (at > 8) {
			say("%s did not come into the bar", item);
			return false;
		}

		slot(at);
		return true;
	}

	private void arrives() {
		own();
		shot("flat-05-there-0");
		rest(3);
		shot("flat-05-there-3");
		rest(5);
		heardSo("on arriving");
		state("arrived");

		for (int yaw = 0; yaw < 360; yaw += 90) {
			this.input.lookAt(yaw, 6);
			this.context.waitTicks(5);
			shot("flat-06-round-" + yaw);
		}

		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(6);
		shot("flat-07-bag");
		escape();
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitTicks(20);
		shot("flat-08-hands");

		for (String name : List.of("Iron gear wheel", "Transport belt", "Burner mining drill", "Iron chest", "Pipe")) {
			double[] at = client(mc -> mc.gui.screen() instanceof HandScreen h ? h.buttonCentre(name) : null);

			if (at == null) {
				say("by hand: no %s", name);
				continue;
			}

			point(at);
			shot("flat-09-hands-" + name.toLowerCase(Locale.ROOT).replace(' ', '-'));
		}

		escape();
		type("/throughput field");
		rest(4);
		shot("flat-10-field");
		heardSo("by /throughput field");
	}

	/** Where the patch nearest to the player is, in tiles. */
	private int[] patch(Land.Ore ore) {
		CompletableFuture<Optional<Sites.Site>> asked = host(s -> Sites.nearest(s.overworld(), player(s).blockPosition(), ore));

		for (int i = 0; i < 600 && !asked.isDone(); i++) {
			this.context.waitTick();
		}

		return asked.getNow(Optional.empty()).map(s -> new int[] {s.x(), s.z()}).orElse(null);
	}

	/** Runs somewhere as one does, W held, a jump where it does not go on. Returns how far it still is. */
	private double runTo(String name, double bx, double bz, double near, int seconds) {
		long from = System.nanoTime();
		Vec3 start = client(mc -> mc.player.position());
		Vec3 last = start;
		int stuck = 0;
		int round = 0;
		double left = Math.hypot(bx - start.x, bz - start.z);
		double aside = 0;
		this.input.holdKey(o -> o.keyUp);
		this.input.holdKey(o -> o.keySprint);

		for (int i = 0; i < seconds * 4 && left > near; i++) {
			this.input.lookAt((float) (Math.toDegrees(Math.atan2(last.x - bx, bz - last.z)) + (round > 0 ? aside : 0)), 14);
			this.context.waitTicks(5);
			Vec3 now = client(mc -> mc.player.position());
			round--;

			if (now.distanceTo(last) < 0.35) {
				stuck++;
				aside = stuck % 2 == 0 ? 70 : -70;
				round = 5;
				this.input.holdKeyFor(o -> o.keyJump, 4);

				if (stuck <= 3) {
					shot("flat-run-" + name + "-stuck-" + stuck);
				}
			}

			if (i % 20 == 10 && i < 200) {
				shot("flat-run-" + name + "-" + i / 4);
			}

			last = now;
			left = Math.hypot(bx - now.x, bz - now.z);
		}

		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);
		say("ran to %s: %.0f blocks in %.0f s, held up %d times, %.0f blocks left", name, Math.hypot(bx - start.x, bz - start.z), (System.nanoTime() - from) / 1e9, stuck, left);
		return left;
	}

	/** The corner of the part of a field, so many tiles wide and two deep, with the most ore in it and nothing standing on or south of it. */
	private int[] rich(int[] patch, int wide) {
		return host(s -> {
			Map<Long, Integer> ore = new HashMap<>();
			Set<Long> full = new HashSet<>();

			for (int cz = (patch[1] >> 5) - 1; cz <= (patch[1] >> 5) + 1; cz++) {
				for (int cx = (patch[0] >> 5) - 1; cx <= (patch[0] >> 5) + 1; cx++) {
					ChunkData c = SimHost.active().read(0, cx, cz).data();

					for (ChunkData.Ore o : c.ore) {
						ore.put(BlockPos.asLong((cx << 5) + (o.tile() & 31), 0, (cz << 5) + (o.tile() >> 5)), o.amount());
					}

					for (ChunkData.Entity e : c.entities) {
						for (int i = -2; i <= 2; i++) {
							for (int j = -2; j <= 2; j++) {
								full.add(BlockPos.asLong((e.x() >> 8) + i, 0, (e.z() >> 8) + j));
							}
						}
					}
				}
			}

			long most = -1;
			int[] best = null;

			for (int z = patch[1] - 24; z <= patch[1] + 24; z++) {
				for (int x = patch[0] - 24; x <= patch[0] + 24; x++) {
					long sum = 0;

					for (int i = 0; i < wide; i++) {
						for (int j = -1; j < 6; j++) {
							if (full.contains(BlockPos.asLong(x + i, 0, z + j))) {
								sum = Long.MIN_VALUE / 2;
							} else if (j == 0 || j == 1) {
								sum += Math.min(1, ore.getOrDefault(BlockPos.asLong(x + i, 0, z + j), 0)) * 1000L + ore.getOrDefault(BlockPos.asLong(x + i, 0, z + j), 0) / 100;
							}
						}
					}

					if (sum > most) {
						most = sum;
						best = new int[] {x, z, (int) (sum / 1000)};
					}
				}
			}

			return best;
		});
	}

	/** Holds the left button on something until there are so many more in the bag, and says how long each took. */
	private boolean digs(String what, String item, Vec3 at, int count, int seconds) {
		look(at);
		int before = has(item);
		int last = before;
		long from = System.nanoTime();
		StringBuilder times = new StringBuilder();
		this.input.holdKey(o -> o.keyAttack);

		while (last < before + count && (System.nanoTime() - from) / 1e9 < seconds) {
			this.context.waitTick();
			int now = has(item);

			if (now != last) {
				times.append(String.format(Locale.ROOT, " %d at %.1f s", now - before, (System.nanoTime() - from) / 1e9));
				last = now;
			}

			if (times.length() == 0 && (System.nanoTime() - from) / 1e9 > 0.4 && (System.nanoTime() - from) / 1e9 < 0.46) {
				shot("flat-dig-" + what);
			}
		}

		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(3);
		shot("flat-dug-" + what);
		say("dug %s by hand:%s, %d %s in %.1f s", what, times, last - before, item, (System.nanoTime() - from) / 1e9);
		return last > before;
	}

	/** In hand, pointed at the ground where its middle belongs, a look at the shape, the right button. */
	private boolean builds(String item, int tx, int tz, double mx, double mz, double sx, double sz, int dir) {
		if (!takes(item)) {
			return false;
		}

		int before = has(item);
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(mx), this.y, z(mz)));
		int[] g = ghost();
		int turns = 0;

		while (g != null && dir >= 0 && facing() != dir && turns < 4) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
			turns++;
		}

		shot("flat-ghost-" + item + "-" + tx + "-" + tz);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
		boolean opened = escape();
		boolean there = stands(tx, tz);
		say("built %s at %d %d: %s%s, R %d times, shape %s, faces %d, %d of them gone from the bag", item, tx, tz, there ? "yes" : "NO", opened ? " (a menu opened instead)" : "", turns,
				g == null ? "none" : g[0] + (g[1] == 1 ? " clear" : " not clear"), standing(tx, tz), before - has(item));
		return there;
	}

	/** Opens what one stands before, with whatever is in hand. */
	private boolean opens(int tx, int tz, double sx, double sz) {
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(tx + 1), this.y + 0.6, z(tz + 1)));
		this.input.pressKey(o -> o.keyUse);

		for (int i = 0; i < 40 && !client(mc -> mc.gui.screen() instanceof SimScreen); i++) {
			this.context.waitTick();
		}

		this.context.waitTicks(4);
		boolean open = client(mc -> mc.gui.screen() instanceof SimScreen);

		if (!open) {
			say("nothing opened at %d %d: %s", tx, tz, told());
			shot("flat-not-open-" + tx + "-" + tz);
		}

		return open;
	}

	private double[] mine(String item) {
		return client(mc -> {
			SimScreen s = (SimScreen) mc.gui.screen();

			for (int i = 0; i < 36; i++) {
				if (called(s.getMenu().slots.get(i).getItem()).equals(item)) {
					return s.playerSlotCentre(i);
				}
			}

			return null;
		});
	}

	/** Picks up the stack, leaves so many in the slot one by one, and puts the rest back: as with any chest of Minecraft's. */
	private void portion(String item, int role, int count) {
		double[] from = mine(item);
		double[] to = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, 0));

		if (from == null || to == null) {
			say("no %s to give, or no place for it: %s, %s", item, from == null ? "none in the bag" : "in the bag", to == null ? "no slot" : "a slot");
			return;
		}

		int before = has(item);
		point(from);
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(3);
		point(to);

		for (int i = 0; i < count; i++) {
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);
			this.context.waitTicks(2);
		}

		point(from);
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(4);
		say("put %d %s in one by one: %d are gone from the bag", count, item, before - has(item));
	}

	/** Three drills on iron, each with a furnace at its mouth, and coal for all of them. */
	/**
	 * Ore is to be found by looking and on the map, says the owner. So: what does one see from where one arrives, and what after running
	 * so long each way? Nothing here knows where ore lies; where it really is goes into the log only to be held against the pictures.
	 */
	private void search() {
		double[] home = client(mc -> new double[] {mc.player.getX(), mc.player.getY(), mc.player.getZ()});

		for (Land.Ore ore : Land.Ore.values()) {
			int[] at = patch(ore);
			say("search, not known to the player: %s %s", ore, at == null ? "nowhere near" : String.format(Locale.ROOT, "%.0f blocks off, %+.0f east, %+.0f south",
					Math.hypot(Scale.blocks(at[0]) - home[0], Scale.blocks(at[1]) - home[2]), Scale.blocks(at[0]) - home[0], Scale.blocks(at[1]) - home[2]));
		}

		slot(8);
		// Until the lines in the chat have gone, which know more than one is to know here.
		rest(11);
		shot("search-0-start");

		for (int yaw = 0; yaw < 360; yaw += 90) {
			command(String.format(Locale.ROOT, "teleport @a %.1f %.1f %.1f", home[0], home[1], home[2]));
			this.context.waitTicks(20);
			this.input.lookAt(yaw, 8);
			this.context.waitTicks(4);
			long from = System.nanoTime();
			this.input.holdKey(o -> o.keyUp);
			this.input.holdKey(o -> o.keySprint);

			for (int i = 1; i <= 10; i++) {
				this.context.waitTicks(50);
				double[] now = client(mc -> new double[] {mc.player.getX(), mc.player.getZ()});
				say("search, yaw %d: after %.1f s %+.0f east, %+.0f south", yaw, (System.nanoTime() - from) / 1e9, now[0] - home[0], now[1] - home[2]);
				shot(String.format(Locale.ROOT, "search-%d-%02d", yaw, i));
			}

			this.input.releaseKey(o -> o.keySprint);
			letGo();
		}

		command(String.format(Locale.ROOT, "teleport @a %.1f %.1f %.1f", home[0], home[1], home[2]));
		this.context.waitTicks(20);
	}

	private void firstOre() {
		int[] iron = patch(Land.Ore.IRON);
		check(iron != null, "there is no iron");

		if (runTo("iron", Scale.blocks(iron[0]), Scale.blocks(iron[1]), 14, 75) > 40) {
			say("too far to run to in the time there is; put there");
			command(String.format(Locale.ROOT, "teleport @a %.1f %d %.1f", Scale.blocks(iron[0]), Surfaces.PART_Y, Scale.blocks(iron[1])));
			this.context.waitTicks(40);
		}

		shot("flat-11-iron");
		state("at the iron");
		int[] at = rich(iron, 8);
		check(at != null, "no place for three drills on the iron");
		this.ox = at[0];
		this.oz = at[1];
		this.y = Surfaces.PART_Y;
		say("%d of 16 tiles have iron under them", at[2]);
		stand(x(4), this.y, z(-1.5));
		digs("iron", "iron-ore", new Vec3(x(4.5), this.y - 0.1, z(0.5)), 5, 40);

		for (int i = 0; i < 3; i++) {
			int tx = i * 3;
			builds("burner-mining-drill", tx, 0, tx + 1, 1, tx + 1, -1.6, 8);
			builds("stone-furnace", tx, 2, tx + 1, 3, tx + 1, 5.6, -1);
		}

		fly(false);
		stand(x(4), this.y, z(9));
		look(new Vec3(x(4), this.y + 1, z(2)));
		shot("flat-12-three-pairs");
		state("three pairs stand");

		for (int i = 0; i < 3; i++) {
			int tx = i * 3;

			takes("coal");

			if (opens(tx, 0, tx + 1, -1.6)) {
				shot("flat-13-drill-" + i);

				if (i == 0) {
					// As one tries it first: the stack, with Shift.
					int before = has("coal");
					double[] from = mine("coal");

					if (from != null) {
						point(from);
						shiftClick();
						say("Shift and a click on %d coal: %d go into the drill", before, before - has("coal"));
						shot("flat-13-drill-shift");
						double[] fuel = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_FUEL, 0));

						if (before - has("coal") > 10 && fuel != null) {
							// Too many for one: all but a few come back.
							point(fuel);
							this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
							this.context.waitTicks(4);

							for (int k = 0; k < 6; k++) {
								this.input.pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);
								this.context.waitTicks(2);
							}

							point(from);
							this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
							this.context.waitTicks(4);
							say("taken back but for a few: %d coal in the bag", has("coal"));
						}
					}
				} else {
					portion("coal", Layout.ROLE_FUEL, 6);
				}

				escape();
			}

			if (opens(tx, 2, tx + 1, 5.6)) {
				shot("flat-14-furnace-" + i);
				portion("coal", Layout.ROLE_FUEL, 4);
				escape();
			}
		}

		watchesTheBar("survival", 3, 0, new int[][] {{3, 2}});
		stand(x(4), this.y, z(9));
		look(new Vec3(x(4), this.y + 1, z(2)));
		rest(2);
		shot("flat-15-three-pairs-run");
		state("three pairs have coal");
		heardSo("while the first drills were set up");
	}

	private void fly(boolean on) {
		flying(on);
	}

	/** What a player does while the first plates come: a tree, a rock, copper, pick block, a row of belts, taking something up again. */
	private void whileItSmelts() {
		int[] iron = {this.ox, this.oz};

		for (String kind : List.of("tree", "rock")) {
			int[] e = host(s -> {
				SimHost h = SimHost.active();
				ChunkData.Entity best = null;
				double least = Double.MAX_VALUE;

				for (int cz = (iron[1] >> 5) - 4; cz <= (iron[1] >> 5) + 4; cz++) {
					for (int cx = (iron[0] >> 5) - 4; cx <= (iron[0] >> 5) + 4; cx++) {
						for (ChunkData.Entity o : h.read(0, cx, cz).data().entities) {
							double far = Math.hypot(o.x() / 256.0 - iron[0], o.z() / 256.0 - iron[1]);

							if (far < least && h.protos().entity(o.proto()).name().contains(kind)) {
								least = far;
								best = o;
							}
						}
					}
				}

				return best == null ? null : new int[] {best.id(), best.x(), best.z(), (int) least};
			});

			if (e == null) {
				say("no %s within 130 tiles of the iron", kind);
				continue;
			}

			double bx = Scale.blocks(e[1] / 256.0);
			double bz = Scale.blocks(e[2] / 256.0);
			stand(bx + 3.2, Surfaces.PART_Y, bz);
			String item = kind.equals("tree") ? "wood" : "stone";
			int before = has(item);
			look(new Vec3(bx, Surfaces.PART_Y + 0.8, bz));
			shot("flat-20-" + kind);
			long from = System.nanoTime();
			this.input.holdKey(o -> o.keyAttack);
			boolean gone = false;

			while (!gone && (System.nanoTime() - from) / 1e9 < 20) {
				this.context.waitTick();
				gone = host(s -> SimHost.active().entity(e[0]) == null);
			}

			this.input.releaseKey(o -> o.keyAttack);
			this.context.waitTicks(6);
			say("a %s %d tiles from the iron: %s after %.1f s, %d more %s in the bag", kind, e[3], gone ? "gone" : "STILL THERE", (System.nanoTime() - from) / 1e9, has(item) - before, item);
			shot("flat-21-" + kind + "-gone");
			state("after the " + kind);
		}

		heardSo("at the tree and the rock");
		command(String.format(Locale.ROOT, "teleport @a %.1f %d %.1f", Scale.blocks(iron[0]), Surfaces.PART_Y, Scale.blocks(iron[1] + 9)));
		int[] copper = patch(Land.Ore.COPPER);

		if (copper != null) {
			double far = Math.hypot(copper[0] - iron[0], copper[1] - iron[1]);
			say("the copper is %.0f tiles from the iron", far);
			command(String.format(Locale.ROOT, "teleport @a %.1f %d %.1f", Scale.blocks(copper[0]), Surfaces.PART_Y, Scale.blocks(copper[1])));
			this.context.waitTicks(60);
			int[] at = rich(copper, 2);
			check(at != null, "no place for a drill on the copper");
			this.ox = at[0];
			this.oz = at[1];
			builds("burner-mining-drill", 0, 0, 1, 1, 1, -1.6, 8);
			builds("stone-furnace", 0, 2, 1, 3, 1, 5.6, -1);

			if (opens(0, 0, 1, -1.6)) {
				portion("coal", Layout.ROLE_FUEL, 6);
				escape();
			}

			if (opens(0, 2, 1, 5.6)) {
				portion("coal", Layout.ROLE_FUEL, 4);
				escape();
			}

			stand(x(4), this.y, z(5));
			look(new Vec3(x(1), this.y + 1, z(2)));
			rest(1);
			shot("flat-22-copper");
			state("copper is begun");
		}

		// A row of belts in one sweep beside the furnaces, and only as many gone as lie there.
		this.ox = iron[0];
		this.oz = iron[1];

		if (takes("transport-belt")) {
			int before = has("transport-belt");
			stand(x(4), this.y, z(10.5));
			look(new Vec3(x(0.5), this.y, z(7.5)));
			turnTo(4);
			this.input.holdKey(o -> o.keyUse);

			for (double k = 0.5; k <= 7.5; k += 0.25) {
				float[] turn = aim(new Vec3(x(k), this.y, z(7.5)));
				this.input.lookAt(turn[0], turn[1]);
				this.context.waitTick();
			}

			this.input.releaseKey(o -> o.keyUse);
			this.context.waitTicks(10);
			long lie = IntStream.range(0, 8).filter(i -> stands(i, 7)).count();
			say("a sweep over 8 tiles: %d belts lie there, facing %s, %d gone from the bag", lie, IntStream.range(0, 8).mapToObj(i -> "" + standing(i, 7)).toList(), before - has("transport-belt"));
			shot("flat-23-belts");
		}

		// F on a drill: one is left in the bag, or none.
		slot(8);
		stand(x(1), this.y, z(-1.6));
		look(new Vec3(x(1), this.y + 1, z(1)));
		this.input.pressKey(InputConstants.KEY_F);
		this.context.waitTicks(6);
		shot("flat-24-picked-drill");
		say("F on a drill with %d in the bag: %s in hand", has("burner-mining-drill"), inHand());
		slot(8);
		look(new Vec3(x(1), this.y + 0.6, z(1)));

		// Taking up a belt and putting it back.
		stand(x(0.5), this.y, z(9.3));
		look(new Vec3(x(0.5), this.y + 0.1, z(7.5)));
		int belts = has("transport-belt");
		long from = System.nanoTime();
		this.input.holdKey(o -> o.keyAttack);

		for (int i = 0; i < 100 && stands(0, 7); i++) {
			this.context.waitTick();
		}

		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(4);
		say("a belt taken up in %.1f s: %s, %d more in the bag; its neighbour %s", (System.nanoTime() - from) / 1e9, stands(0, 7) ? "STILL THERE" : "gone", has("transport-belt") - belts,
				stands(1, 7) ? "stands" : "IS GONE TOO");
		heardSo("while it smelted");
	}

	/** Takes the plates out, and makes by hand whatever the game now lets one make, up to steam. */
	private void firstCrafts() {
		for (int round = 0; round < 7; round++) {
			for (int i = 0; i < 3; i++) {
				if (opens(i * 3, 2, i * 3 + 1, 5.6)) {
					int before = has("iron-plate");
					double[] out = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_OUTPUT, 0));

					if (out != null) {
						point(out);

						if (round == 0) {
							shot("flat-30-plates-" + i);
						}

						shiftClick();
					}

					say("round %d, furnace %d: %d plates taken, %d plates in the bag; status of drill %s and furnace %s", round, i, has("iron-plate") - before, has("iron-plate"),
							status(i * 3, 0), status(i * 3, 2));

					if (round % 2 == 1) {
						portion("coal", Layout.ROLE_FUEL, 2);
					}

					escape();
				}

				if (round % 2 == 1 && has("coal") > 0 && opens(i * 3, 0, i * 3 + 1, -1.6)) {
					portion("coal", Layout.ROLE_FUEL, 3);
					escape();
				}
			}

			heardSo("in round " + round);
			state("round " + round);
			hands(round);

			if ((System.nanoTime() - this.begun) / 1e9 > 470) {
				break;
			}

			rest(12);
		}

		stand(x(4), this.y, z(9));
		look(new Vec3(x(4), this.y + 1, z(2)));
		shot("flat-39-end");
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(6);
		shot("flat-39-bag");
		escape();
		state("at the end");
	}

	private String status(int tx, int tz) {
		ChunkData.Entity e = thing(tx, tz);
		return e == null ? "not there" : "" + status(e);
	}

	/** What the list for making by hand offers, and the next thing towards steam if it is on it. */
	private void hands(int round) {
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitTicks(15);

		if (!client(mc -> mc.gui.screen() instanceof HandScreen)) {
			say("H did not open the list");
			return;
		}

		shot("flat-31-hands-" + round);
		List<String> wanted = List.of("Iron gear wheel", "Pipe", "Copper cable", "Electronic circuit", "Offshore pump", "Boiler", "Steam engine", "Small electric pole", "Lab", "Automation science pack",
				"Electric mining drill", "Stone furnace", "Wooden chest", "Iron chest", "Radar");
		say("by hand in round %d there is: %s", round, wanted.stream().filter(n -> client(mc -> ((HandScreen) mc.gui.screen()).buttonCentre(n)) != null).toList());

		for (String name : round == 0 ? List.of("Iron gear wheel", "Pipe") : List.of("Offshore pump", "Boiler", "Steam engine", "Small electric pole", "Lab")) {
			double[] at = client(mc -> ((HandScreen) mc.gui.screen()).buttonCentre(name));

			if (at == null) {
				continue;
			}

			point(at);
			shot("flat-32-hands-" + round + "-" + name.toLowerCase(Locale.ROOT).replace(' ', '-'));
			String item = name.toLowerCase(Locale.ROOT).replace(' ', '-');

			if (has(item) > 0) {
				continue;
			}

			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(6);
			long from = System.nanoTime();
			boolean begun = client(mc -> !Hands.now().jobs().isEmpty());

			if (begun) {
				shot("flat-33-making-" + round + "-" + item);
			}

			for (int i = 0; i < 700 && client(mc -> !Hands.now().jobs().isEmpty()); i++) {
				this.context.waitTick();
			}

			say("%s by a click: %s, %.1f s, %d in the bag", name, begun ? "begun" : "NOT begun", (System.nanoTime() - from) / 1e9, has(item));
		}

		escape();
	}

	/** One click for one, or so many clicks, by the name in the list; waits until the hands are free. */
	private void makes(String name, String item, int clicks) {
		double[] at = client(mc -> mc.gui.screen() instanceof HandScreen h ? h.buttonCentre(name) : null);

		if (at == null) {
			say("the list for making by hand has no %s", name);
			return;
		}

		int before = has(item);
		long from = System.nanoTime();
		point(at);

		for (int i = 0; i < clicks; i++) {
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(3);
		}

		shot("steam-making-" + item);

		for (int i = 0; i < 1200 && client(mc -> !Hands.now().jobs().isEmpty()); i++) {
			this.context.waitTick();
		}

		say("%s, %d clicks: %d more after %.1f s", name, clicks, has(item) - before, (System.nanoTime() - from) / 1e9);
	}

	/** From the first plates to current, a lab and the first research. The metal of the next half hour is given, so that nobody need wait for it. */
	private void steam() {
		for (int i = 0; i < 150 && this.heard.stream().filter(s -> s.contains("Researched")).count() < 2; i++) {
			rest(1);
		}

		heardSo("before the steam");

		for (String give : List.of("iron-plate\"] 200", "copper-plate\"] 80", "coal\"] 50", "wood\"] 10", "stone\"] 20")) {
			command("give @a throughput:item[throughput:sim_item=\"" + give);
		}

		this.context.waitTicks(5);
		// What a player of Minecraft does with wood first: into the four squares of the bag.
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(4);
		double[][] at = client(mc -> {
			if (!(mc.gui.screen() instanceof InventoryScreen s)) {
				return null;
			}

			Slot wood = s.getMenu().slots.stream().filter(o -> called(o.getItem()).equals("wood")).findFirst().orElse(null);
			Slot grid = s.getMenu().slots.get(1);
			double x0 = (s.width - 176) / 2.0 + 8;
			double y0 = (s.height - 166) / 2.0 + 8;
			return wood == null ? null : new double[][] {{x0 + wood.x, y0 + wood.y}, {x0 + grid.x, y0 + grid.y}};
		});

		if (at != null) {
			point(at[0]);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(3);
			point(at[1]);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(6);
			shot("steam-01-wood-in-the-bag");
			say("wood in Minecraft's four squares gives %s", this.<String>client(mc -> called(((InventoryScreen) mc.gui.screen()).getMenu().slots.get(0).getItem())));
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			point(at[0]);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(3);
		}

		escape();
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitTicks(20);
		shot("steam-02-hands");
		makes("Offshore pump", "offshore-pump", 1);
		makes("Boiler", "boiler", 1);
		makes("Steam engine", "steam-engine", 1);
		makes("Small electric pole", "small-electric-pole", 2);
		makes("Pipe", "pipe", 5);
		makes("Lab", "lab", 1);
		makes("Automation science pack", "automation-science-pack", 2);
		shot("steam-03-hands-after");
		escape();
		state("made for steam");
		heardSo("while making it");
		int[] shore = host(s -> {
			ServerLevel l = s.overworld();
			int[] best = null;
			int px = Scale.tile(player(s).getBlockX());
			int pz = Scale.tile(player(s).getBlockZ());

			for (int dz = -90; dz <= 90; dz++) {
				for (int dx = -90; dx <= 90; dx++) {
					int tx = px + dx;
					int tz = pz + dz;

					if (best != null && Math.hypot(dx, dz) >= best[2]) {
						continue;
					}

					// Water to the north, and twelve tiles of bare ground to the south of it.
					boolean fits = wet(l, tx, tz - 1) && wet(l, tx, tz - 2) && wet(l, tx - 1, tz - 1) && wet(l, tx + 1, tz - 1);

					for (int j = 0; fits && j < 13; j++) {
						for (int i = -1; fits && i < 9; i++) {
							fits = !wet(l, tx + i, tz + j) && SimHost.active().at(l, new BlockPos(Scale.block(tx + i), Surfaces.PART_Y, Scale.block(tz + j))) == null;
						}
					}

					if (fits) {
						best = new int[] {tx, tz, (int) Math.hypot(dx, dz)};
					}
				}
			}

			return best;
		});

		if (shore == null) {
			say("no shore with room within 90 tiles of here");
			return;
		}

		say("a shore with room is %d tiles away", shore[2]);
		command(String.format(Locale.ROOT, "teleport @a %.1f %d %.1f", Scale.blocks(shore[0] + 5), Surfaces.PART_Y, Scale.blocks(shore[1] + 10)));
		this.context.waitTicks(60);
		this.ox = shore[0];
		this.oz = shore[1];
		this.y = Surfaces.PART_Y;
		look(new Vec3(x(0), this.y, z(0)));
		shot("steam-04-shore");
		builds("offshore-pump", 0, 0, 0.5, 0.5, 0.5, 3, 0);
		shot("steam-05-pump");

		for (int i = 2; i < 5; i++) {
			builds("pipe", 0, i, 0.5, i + 0.5, -1.5, i + 0.5, -1);
		}

		builds("boiler", 0, 5, 1.5, 6, 1.5, 9, -1);
		shot("steam-06-boiler");
		say("the shape of what stands: pump %s, pipe %s, boiler %s", status(0, 0), status(0, 3), status(0, 5));
		builds("steam-engine", 4, 5, 5.5, 7.5, 8.5, 7.5, -1);
		shot("steam-07-engine");
		builds("small-electric-pole", 7, 9, 7.5, 9.5, 7.5, 11.5, -1);
		builds("lab", 4, 11, 5.5, 12.5, 5.5, 15, -1);
		shot("steam-08-lab");
		heardSo("while building it");

		if (opens(4, 11, 5.5, 15)) {
			shot("steam-09-lab-menu");
			double[] from = mine("automation-science-pack");

			if (from != null) {
				point(from);
				shiftClick();
				shot("steam-10-lab-filled");
			}

			escape();
		}

		stand(x(3), this.y, z(17));
		look(new Vec3(x(3), this.y + 2, z(6)));
		rest(2);
		shot("steam-11-all");
		state("after the steam");
	}

	private static boolean wet(ServerLevel l, int tx, int tz) {
		BlockPos top = new BlockPos(Scale.block(tx), Surfaces.PART_Y - 1, Scale.block(tz));
		return l.isLoaded(top) && !(l.getFluidState(top).isEmpty() && l.getFluidState(top.below()).isEmpty());
	}

	// ---- what the owner found while playing the fourth version, step by step ----

	/** The wires of the core round a place of the lawn, as pairs of what they join. */
	private List<int[]> wires(int tx, int tz) {
		return host(s -> {
			int surface = Surfaces.in(player(s).level()).stream().filter(h -> h.y() == this.y).findFirst().orElseThrow().surface();
			Map<Long, int[]> all = new HashMap<>();

			for (int cz = (this.oz + tz >> 5) - 1; cz <= (this.oz + tz >> 5) + 1; cz++) {
				for (int cx = (this.ox + tx >> 5) - 1; cx <= (this.ox + tx >> 5) + 1; cx++) {
					for (ChunkData.Wire w : SimHost.active().read(surface, cx, cz).data().wires) {
						all.put(((long) Math.min(w.a(), w.b()) << 32) + Math.max(w.a(), w.b()), new int[] {w.a(), w.b()});
					}
				}
			}

			return List.copyOf(all.values());
		});
	}

	/** The machines near the aimed place, as they stand: whoever did not get one where they pointed wants to know where it went. */
	private String others(int tx, int tz) {
		StringBuilder out = new StringBuilder(" (aimed " + tx + " " + tz + ", near it:");

		for (ChunkData.Entity e : near(this.ox + tx, this.oz + tz, 1, e -> SimHost.active().protos().entity(e.proto()).name().startsWith("assembling"))) {
			out.append(String.format(Locale.ROOT, " middle %.1f %.1f", e.x() / 256.0 - this.ox, e.z() / 256.0 - this.oz));
		}

		return out.append(")").toString();
	}

	private int id(int tx, int tz) {
		ChunkData.Entity e = thing(tx, tz);
		return e == null ? -1 : e.id();
	}

	/** How many wires end at what stands there. */
	private String lead(int tx, int tz) {
		int id = id(tx, tz);
		StringBuilder out = new StringBuilder();

		for (int[] w : wires(tx, tz)) {
			if (w[0] == id || w[1] == id) {
				int other = w[0] == id ? w[1] : w[0];
				out.append(this.<String>host(s -> {
					var e = SimHost.active().entity(other);
					return e == null ? " (nothing: " + other + ")" : String.format(Locale.ROOT, " %s %.1f %.1f,", SimHost.active().protos().entity(e.entity().proto()).name(), e.entity().x() / 256.0 - this.ox, e.entity().z() / 256.0 - this.oz);
				}));
			}
		}

		return out.isEmpty() ? " nowhere" : out.toString();
	}

	/** The colours of the wires between two places. */
	private String colours(int ax, int az, int bx, int bz) {
		int a = id(ax, az);
		int b = id(bx, bz);
		return host(s -> {
			int surface = Surfaces.in(player(s).level()).stream().filter(h -> h.y() == this.y).findFirst().orElseThrow().surface();
			boolean[] has = new boolean[3];

			for (int[] t : new int[][] {{ax, az}, {bx, bz}}) {
				for (ChunkData.Wire w : SimHost.active().read(surface, this.ox + t[0] >> 5, this.oz + t[1] >> 5).data().wires) {
					if (w.a() == a && w.b() == b || w.a() == b && w.b() == a) {
						has[w.colour()] = true;
					}
				}
			}

			String out = (has[Layout.WIRE_COPPER] ? " copper" : "") + (has[Layout.WIRE_RED] ? " red" : "") + (has[Layout.WIRE_GREEN] ? " green" : "");
			return out.isEmpty() ? " none" : out;
		});
	}

	private long ends(int tx, int tz) {
		int id = id(tx, tz);
		return wires(tx, tz).stream().filter(w -> w[0] == id || w[1] == id).count();
	}

	/** What of its speed a machine has by its network, in percent; -1 if nothing stands there. */
	private int speed(int tx, int tz) {
		int id = id(tx, tz);
		return id < 0 ? -1 : host(s -> (int) Math.round(SimHost.active().entity(id).clockRate() * 100.0 / 65535));
	}

	/** By hand: the bar's place, the way one stands, the button. */
	private boolean hand(int bar, String item, int tx, int tz, double mx, double mz) {
		give(bar, item, 50);
		slot(bar);
		stand(x(mx), this.y, z(mz + 3.2));
		look(new Vec3(x(mx), this.y, z(mz)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);

		if (escape()) {
			say("%s at %d %d: the click opened a menu", item, tx, tz);
		}

		return stands(tx, tz);
	}

	private void breaks(String what, int tx, int tz, double mx, double mz, double high) {
		slot(8);
		stand(x(mx), this.y, z(mz + 2.2));
		look(new Vec3(x(mx), this.y + high, z(mz)));
		long from = System.nanoTime();
		this.input.holdKey(o -> o.keyAttack);

		for (int i = 0; i < 160 && stands(tx, tz); i++) {
			this.context.waitTick();
		}

		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(3);
		say("%s: %s after %.1f s of the left button", what, stands(tx, tz) ? "STILL THERE" : "gone", (System.nanoTime() - from) / 1e9);
	}

	/** 32, 34, 35: poles and what is beside them, wires to every pole in reach, and what is left of them when a pole goes. */
	private void poles() {
		walk();
		// A machine beside each kind of pole, at so many tiles between them, straight and over the corner.
		int row = 0;

		for (String kind : List.of("small-electric-pole", "medium-electric-pole", "big-electric-pole", "substation")) {
			int size = size(kind)[0];
			boolean wide = kind.equals("substation");
			int px = 20;
			int pz = 6 + row * 17;
			row++;
			double middle = size / 2.0;
			boolean there = hand(0, kind, px, pz, px + middle, pz + middle);
			boolean fed = scenery("solar-panel", px - 3, pz + size, 0);
			StringBuilder out = new StringBuilder();
			boolean had = true;

			for (int gap = 0; gap <= (wide ? 12 : 4); gap += wide ? 2 : 1) {
				// To the right of it, then taken away again by the server.
				int mx = px + size + gap;
				int mz = pz - 1;
				boolean built = hand(1, "assembling-machine-1", mx, mz, mx + 1.5, mz + 1.5);
				rest(0.4);
				int id = id(mx, mz);
				boolean has = built && speed(mx, mz) > 0;
				out.append(String.format(Locale.ROOT, " gap %d: %s, %d%%;", gap, built ? "built" : "not built" + others(mx, mz), built ? speed(mx, mz) : -1));

				if (gap == 0 || has != had) {
					slot(8);
					look(new Vec3(x(mx + 1.5), this.y + 1.5, z(mz + 1.5)));
					shot("poles-" + kind + "-gap-" + gap);
				}

				had = has;

				if (id >= 0) {
					this.game.getServer().runOnServer(s -> SimHost.active().push(player(s), Action.mine(id), false));
					this.context.waitTicks(4);
				}
			}

			say("poles: %s %s, source %s;%s", kind, there ? "stands" : "NOT BUILT", fed ? "stands" : "NOT THERE", out);
		}

		// The machine first and the pole after it.
		hand(1, "assembling-machine-1", 40, 8, 41.5, 9.5);
		scenery("solar-panel", 44, 12, 0);
		hand(0, "small-electric-pole", 43, 10, 43.5, 10.5);
		rest(0.4);
		say("poles: machine first, small pole beside it after: %d%%", speed(40, 8));
		// A second pole out of reach of the first, a machine beside it: what does one see?
		hand(0, "small-electric-pole", 53, 10, 53.5, 10.5);
		hand(1, "assembling-machine-1", 54, 8, 55.5, 9.5);
		rest(0.4);
		say("poles: a pole ten tiles on has %d wires, the machine beside it %d%%", ends(53, 10), speed(54, 8));
		slot(8);
		stand(x(51), this.y, z(16));
		look(new Vec3(x(51), this.y + 2, z(10)));
		shot("poles-second-out-of-reach");
	}

	/** 34 and 35. */
	private void cables() {
		walk();
		StringBuilder out = new StringBuilder();
		int[][] at = {{6, 30}, {12, 30}, {18, 30}, {6, 36}, {18, 36}, {12, 35}};

		for (int[] a : at) {
			boolean built = hand(0, "medium-electric-pole", a[0], a[1], a[0] + 0.5, a[1] + 0.5);
			out.append(String.format(Locale.ROOT, " %d %d %s: %d wires to%s;", a[0], a[1], built ? "built" : "NOT built", ends(a[0], a[1]), lead(a[0], a[1])));
		}

		// The nearest first, at most five, none to one that hangs on one just chosen; at these places that gives 0, 1, 1, 1, 1, 3.
		say("cables: medium poles one after another (0, 1, 1, 1, 1, 3 by the rule at these places):%s", out);
		slot(8);
		fly();
		hang(x(12.5), this.y + 11, z(48));
		look(new Vec3(x(12.5), this.y + 5, z(33)));
		shot("cables-six-poles");
		walk();

		for (String kind : List.of("medium-electric-pole", "big-electric-pole")) {
			boolean big = kind.startsWith("big");
			int size = big ? 2 : 1;
			int step = big ? 12 : 6;
			// Over the border of two chunks, where a wire is known to both, and once within one.
			int border = 32 - Math.floorMod(this.ox, 32);

			for (int way = 0; way < 3; way++) {
				boolean over = way < 2;
				boolean backwards = way == 1;
				int z0 = big ? 60 + way * 5 : 48 + way * 4;
				int first = over ? border - 1 - size + 1 : border + 2;
				int[] xs = over ? new int[] {first - step, first, first + step} : new int[] {first, first + step, first + 2 * step};
				xs = Arrays.stream(xs).filter(v -> v >= 0 && v < 62).toArray();

				for (int i = 0; i < xs.length; i++) {
					int tx = xs[backwards ? xs.length - 1 - i : i];
					boolean built = hand(0, kind, tx, z0, tx + size / 2.0, z0 + size / 2.0);
					say("cables: %s at %d %d %s, its wires lead to%s", kind, tx, z0, built ? "built" : "NOT built", lead(tx, z0));
				}

				if (xs.length < 2) {
					continue;
				}

				int mid = xs[xs.length / 2];
				int gone = id(mid, z0);
				long before = ends(mid, z0);
				fly();
				hang(x(mid + 0.5), this.y + 9, z(z0 + 12));
				look(new Vec3(x(mid + 0.5), this.y + 6, z(z0)));
				String name = "cables-" + (big ? "big" : "medium") + (over ? "-over-a-border" : "-within") + (backwards ? "-other-way" : "");
				shot(name + "-1-before");
				walk();
				// Between the first two, once with each behind one's back: the cable over one's head has to stay.
				int a = xs[0];
				int b = xs[1];

				for (boolean left : new boolean[] {true, false}) {
					stand(x((a + b + size) / 2.0), this.y, z(z0 + size / 2.0));
					look(new Vec3(x((left ? a : b) + size / 2.0), this.y + (big ? 12 : 5), z(z0 + size / 2.0)));
					shot(name + (left ? "-0-left" : "-0-right"));
				}
				breaks(kind + (over ? " by the border" : ""), mid, z0, mid + size / 2.0, z0 + size / 2.0, 0.6);
				fly();
				hang(x(mid + 0.5), this.y + 9, z(z0 + 12));
				look(new Vec3(x(mid + 0.5), this.y + 6, z(z0)));
				shot(name + "-2-after");
				rest(4);
				shot(name + "-3-after-4s");
				say("cables: %s, %s: %d wires before, %d wires of it left in the core after", kind, over ? "over the border of two chunks" : "within one chunk", before,
						wires(mid, z0).stream().filter(w -> w[0] == gone || w[1] == gone).count());
				walk();
			}
		}

		// Three in a row with a red and a green wire along all of them, and the middle one goes. 4 tiles apart the outer two
		// reach each other (8 of 9) and have to be joined in all three colours; 7 apart (14) nothing may join them or stay.
		for (int gap : new int[] {4, 7}) {
			int z0 = gap == 4 ? 20 : 4;
			int[] xs = {44 - gap, 44, 44 + gap};

			for (int tx : xs) {
				boolean built = hand(0, "medium-electric-pole", tx, z0, tx + 0.5, z0 + 0.5);
				say("cables: row with %d between, %d %d %s, its wires lead to%s", gap, tx, z0, built ? "built" : "NOT built", lead(tx, z0));
			}

			// No key or menu lays a red or a green wire (29 Dec), so the server lays them.
			for (int i = 0; i < 2; i++) {
				stand(x(xs[i] + 0.5), this.y, z(z0 + 3));

				for (boolean green : new boolean[] {false, true}) {
					Action.WireEnd a = new Action.WireEnd(id(xs[i], z0), 0);
					Action.WireEnd b = new Action.WireEnd(id(xs[i + 1], z0), 0);
					this.game.getServer().runOnServer(s -> SimHost.active().push(player(s), Action.wireSignal(a, b, green, true), false));
				}

				this.context.waitTicks(4);
			}

			this.context.waitTicks(6);
			int gone = id(44, z0);
			say("cables: row with %d between, before: left to middle%s, middle to right%s", gap, colours(xs[0], z0, 44, z0), colours(44, z0, xs[2], z0));
			fly();
			hang(x(44.5), this.y + 8, z(z0 + 9));
			look(new Vec3(x(44.5), this.y + 5, z(z0)));
			shot("cables-row-" + gap + "-1-before");
			walk();
			breaks("medium pole in the row with " + gap + " between", 44, z0, 44.5, z0 + 0.5, 0.6);
			fly();
			hang(x(44.5), this.y + 8, z(z0 + 9));
			look(new Vec3(x(44.5), this.y + 5, z(z0)));
			shot("cables-row-" + gap + "-2-after");
			rest(4);
			shot("cables-row-" + gap + "-3-after-4s");
			say("cables: row with %d between, after: left to right%s (%s expected), %d wires of the one that is gone left in the core", gap,
					colours(xs[0], z0, xs[2], z0), gap == 4 ? "copper red green" : "none", wires(44, z0).stream().filter(w -> w[0] == gone || w[1] == gone).count());
			walk();
		}
	}

	/** One builds a tile beside where one meant to, takes it away and builds again: does the second click build where the outline is? */
	private void again() {
		walk();
		int row = 0;

		for (String item : List.of("assembling-machine-1", "iron-chest", "transport-belt", "inserter")) {
			int size = size(item)[0];
			int tz = 6 + row++ * 8;

			for (int shift = 0; shift < 3; shift++) {
				int tx = 6 + shift * 14;
				double mid = size / 2.0;
				boolean first = hand(0, item, tx, tz, tx + mid, tz + mid);
				// The left button with the same thing still in hand, as one stands.
				look(new Vec3(x(tx + mid), this.y + 0.3, z(tz + mid)));
				this.input.holdKey(o -> o.keyAttack);

				for (int i = 0; i < 100 && stands(tx, tz); i++) {
					this.context.waitTick();
				}

				this.input.releaseKey(o -> o.keyAttack);
				this.context.waitTicks(6);
				boolean gone = !stands(tx, tz);
				look(new Vec3(x(tx + shift + mid), this.y, z(tz + mid)));
				double[] outline = place();
				int[] g = ghost();
				shot("again-" + item + "-" + shift + "-1-before");
				this.input.pressKey(o -> o.keyUse);
				this.context.waitTicks(8);
				String opened = told();
				escape();
				StringBuilder at = new StringBuilder();

				for (ChunkData.Entity e : near(this.ox + tx, this.oz + tz, 1, e -> SimHost.active().protos().entity(e.proto()).name().equals(item))) {
					double ex = e.x() / 256.0 - this.ox;
					double ez = e.z() / 256.0 - this.oz;

					if (Math.abs(ex - tx) < 7 && Math.abs(ez - tz) < 4) {
						at.append(String.format(Locale.ROOT, " (%.1f %.1f)", ex, ez));
					}
				}

				say("again: %s %s, %s; aimed %d tiles beside it at %.1f %.1f: outline %s, after the click there stands%s, %s", item, first ? "built" : "NOT built", gone ? "taken away" : "STILL THERE", shift, tx + shift + mid, tz + mid,
						outline == null || g == null ? "none" : String.format(Locale.ROOT, "%s at %.1f %.1f", g[1] == 1 ? "clear" : "red", outline[0], outline[1]), at.isEmpty() ? " nothing" : at, opened);
				shot("again-" + item + "-" + shift + "-2-after");
			}
		}
	}

	/** The ordinary world as it is: things set on grass, on slopes, by water and under trees, one after the other while one walks on, each by a look and a click. */
	private void wild() {
		command("clear @a");
		command("gamemode survival @a");
		walk();
		List<String> things = List.of("burner-mining-drill", "stone-furnace", "iron-chest", "transport-belt", "inserter", "assembling-machine-1", "small-electric-pole", "boiler", "steam-engine", "pipe", "lab", "rail");
		List<String> out = new ArrayList<>();
		int built = 0;

		for (int round = 0; round < 3; round++) {
			for (int i = 0; i < things.size(); i++) {
				String item = things.get(i);
				float yaw = round * 120 + i * 20;
				give(0, item, 20);
				slot(0);
				this.input.lookAt(yaw, 0);
				this.input.holdKey(o -> o.keyJump);
				this.input.holdKeyFor(o -> o.keyUp, 25);
				this.input.releaseKey(o -> o.keyJump);
				this.context.waitTicks(12);
				this.input.lookAt(yaw, 32);
				this.context.waitTicks(4);
				int[] g = ghost();
				int before = has(item);
				String name = "wild-" + round + "-" + item;
				shot(name + "-1-before");
				this.input.pressKey(o -> o.keyUse);
				this.context.waitTicks(8);
				boolean done = has(item) < before;
				built += done ? 1 : 0;
				String menu = told();
				shot(name + "-2-after");
				escape();
				out.add(String.format(Locale.ROOT, "%s: outline %s, %s%s", item, g == null ? "none" : g[1] == 1 ? "clear" : "red", done ? "BUILT" : "not built", menu.equals("no menu") ? "" : ", " + menu));
			}
		}

		say("wild: %d of %d built with one click: %s", built, out.size(), out);

		// A line of belts with the button held while walking, four ways over whatever ground there is.
		for (int way = 0; way < 4; way++) {
			give(0, "transport-belt", 60);
			slot(0);
			this.input.lookAt(way * 90, 45);
			this.context.waitTicks(4);
			double[] from = client(mc -> new double[] {mc.player.getX(), mc.player.getY(), mc.player.getZ()});
			this.input.holdKey(o -> o.keyUse);
			this.input.holdKey(o -> o.keyJump);
			this.input.holdKeyFor(o -> o.keyUp, 80);
			this.input.releaseKey(o -> o.keyJump);
			this.input.releaseKey(o -> o.keyUse);
			this.context.waitTicks(10);
			double[] to = client(mc -> new double[] {mc.player.getX(), mc.player.getY(), mc.player.getZ()});
			say("wild: belts with the button held, way %d: %d laid over %.0f blocks, the ground goes %+.0f", way, 60 - has("transport-belt"), Math.hypot(to[0] - from[0], to[2] - from[2]), to[1] - from[1]);
			this.input.lookAt(way * 90 + 180, 25);
			this.context.waitTicks(4);
			shot("wild-belts-" + way);
		}

		command("gamemode creative @a");
	}

	/** 30: a roboport set up by hand, opened, and robots put into it as one would try. */
	private void port() {
		walk();
		boolean built = hand(0, "roboport", 6, 10, 8, 12);
		say("port: %s", built ? "built" : "NOT built");
		stand(x(8), this.y, z(16.5));

		for (boolean power : new boolean[] {false, true}) {
			String when = power ? "powered" : "dark";

			if (power) {
				for (int i = 0; i < 6; i++) {
					say("port: solar panel %d %s", i, scenery("solar-panel", 11 + 3 * (i % 2), new int[] {7, 15, 18}[i / 2], 0) ? "stands" : "is NOT there");
				}

				hand(2, "substation", 11, 13, 12, 14);
				rest(3);
			}

			give(3, "logistic-robot", 50);
			give(4, "construction-robot", 50);
			give(5, "repair-pack", 50);
			slot(8);

			if (!opens(6, 10, 8, 16.4)) {
				continue;
			}

			shot("port-" + when + "-1-open");
			double[] slot = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_ROBOTS, 0));
			double[] kits = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_MAIN, 0));
			say("port, %s: a place for robots %s, a place for repair packs %s", when, slot == null ? "is NOT there" : "is there", kits == null ? "is NOT there" : "is there");

			for (String item : List.of("logistic-robot", "construction-robot", "repair-pack")) {
				int before = has(item);
				double[] from = mine(item);

				if (from != null) {
					point(from);
					shiftClick();
					this.context.waitTicks(6);
				}

				say("port, %s: Shift and a click on 50 %s: %d go in", when, item, before - has(item));
			}

			shot("port-" + when + "-2-after-shift");
			escape();
			this.context.waitTicks(4);

			// With the robots in hand, a click on the roboport itself.
			slot(3);
			stand(x(8), this.y, z(16.4));
			look(new Vec3(x(8), this.y + 1, z(12)));
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(10);
			say("port, %s: a click with robots in hand: %s, %d left in hand", when, told(), has("logistic-robot"));
			shot("port-" + when + "-3-click-with-robots");
			escape();
		}

		if (opens(6, 10, 8, 16.4)) {
			shot("port-9-in-the-end");
			escape();
		}
	}

	/** The factory's things in creative mode, from the key E on, by mouse alone: every tab from top to bottom, the search, the qualities, and what one then has in hand. */
	private void shelves() {
		walk();
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.waitTicks(4);
		shot("shelves-01-as-it-opens");
		int turned = 0;

		for (int i = 0; i < CreativeTab.tabs().size(); i++) {
			int n = i;
			CreativeModeTab tab = client(mc -> CreativeTab.tabs().get(n));

			// The arrow beside the tabs, until the page with this tab is there.
			for (int t = 0; t < 6 && !client(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).getPage(tab) == ((FabricCreativeModeInventoryScreen) mc.gui.screen()).getCurrentPage()); t++) {
				double[] next = client(mc -> {
					double[] at = null;

					for (var w : mc.gui.screen().children()) {
						if (w instanceof AbstractWidget b && b.isActive() && b.getClass().getName().contains("fabric") && (at == null || b.getX() > at[0])) {
							at = new double[] {b.getX() + b.getWidth() / 2.0, b.getY() + b.getHeight() / 2.0};
						}
					}

					return at;
				});

				if (next == null) {
					say("shelves: no arrow leads to the page of tab %d", i + 1);
					break;
				}

				point(next);
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
				this.context.waitTicks(4);
				turned++;
				shot("shelves-02-page-" + turned);
			}

			point(client(mc -> new double[] {(mc.gui.screen().width - 195) / 2 + tab.column() * 27 + 13,
					tab.row() == CreativeModeTab.Row.TOP ? (mc.gui.screen().height - 136) / 2 - 14 : (mc.gui.screen().height + 136) / 2 + 14}));
			shot("shelves-1" + i + "-tab-pointed-at");
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(4);
			boolean on = client(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).getSelectedTab() == tab);
			List<String> things = client(mc -> ((CreativeModeInventoryScreen) mc.gui.screen()).getMenu().items.stream().map(PlaySession::called).toList());
			int rows = (things.size() + 8) / 9;
			say("shelves: tab %d, \"%s\": %s, %d things in %d rows: %s", i + 1, client(mc -> tab.getDisplayName().getString()), on ? "open" : "NOT OPEN after a click", things.stream().filter(t -> !t.equals("nothing")).count(), rows, things);

			for (int top = 0; top == 0 || top + 5 <= rows + 4 && top < rows; top += 5) {
				double[] first = client(mc -> new double[] {(mc.gui.screen().width - 195) / 2 + 9 + 8, (mc.gui.screen().height - 136) / 2 + 18 + 8});
				point(first);
				shot("shelves-1" + i + "-rows-from-" + (top + 1));

				for (int w = 0; w < 5; w++) {
					this.input.scroll(-1);
					this.context.waitTick();
				}

				this.context.waitTicks(2);
			}
		}

		say("shelves: the arrow was clicked %d times in all", turned);
		// The five buttons left of the plate: what each says, and what one then takes.
		List<double[]> grades = client(mc -> mc.gui.screen().children().stream().filter(w -> w instanceof AbstractWidget b && b.isActive() && b.getX() < (mc.gui.screen().width - 195) / 2 && b.getY() > (mc.gui.screen().height - 136) / 2)
				.map(w -> new double[] {((AbstractWidget) w).getX() + ((AbstractWidget) w).getWidth() / 2.0, ((AbstractWidget) w).getY() + ((AbstractWidget) w).getHeight() / 2.0}).toList());
		say("shelves: %d buttons left of the plate", grades.size());

		for (int i = 0; i < grades.size(); i++) {
			point(grades.get(i));
			shot("shelves-30-quality-" + (i + 1));
		}

		if (!grades.isEmpty()) {
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(4);
			point(client(mc -> new double[] {(mc.gui.screen().width - 195) / 2 + 9 + 18 + 8, (mc.gui.screen().height - 136) / 2 + 18 + 8}));
			shot("shelves-31-the-best");
			this.input.pressKey(InputConstants.KEY_1 + 4);
			this.context.waitTicks(3);
		}

		escape();
		slot(4);
		say("shelves: in hand after the best quality and the key 5: %s", inHand());
		shot("shelves-32-in-hand");
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.waitTicks(4);
		shot("shelves-33-opened-again");

		if (!grades.isEmpty()) {
			point(grades.getFirst());
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(4);
		}

		escape();

		// The words one would type for things one knows from the original.
		for (String[] w : new String[][] {{"belt", "transport-belt"}, {"assembling", "assembling-machine-1"}, {"red science", "automation-science-pack"}, {"pole", "small-electric-pole"}, {"pipe", "pipe"}}) {
			say("shelves: searched for \"%s\": in hand %s", w[0], fetch(w[0], w[1], 1));
		}

		this.input.pressKey(Bar.ALL);
		this.context.waitTicks(8);
		shot("shelves-40-behind-b");
		escape();
	}

	/** 45: robots put in, taken out and let go by hand as one would try it: by the roboport, by other machines, over water, up a step, far from any roboport. */
	private void robots() {
		walk();
		say("robots: roboport %s", hand(0, "roboport", 6, 10, 8, 12) ? "built" : "NOT built");
		stand(x(14), this.y, z(13));

		for (int i = 0; i < 6; i++) {
			scenery("solar-panel", 11 + 3 * (i % 3), 4 + 3 * (i / 3), 0);
		}

		hand(2, "substation", 12, 11, 13, 12);
		rest(4);
		give(3, "logistic-robot", 50);
		give(4, "construction-robot", 50);
		give(5, "repair-pack", 50);
		slot(8);

		if (opens(6, 10, 8, 16.4)) {
			for (int role : new int[] {Layout.ROLE_ROBOTS, Layout.ROLE_MAIN}) {
				say("robots: %d places for %s", IntStream.range(0, 20).filter(i -> client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, i) != null)).count(), role == Layout.ROLE_MAIN ? "repair packs" : "robots");
			}

			shot("robots-01-empty");

			for (String item : List.of("logistic-robot", "construction-robot", "repair-pack")) {
				double[] from = mine(item);
				int before = has(item);

				if (from != null) {
					point(from);
					shiftClick();
					this.context.waitTicks(6);
				}

				say("robots: Shift and a click on 50 %s: %d go in", item, before - has(item));
			}

			shot("robots-02-all-in");
			double[] to = client(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_ROBOTS, 0));

			if (to != null) {
				point(to);
				shot("robots-03-pointed-at");
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
				this.context.waitTicks(4);
				say("robots: a click on the first place: %s on the pointer", held());
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
				this.context.waitTicks(4);
				say("robots: a click again: %s on the pointer", held());
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);
				this.context.waitTicks(4);
				say("robots: the other button: %s on the pointer", held());
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);
				this.context.waitTicks(4);
				say("robots: the other button again: %s on the pointer", held());
				this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
				this.context.waitTicks(4);
				int before = has("logistic-robot");
				shiftClick();
				this.context.waitTicks(6);
				say("robots: Shift and a click on the first place: %d come into the bag, %s on the pointer", has("logistic-robot") - before, held());
				shot("robots-04-taken-out");
			}

			escape();
		}

		command("clear @a");
		command("gamemode survival @a");
		give(3, "logistic-robot", 50);
		give(4, "construction-robot", 50);
		free("by-the-roboport", 3, 15.5, this.y, 22.5);
		free("construction-by-the-roboport", 4, 3.5, this.y, 20.5);
		// On the wall of the roboport itself, on a machine beside it, and on a chest.
		command("gamemode creative @a");
		hand(1, "assembling-machine-1", 24, 12, 25.5, 13.5);
		hand(1, "iron-chest", 30, 13, 30.5, 13.5);
		command("gamemode survival @a");
		free("on-the-roboport", 3, 8, this.y + 1.5, 13.8);
		free("on-an-assembler", 3, 25.5, this.y + 1.5, 14.9);
		free("on-a-chest", 3, 30.5, this.y + 0.8, 13.9);
		// Over water, on a step, and where no roboport reaches.
		command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:water", (int) x(16), this.y - 1, (int) z(26), (int) x(24), this.y - 1, (int) z(32)));
		command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:stone", (int) x(30), this.y, (int) z(22), (int) x(36), this.y, (int) z(26)));
		this.context.waitTicks(10);
		free("over-water", 3, 20.5, this.y - 0.1, 29.5);
		free("on-a-step", 3, 33.5, this.y + 1, 25.5);
		free("against-a-step", 3, 33.5, this.y + 0.5, 26.9);
		free("far-from-any-roboport", 3, 60.5, this.y, 66.5);
		command("gamemode creative @a");

		if (opens(6, 10, 8, 16.4)) {
			shot("robots-20-in-the-end");
			escape();
		}
	}

	/** Lets one robot go with a click on a place, by eye: how many are left in hand, what one is told, and where it is after 0.3, 1.5 and 6 s, looking up after it. */
	private void free(String name, int bar, double tx, double height, double tz) {
		String item = bar == 4 ? "construction-robot" : "logistic-robot";
		slot(bar);
		stand(x(tx), this.y, z(tz + 3.4));
		look(new Vec3(x(tx), height, z(tz)));
		int before = has(item);
		int home = inside(6, 10, item);
		shot("robots-" + name + "-0-aimed");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
		int gone = before - has(item);
		String menu = told();
		escape();
		slot(8);
		look(new Vec3(x(tx), height + 3, z(tz)));
		shot("robots-" + name + "-1");
		rest(1.2);
		shot("robots-" + name + "-2");
		rest(5);
		shot("robots-" + name + "-3");
		say("robots, %s: %d leave the hand, %s; in the roboport %d before and %d after 6 s", name, gone, menu, home, inside(6, 10, item));
	}

	/** What hangs on the pointer in an open menu. */
	private String held() {
		return client(mc -> mc.player.containerMenu.getCarried().getCount() + " " + called(mc.player.containerMenu.getCarried()));
	}

	/** 49: track laid as one does it in a hurry: near and far to the edge of one's reach, and click upon click while walking. */
	private void trackWalk() {
		walk();
		give(0, "rail", 60);
		slot(0);

		for (int far = 2; far <= 18; far += 2) {
			// In blocks from the feet, straight on.
			stand(x(10 + far * 2.5), this.y, z(20));
			this.context.waitTicks(2);
			look(new Vec3(x(10 + far * 2.5), this.y, z(20) - far));
			int[] g = ghost();
			double[] where = place();
			int before = has("rail");
			this.input.pressKey(k -> k.keyUse);
			this.context.waitTicks(5);
			say("trackwalk: aimed %d blocks away: outline %s, %d rails leave the hand", far, g == null || where == null ? "none" : String.format(Locale.ROOT, "%s at %.1f blocks", g[1] == 1 ? "clear" : "red", (20 - where[1]) * 2), before - has("rail"));
			escape();

			if (far >= 10) {
				shot("trackwalk-aimed-" + far);
			}
		}

		for (int way = 0; way < 2; way++) {
			// Along the track (the outline lies north and south at first), then across it.
			give(0, "rail", 60);
			slot(0);
			double sx = way == 0 ? 6 : 4;
			double sz = way == 0 ? 66 : 70;
			stand(x(sx), this.y, z(sz));
			this.input.lookAt(way == 0 ? 180 : -90, 40);
			this.context.waitTicks(4);
			int before = has("rail");
			this.input.holdKey(k -> k.keyUp);

			for (int i = 0; i < 24; i++) {
				this.input.pressKey(k -> k.keyUse);
				this.context.waitTicks(3);
			}

			this.input.releaseKey(k -> k.keyUp);
			this.context.waitTicks(5);
			escape();
			double[] end = client(mc -> new double[] {mc.player.getX() / 2 - this.ox, mc.player.getZ() / 2 - this.oz});
			List<String> at = new ArrayList<>();

			for (ChunkData.Entity e : near(this.ox + (int) ((sx + end[0]) / 2), this.oz + (int) ((sz + end[1]) / 2), 2, e -> SimHost.active().protos().entity(e.proto()).name().contains("rail"))) {
				double ex = e.x() / 256.0 - this.ox;
				double ez = e.z() / 256.0 - this.oz;

				if (way == 0 ? Math.abs(ex - sx) < 4 && ez > 24 : Math.abs(ez - sz) < 4) {
					at.add(String.format(Locale.ROOT, "(%.1f %.1f dir %d)", ex, ez, e.dir()));
				}
			}

			say("trackwalk: 24 clicks while walking %s from %.0f %.0f to %.1f %.1f: %d rails leave the hand, there lie %s", way == 0 ? "along" : "across", sx, sz, end[0], end[1], before - has("rail"), at);
			slot(8);
			fly();
			hang((x(sx) + x(end[0])) / 2, this.y + 16, (z(sz) + z(end[1])) / 2 + 10);
			look(new Vec3((x(sx) + x(end[0])) / 2, this.y, (z(sz) + z(end[1])) / 2));
			shot("trackwalk-" + (way == 0 ? "along" : "across"));
			walk();
		}
	}

	/** 49: a second piece of track on, in and beside the first, every way it turns; and 52: a locomotive taken away again. */
	private void tracks() {
		walk();
		int[][] by = {{0, 0}, {1, 0}, {0, 1}, {1, 1}};
		int shots = 0;

		for (int o = 0; o < by.length; o++) {
			StringBuilder out = new StringBuilder();

			for (int turn = 0; turn < 8; turn++) {
				int tx = 3 + turn * 7;
				int tz = 4 + o * 8;
				// Scenery is set in the player's name, so it has to be within their reach.
				stand(x(tx + 1), this.y, z(tz + 5));
				this.context.waitTicks(3);
				set("straight-rail", tx + 1, tz + 1, 0);
				long before = rails(tx, tz);
				give(0, "rail", 50);
				slot(0);
				look(new Vec3(x(tx + 1 + by[o][0] * 1.0), this.y, z(tz + 1 + by[o][1] * 1.0)));

				for (int r = 0; r < turn; r++) {
					this.input.pressKey(Interaction.ROTATE);
					this.context.waitTicks(2);
				}

				int[] g = ghost();
				double[] where = place();

				if (turn < 4 && o < 2) {
					shot("tracks-" + o + "-" + turn + "-before");
				}

				this.input.pressKey(k -> k.keyUse);
				this.context.waitTicks(5);
				escape();
				long after = rails(tx, tz);
				out.append(String.format(Locale.ROOT, " R %d: shape %s at %s, %s;", turn, g == null ? "none" : g[0] + (g[1] == 1 ? " clear" : " red"),
						where == null ? "-" : String.format(Locale.ROOT, "%+.1f %+.1f", where[0] - tx - 1, where[1] - tz - 1), after > before ? "BUILT" : "refused"));

				out.append(" now" + lie(tx, tz) + ";");

				if (after > before && turn < 4 && shots < 16) {
					shots++;
					slot(8);
					fly();
					hang(x(tx + 1), this.y + 6, z(tz + 4));
					look(new Vec3(x(tx + 1), this.y, z(tz + 1)));
					shot("tracks-" + o + "-" + turn + "-built");
					walk();
				}

				// Back to no turns, for the next one.
				slot(0);

				for (int r = turn; r > 0 && r < 8; r++) {
					this.input.pressKey(Interaction.ROTATE);
					this.context.waitTicks(1);
				}
			}

			say("tracks: a second piece aimed %d %d tiles beside the first:%s", by[o][0], by[o][1], out);
		}

		stand(x(13), this.y, z(48));
		this.context.waitTicks(3);

		for (int i = 0; i < 8; i++) {
			set("straight-rail", 6 + i * 2 + 1, 45, 4);
		}

		say("tracks: under the locomotive lie%s", lie(12, 44));
		give(1, "locomotive", 5);
		slot(1);
		look(new Vec3(x(13), this.y, z(45)));
		shot("tracks-locomotive-before");
		this.input.pressKey(k -> k.keyUse);
		this.context.waitTicks(10);
		escape();
		shot("tracks-locomotive-built");
		carriage("locomotive");
		give(1, "cargo-wagon", 5);
		slot(1);
		stand(x(13), this.y, z(48));
		look(new Vec3(x(13), this.y, z(45)));
		this.input.pressKey(k -> k.keyUse);
		this.context.waitTicks(10);
		escape();
		shot("tracks-cargo-wagon-built");
		carriage("cargo-wagon");
	}

	/** 52: where across the track one has to point for a locomotive, from all four sides; then one is set, walked at and taken away, with coal in it. */
	private void engine() {
		walk();
		stand(x(13), this.y, z(48));
		this.context.waitTicks(3);

		for (int i = 0; i < 8; i++) {
			set("straight-rail", 7 + i * 2, 45, 4);
		}

		stand(x(33), this.y, z(45));

		for (int i = 0; i < 8; i++) {
			set("straight-rail", 31, 38 + i * 2, 0);
		}

		this.context.waitTicks(10);

		for (String item : List.of("locomotive", "cargo-wagon")) {
			give(1, item, 5);
			slot(1);

			for (String side : List.of("south", "north", "east", "west")) {
				boolean along = side.equals("south") || side.equals("north");
				int from = side.equals("south") || side.equals("east") ? 1 : -1;
				stand(x(along ? 13 : 31 + 3 * from), this.y, z(along ? 45 + 3 * from : 45));
				StringBuilder out = new StringBuilder();

				for (int q = -4; q <= 4; q++) {
					double off = q * 0.24;
					// The top of the rails, where the eye meets them.
					look(new Vec3(x(along ? 13 : 31 + off), this.y + 0.35, z(along ? 45 + off : 45)));
					int[] g = ghost();
					double[] where = place();
					out.append(String.format(Locale.ROOT, " %+.2f %s;", off * from, g == null || where == null ? "NO OUTLINE" : g[1] == 1 ? "clear" : "red"));

					if (item.equals("locomotive") && (q == 3 || q == -2)) {
						shot("engine-from-" + side + "-aimed-" + (q * from > 0 ? "near" : "far"));
					}
				}

				say("engine: %s in hand, one stands %s of the track; across it, from the far edge (minus) to the near one (plus):%s", item, side, out);
			}
		}

		for (String item : List.of("locomotive", "cargo-wagon")) {
			command("clear @a");
			give(1, item, 5);
			slot(1);
			stand(x(13), this.y, z(48));
			look(new Vec3(x(13), this.y + 0.35, z(44.6)));
			shot("tracks-" + item + "-before");
			this.input.pressKey(k -> k.keyUse);
			this.context.waitTicks(10);
			escape();
			shot("tracks-" + item + "-built");
			carriage(item);
		}
	}

	/** 52: something on the track before one: what one reads, whether one walks through it, whether the left button takes it away. */
	private void carriage(String what) {
		slot(8);
		walk();
		stand(x(13), this.y, z(49.5));
		look(new Vec3(x(13), this.y + 2, z(45)));
		this.context.waitTicks(5);
		say("tracks: pointing at the %s one reads: %s", what, pointed());
		this.input.lookAt(180, 0);
		this.input.holdKeyFor(k -> k.keyUp, 50);
		double[] now = client(mc -> new double[] {mc.player.getX() / 2 - this.ox, mc.player.getZ() / 2 - this.oz});
		shot("tracks-" + what + "-walked-at");
		say("tracks: walking 2.5 s at the %s from %.1f tiles before the middle of the track one ends %+.2f from it (minus: beyond it)", what, 4.5, now[1] - 45);
		// In survival, with something in the wagon: the thing itself and what was in it have to come into the bag.
		command("clear @a");
		command("gamemode survival @a");
		this.context.waitTicks(4);

		String goods = what.equals("cargo-wagon") ? "iron-plate" : "coal";

		if (!pointed().equals("nothing") || what.equals("cargo-wagon")) {
			give(0, goods, 50);
			this.context.waitTicks(4);

			if (clicks(13, 45, 13, 48.5)) {
				double[] from = mine(goods);

				if (from != null) {
					point(from);
					shiftClick();
					this.context.waitTicks(6);
				}

				shot("tracks-" + what + "-filled");
				say("tracks: of 50 %s %d went into the %s", goods, 50 - has(goods), what);
				escape();
			}
		}

		slot(8);
		stand(x(13), this.y, z(48.5));
		look(new Vec3(x(13), this.y + 2, z(45)));
		this.context.waitTicks(5);
		say("tracks: in the bag before taking the %s away: %s", what, bag());
		this.input.holdKey(k -> k.keyAttack);
		rest(5);
		this.input.releaseKey(k -> k.keyAttack);
		this.context.waitTicks(4);
		shot("tracks-" + what + "-after-5s-of-the-left-button");
		say("tracks: after 5 s of the left button one points at: %s; in the bag after it: %s", pointed(), bag());
		command("gamemode creative @a");
		this.context.waitTicks(4);
	}

	private String bag() {
		return client(mc -> {
			Map<String, Integer> all = new LinkedHashMap<>();
			IntStream.range(0, 36).mapToObj(mc.player.getInventory()::getItem).filter(s -> !s.isEmpty()).forEach(s -> all.merge(called(s), s.getCount(), Integer::sum));
			return all.toString();
		});
	}

	private String pointed() {
		return client(mc -> Interaction.target() == null ? "nothing" : ThroughputClient.any().entity(Interaction.target().entity().proto()).name());
	}

	private String lie(int tx, int tz) {
		StringBuilder out = new StringBuilder();

		for (ChunkData.Entity e : near(this.ox + tx, this.oz + tz, 1, e -> SimHost.active().protos().entity(e.proto()).name().contains("rail"))) {
			double dx = e.x() / 256.0 - this.ox - tx - 1;
			double dz = e.z() / 256.0 - this.oz - tz - 1;

			if (Math.abs(dx) < 3.5 && Math.abs(dz) < 6) {
				out.append(String.format(Locale.ROOT, " (%+.1f %+.1f dir %d)", dx, dz, e.dir()));
			}
		}

		return out.isEmpty() ? " no rails" : out.toString();
	}

	private long rails(int tx, int tz) {
		return host(s -> {
			int surface = Surfaces.in(player(s).level()).stream().filter(h -> h.y() == this.y).findFirst().orElseThrow().surface();
			long n = 0;

			for (int cz = (this.oz + tz >> 5) - 1; cz <= (this.oz + tz >> 5) + 1; cz++) {
				for (int cx = (this.ox + tx >> 5) - 1; cx <= (this.ox + tx >> 5) + 1; cx++) {
					n += Stream.of(SimHost.active().read(surface, cx, cz).data().entities).filter(e -> SimHost.active().protos().entity(e.proto()).name().contains("rail")
							&& Math.abs(e.x() / 256.0 - this.ox - tx - 1) < 3 && Math.abs(e.z() / 256.0 - this.oz - tz - 1) < 3).count();
				}
			}

			return n;
		});
	}

	/** 29: both corners of every kind of belt, from above and from low down on both sides. */
	/**
	 * A small factory that runs by itself, as one builds it first: plates from a chest over a belt, gears, science packs, into a laboratory. By hand,
	 * piece by piece; then one stands before it and watches, by day and when the sun is gone.
	 */
	private void workshop() {
		own();
		command("clear @a");
		walk();
		int ox0 = this.ox;
		int oz0 = this.oz;
		this.ox += 8;
		this.oz += 24;
		long from = System.nanoTime();

		try {
			String[] bar = {"iron-chest", "inserter", "transport-belt", "assembling-machine-1", "medium-electric-pole", "solar-panel", "lab"};

			for (int i = 0; i < bar.length; i++) {
				give(i, bar[i], 50);
			}

			command("give @a throughput:item[throughput:sim_item=\"iron-plate\"] 200");
			command("give @a throughput:item[throughput:sim_item=\"copper-plate\"] 100");
			this.context.waitTicks(6);
			builds("iron-chest", 0, 0, 0.5, 0.5, 0.5, 4.2, -1);
			// An arm is said to face the side it takes from.
			builds("inserter", 1, 0, 1.5, 0.5, 1.5, 4.2, 12);
			slot(2);
			stand(x(6), this.y, z(5));
			look(new Vec3(x(2.5), this.y, z(0.5)));
			turnTo(4);
			shot("workshop-01-belt-shape");
			this.input.holdKey(o -> o.keyUse);

			for (double at = 2.5; at <= 9.5; at += 0.5) {
				float[] turn = aim(new Vec3(x(at), this.y, z(0.5)));
				this.input.lookAt(turn[0], turn[1]);
				this.context.waitTicks(2);
			}

			this.input.releaseKey(o -> o.keyUse);
			this.context.waitTicks(8);
			say("workshop: belts from 2 to 9 in one sweep: %s", IntStream.rangeClosed(2, 9).mapToObj(i -> stands(i, 0) ? "" + standing(i, 0) : "none").toList());

			for (int i = 2; i <= 9; i++) {
				if (!stands(i, 0)) {
					builds("transport-belt", i, 0, i + 0.5, 0.5, i + 0.5, 4.2, 4);
				}
			}

			builds("inserter", 10, 0, 10.5, 0.5, 10.5, 4.2, 12);
			builds("inserter", 14, 0, 14.5, 0.5, 14.5, 4.2, 12);
			builds("inserter", 18, 0, 18.5, 0.5, 18.5, 4.2, 12);
			builds("assembling-machine-1", 11, -1, 12.5, 0.5, 12.5, 5, -1);
			builds("assembling-machine-1", 15, -1, 16.5, 0.5, 16.5, 5, -1);
			builds("lab", 19, -1, 20.5, 0.5, 20.5, 5, -1);
			builds("iron-chest", 16, -3, 16.5, -2.5, 16.5, -6.5, -1);
			builds("inserter", 16, -2, 16.5, -1.5, 13.6, -3.2, 0);
			stand(x(10), this.y, z(9));
			look(new Vec3(x(10), this.y + 1, z(1)));
			shot("workshop-02-without-power");

			for (int i : new int[] {2, 8, 14, 19}) {
				builds("medium-electric-pole", i, 3, i + 0.5, 3.5, i + 0.5, 7, -1);
			}

			for (int i = 0; i < 8; i++) {
				builds("solar-panel", i * 3, 5, i * 3 + 1.5, 6.5, i * 3 + 1.5, 11, -1);
			}

			say("workshop: all built %.0f s after the beginning", (System.nanoTime() - from) / 1e9);
			fills("iron-plate", 0.5, 0.5, 0.5, 3.4, "chest");
			fills("copper-plate", 16.5, -2.5, 16.5, -5.4, "chest");
			chooses("gear", "Iron gear wheel", 12.5, 0.5, 12.5, 4.6);
			chooses("automation", "Automation science pack", 16.5, 0.5, 16.5, 4.6);
			say("workshop: set to work %.0f s after the beginning", (System.nanoTime() - from) / 1e9);
			slot(8);
			watches("day", 6);
			// Every arm and machine from near by, with what is written over it.
			double[][] near = {{1.5, 0.5}, {6, 0.5}, {10.5, 0.5}, {12.5, 0.5}, {14.5, 0.5}, {16.5, -1.5}, {16.5, 0.5}, {18.5, 0.5}, {20.5, 0.5}};

			for (int i = 0; i < near.length; i++) {
				boolean north = near[i][1] < 0;
				stand(x(near[i][0] - (north ? 2.6 : 0)), this.y, z(near[i][1] + (north ? -1.2 : 3.3)));
				look(new Vec3(x(near[i][0]), this.y + 1, z(near[i][1])));
				this.context.waitTicks(6);
				shot("workshop-04-near-" + i);
			}

			command("time set midnight");
			rest(20);
			watches("night", 2);
			command("time set noon");
		} finally {
			this.ox = ox0;
			this.oz = oz0;
		}
	}

	/** Opens what one looks at there, and sends all one has of something into it with Shift. */
	private void fills(String item, double mx, double mz, double sx, double sz, String what) {
		if (!clicks(mx, mz, sx, sz)) {
			return;
		}

		int before = has(item);
		double[] from = mine(item);

		while (from != null) {
			point(from);
			shiftClick();
			this.context.waitTicks(4);
			double[] next = mine(item);
			from = next != null && Arrays.equals(next, from) ? null : next;
		}

		shot("workshop-03-" + item);
		say("workshop: %d of %d %s went into the %s", before - has(item), before, item, what);
		escape();
	}

	private boolean clicks(double mx, double mz, double sx, double sz) {
		slot(8);
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(mx), this.y + 0.6, z(mz)));
		this.input.pressKey(o -> o.keyUse);

		for (int i = 0; i < 40 && !client(mc -> mc.gui.screen() instanceof SimScreen); i++) {
			this.context.waitTick();
		}

		this.context.waitTicks(4);

		if (!client(mc -> mc.gui.screen() instanceof SimScreen)) {
			say("workshop: nothing opened at %.1f %.1f: %s", mx, mz, told());
			return false;
		}

		return true;
	}

	/** Chooses what a new machine shall make, as one does it: its menu, the empty field, some letters, the picture. */
	private void chooses(String letters, String name, double mx, double mz, double sx, double sz) {
		if (!clicks(mx, mz, sx, sz)) {
			return;
		}

		shot("workshop-03-" + letters + "-1-menu");
		double[] at = client(mc -> ((SimScreen) mc.gui.screen()).buttonCentre("Choose a recipe"));

		if (at == null) {
			say("workshop: there is nothing called \"Choose a recipe\" in %s", told());
			escape();
			return;
		}

		point(at);
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(5);
		shot("workshop-03-" + letters + "-2-list");
		this.input.typeChars(letters);
		this.context.waitTicks(5);
		shot("workshop-03-" + letters + "-3-typed");
		double[] there = client(mc -> mc.gui.screen() instanceof SimScreen s ? s.buttonCentre(name) : null);

		if (there == null) {
			say("workshop: \"%s\" is not among what \"%s\" finds", name, letters);
		} else {
			point(there);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(8);
			shot("workshop-03-" + letters + "-4-chosen");
		}

		escape();
		int id = id((int) Math.floor(mx), (int) Math.floor(mz));
		say("workshop: the machine at %.1f %.1f now makes %s", mx, mz, this.<String>host(s -> {
			int recipe = SimHost.active().entity(id).recipe();
			return recipe < 0 ? "nothing" : SimHost.active().protos().recipes.get(recipe).name();
		}));
	}

	private void watches(String when, int times) {
		for (int i = 0; i < times; i++) {
			stand(x(10), this.y, z(10));
			look(new Vec3(x(10), this.y + 1, z(1)));
			rest(10);
			say("workshop, %s %d: plates left %d; gear machine %d plates %d gears; science machine %d gears %d copper %d packs; lab %d packs; what they say: %s, %s, %s; speed %d%%", when, i,
					inside(0, 0, "iron-plate"), inside(12, 0, "iron-plate"), inside(12, 0, "iron-gear-wheel"), inside(16, 0, "iron-gear-wheel"), inside(16, 0, "copper-plate"),
					inside(16, 0, "automation-science-pack"), inside(20, 0, "automation-science-pack"), status(12, 0), status(16, 0), status(20, 0), speed(12, 0));
			shot("workshop-05-" + when + "-" + i);
		}
	}

	private void corners() {
		int row = 0;

		for (String kind : List.of("transport-belt", "fast-transport-belt", "express-transport-belt", "turbo-transport-belt")) {
			int z0 = 54;
			int column = 2 + row * 14;
			row++;

			for (boolean right : new boolean[] {true, false}) {
				int x0 = right ? column : column + 10;
				// Scenery is set in the player's name, so it has to be within their reach.
				walk();
				stand(x(x0 + 0.5), this.y, z(z0 + 5.5));
				this.context.waitTicks(3);

				for (int i = 3; i > 0; i--) {
					scenery(kind, x0, z0 + i, 0);
				}

				for (int i = 0; i < 4; i++) {
					scenery(kind, right ? x0 + i : x0 - i, z0, right ? 4 : 12);
				}

				say("corners: %s, %s: the bend %s", kind, right ? "right" : "left", stands(x0, z0) ? "lies there" : "is NOT there");
				String name = "corners-" + kind.replace("-transport-belt", "").replace("transport-belt", "plain") + (right ? "-right" : "-left");
				double side = right ? 1 : -1;
				fly();
				hang(x(x0 + 0.5), this.y + 3.4, z(z0 + 1.6));
				look(new Vec3(x(x0 + 0.5), this.y, z(z0 + 0.45)));
				shot(name + "-above");
				hang(x(x0 + 0.5 - side * 1.3), this.y + 0.9, z(z0 - 0.8));
				look(new Vec3(x(x0 + 0.5), this.y + 0.2, z(z0 + 0.5)));
				shot(name + "-outside");
				hang(x(x0 + 0.5 + side * 1.6), this.y + 1, z(z0 + 2.1));
				look(new Vec3(x(x0 + 0.5), this.y + 0.2, z(z0 + 0.5)));
				shot(name + "-inside");
			}
		}

		walk();
	}

	/** 54: the menu of a burner drill at work, twice a second, with what the core says of it at the same moment, and what lies where it puts things. */
	private void watchesTheBar(String name, int tx, int tz, int[][] into) {
		if (!opens(tx, tz, tx + 1, tz - 1.6)) {
			return;
		}

		ChunkData.Entity e = thing(tx, tz);
		StringBuilder out = new StringBuilder();
		long from = System.nanoTime();

		for (int i = 0; i < 20 && e != null; i++) {
			while ((System.nanoTime() - from) / 1e9 < i * 0.5) {
				this.context.waitTick();
			}

			double at = (System.nanoTime() - from) / 1e9;
			int percent = host(s -> SimHost.active().entity(e.id()).progress() * 100 / 65535);
			int there = Arrays.stream(into).mapToInt(c -> Math.max(0, inside(c[0], c[1], "iron-ore")) + Math.max(0, inside(c[0], c[1], "iron-plate"))).sum();
			out.append(String.format(Locale.ROOT, " %.1f s %d%% %d;", at, percent, there));
			shot(String.format(Locale.ROOT, "drill-bar-%s-%02d", name, i));
		}

		say("the drill's bar, %s: time, progress in the core, pieces where it puts them:%s", name, out);
		escape();
	}

	/** 54 in creative, where everything the save knows is researched: a burner drill on iron with chests at its mouth. */
	private void creativeDrill(String factory) {
		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
			s.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			s.setAllowCommands(true);
			s.setSeed("4711");
			s.setWorldType(s.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst().orElseThrow());
		}).create()) {
			this.game = g;
			this.begun = System.nanoTime();
			this.context.waitTicks(20);
			type("/throughput start " + factory);
			this.context.waitFor(mc -> SimHost.active() != null, 2400);
			rest(5);
			int[] iron = patch(Land.Ore.IRON);
			check(iron != null, "there is no iron");
			command(String.format(Locale.ROOT, "teleport @a %.1f %d %.1f", Scale.blocks(iron[0]), Surfaces.PART_Y, Scale.blocks(iron[1])));
			this.context.waitTicks(60);
			int[] at = rich(iron, 2);
			check(at != null, "no place for a drill");
			this.ox = at[0];
			this.oz = at[1];
			this.y = Surfaces.PART_Y;
			walk();
			give(0, "burner-mining-drill", 1);
			give(1, "iron-chest", 5);
			give(2, "coal", 50);
			this.context.waitTicks(4);
			builds("burner-mining-drill", 0, 0, 1, 1, 1, -1.6, 8);
			builds("iron-chest", 0, 2, 0.5, 2.5, 0.5, 5, -1);
			builds("iron-chest", 1, 2, 1.5, 2.5, 1.5, 5, -1);
			slot(8);

			if (opens(0, 0, 1, -1.6)) {
				portion("coal", Layout.ROLE_FUEL, 5);
				escape();
			}

			rest(2);
			watchesTheBar("creative", 0, 0, new int[][] {{0, 2}, {1, 2}});
			int before = inside(0, 2, "iron-ore") + inside(1, 2, "iron-ore");
			long from = System.nanoTime();
			rest(60);
			say("creative: %d ore in %.1f s, %d before", inside(0, 2, "iron-ore") + inside(1, 2, "iron-ore") - before, (System.nanoTime() - from) / 1e9, before);
			stand(x(4), this.y, z(5));
			look(new Vec3(x(1), this.y + 1, z(1)));
			shot("drill-creative-from-outside");
		}
	}

	// ---- what version 35 brings: seen before one builds, gathering, the big map, a world of the fourth demo ----

	/** The thing in hand over a place, as one sees it from {@code sx, sz}: a picture, and what the outline is. */
	private void before(String name, double mx, double mz, double sx, double sz) {
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(mx), this.y, z(mz)));
		this.context.waitTicks(4);
		int[] g = ghost();
		double[] at = place();
		say("before %s: %s", name, g == null || at == null ? "NO OUTLINE" : String.format(Locale.ROOT, "%s at %.1f %.1f, dir %d", g[1] == 1 ? "clear" : "red", at[0], at[1], g[0]));
		shot("before-" + name);
	}

	/** 33, 36, 37, 39, 40, 42, 44: everything one is shown before one clicks, by day and by night. */
	private void previews() {
		command("clear @a");
		walk();
		// A chest and a belt two tiles apart, the arm goes between.
		stand(x(12), this.y, z(12));
		scenery("iron-chest", 10, 10, 0);

		for (int i = 0; i < 6; i++) {
			scenery("transport-belt", 12, 7 + i, 8);
		}

		for (String arm : List.of("burner-inserter", "inserter", "long-handed-inserter", "bulk-inserter")) {
			give(0, arm, 50);
			slot(0);
			before(arm + "-0", 11.5, 10.5, 11.5, 14);

			for (int turn = 1; turn < 4; turn++) {
				this.input.pressKey(Interaction.ROTATE);
				this.context.waitTicks(3);
				before(arm + "-" + turn, 11.5, 10.5, 11.5, 14);
			}

			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
		}

		// Set it, and then only point at it: with an empty hand, and with something else in it.
		give(0, "inserter", 50);
		slot(0);
		stand(x(11.5), this.y, z(14));
		look(new Vec3(x(11.5), this.y, z(10.5)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(10);
		shot("standing-arm-0-just-built");
		slot(8);

		for (double[] from : new double[][] {{11.5, 14}, {11.5, 7}, {15, 12.5}, {8, 8.5}}) {
			stand(x(from[0]), this.y, z(from[1]));
			look(new Vec3(x(11.5), this.y + 0.5, z(10.5)));
			shot(String.format(Locale.ROOT, "standing-arm-from-%.0f-%.0f", from[0], from[1]));
		}

		// Tunnels: the entry, and then the other end further and further off.
		for (String[] kind : new String[][] {{"underground-belt", "20"}, {"express-underground-belt", "26"}, {"pipe-to-ground", "32"}}) {
			int tx = Integer.parseInt(kind[1]);
			give(0, kind[0], 50);
			slot(0);
			stand(x(tx + 0.5), this.y, z(24));
			look(new Vec3(x(tx + 0.5), this.y, z(20.5)));
			turnTo(0);
			before(kind[0] + "-entry", tx + 0.5, 20.5, tx + 0.5, 24);
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(8);
			StringBuilder out = new StringBuilder();

			for (int far = 1; far <= 11; far++) {
				stand(x(tx + 2.5), this.y, z(20.5 - far + 2));
				look(new Vec3(x(tx + 0.5), this.y, z(20.5 - far)));
				this.context.waitTicks(3);
				int[] g = ghost();
				out.append(String.format(Locale.ROOT, " %d %s;", far, g == null ? "NO OUTLINE" : (g[1] == 1 ? "clear" : "red") + " dir " + g[0]));

				if (far == 2 || far == 4 || far == 5 || far == 6 || far == 10 || far == 11) {
					shot("before-" + kind[0] + "-exit-" + far);
				}
			}

			say("tunnels, %s: the other end so many tiles on:%s", kind[0], out);
			// From behind the entry, looking along, as one lays it.
			before(kind[0] + "-along", tx + 0.5, 16.5, tx + 0.9, 22.4);
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(8);
			shot("after-" + kind[0] + "-along");
			slot(8);
			look(new Vec3(x(tx + 0.5), this.y + 0.3, z(20.5)));
			shot("standing-" + kind[0]);
		}

		// Poles near machines, and machines near poles.
		scenery("assembling-machine-1", 40, 10, 0);
		scenery("assembling-machine-1", 46, 10, 0);

		for (String[] pole : new String[][] {{"small-electric-pole", "44.5"}, {"medium-electric-pole", "44.5"}, {"big-electric-pole", "44"}, {"substation", "44"}}) {
			give(0, pole[0], 50);
			slot(0);
			before(pole[0], Double.parseDouble(pole[1]), 14.5, 44.5, 19);
		}

		give(0, "medium-electric-pole", 50);
		slot(0);
		stand(x(44.5), this.y, z(18));
		look(new Vec3(x(44.5), this.y, z(14.5)));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(8);

		for (String thing : List.of("assembling-machine-1", "inserter", "iron-chest", "small-electric-pole")) {
			give(0, thing, 50);
			slot(0);
			before("near-a-pole-" + thing, 48.5, 15.5, 47.5, 20);
		}

		// Big things: is anything of the world left to be seen?
		for (String thing : List.of("oil-refinery", "rocket-silo", "roboport", "steam-engine", "nuclear-reactor")) {
			give(0, thing, 10);
			slot(0);
			before(thing, 30, 40, 30, 46.5);
		}

		// How far one reaches, and what one sees there.
		for (String mode : List.of("creative", "survival")) {
			command("gamemode " + mode + " @a");
			walk();
			give(0, "iron-chest", 50);
			slot(0);
			stand(x(10.5), this.y, z(60));
			double last = 0;

			for (double far = 3; far <= 12; far += 0.5) {
				look(new Vec3(x(10.5), this.y, z(60 - far)));
				int[] g = ghost();
				last = g != null && g[1] == 1 ? far : last;

				if (far == 6) {
					shot("before-far-" + mode + "-6");
				}
			}

			say("reach in %s: a chest can be set %.1f tiles from where one stands", mode, last);
		}

		command("gamemode creative @a");
		slot(8);

		for (String when : List.of("noon", "midnight")) {
			command("time set " + when);
			this.context.waitTicks(20);

			for (Object[] o : new Object[][] {{"machine", 41.5, 13.0, 41.5, 16.5, 1.0}, {"chest", 10.5, 10.9, 10.5, 13.0, 0.5}, {"belt", 12.5, 9.5, 14.5, 11.0, 0.2}, {"pole", 44.5, 14.5, 45.5, 17.0, 1.5}}) {
				stand(x((double) o[3]), this.y, z((double) o[4]));
				look(new Vec3(x((double) o[1]), this.y + (double) o[5], z((double) o[2])));
				shot("frame-" + when + "-" + o[0]);
			}
		}

		command("time set noon");
	}

	/** 38: F, as the owner has it: a tap picks, held down it gathers, beside the belt, on it, walking, with a full bag, in creative too. */
	private void gathering() {
		bind(o -> o.keySwapOffhand, InputConstants.KEY_G);
		bind(o -> o.keyPickItem, InputConstants.KEY_F);
		command("clear @a");
		command("gamemode survival @a");
		walk();
		stand(x(6), this.y, z(63));
		check(scenery("iron-chest", 4, 60, 0) && scenery("burner-inserter", 5, 60, 12), "a chest and an arm");

		for (int i = 0; i < 30; i++) {
			if (i == 12 || i == 22) {
				stand(x(6 + i), this.y, z(63));
			}

			scenery("express-transport-belt", 6 + i, 60, 4);
		}

		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			ServerLevel l = player(s).level();
			h.tell(Action.putStack(h.at(l, new BlockPos(Scale.block(this.ox + 5), this.y, Scale.block(this.oz + 60))).id(), Layout.ROLE_FUEL, Layout.ANY_SLOT, h.protos().itemId("coal"), h.protos().baseQuality, 20));
			h.tell(Action.putStack(h.at(l, new BlockPos(Scale.block(this.ox + 4), this.y, Scale.block(this.oz + 60))).id(), Layout.ROLE_MAIN, Layout.ANY_SLOT, h.protos().itemId("iron-plate"), h.protos().baseQuality, 100));
			h.tell(Action.putStack(h.at(l, new BlockPos(Scale.block(this.ox + 4), this.y, Scale.block(this.oz + 60))).id(), Layout.ROLE_MAIN, Layout.ANY_SLOT, h.protos().itemId("iron-plate"), h.protos().baseQuality, 100));
		});
		rest(25);
		slot(8);
		stand(x(30), this.y, z(62));
		look(new Vec3(x(30.5), this.y + 0.3, z(60.5)));
		shot("gather-0-belt");
		int had = has("iron-plate");
		this.input.pressKey(o -> o.keyPickItem);
		this.context.waitTicks(6);
		say("gathering: a tap of F at a belt in survival without belts in the bag: in hand %s, %d plates more", inHand(), has("iron-plate") - had);

		// Beside the belt, held for one second and for three.
		for (double[] at : new double[][] {{62, 1}, {62, 3}, {61.6, 1}, {63, 1}, {60.5, 1}}) {
			stand(x(30), at[0] < 61 ? this.y + 0.5 : this.y, z(at[0]));
			look(new Vec3(x(30.5), this.y + 0.3, z(at[0] < 61 ? 59.5 : 60.5)));
			had = has("iron-plate");
			this.input.holdKey(o -> o.keyPickItem);
			rest(at[1]);
			this.input.releaseKey(o -> o.keyPickItem);
			this.context.waitTicks(4);
			say("gathering: %.1f tiles from the middle of the belt, F for %.0f s: %d plates; in hand %s", at[0] - 60.5, at[1], has("iron-plate") - had, inHand());
			rest(3);
		}

		shot("gather-1-after");
		// Walking along on the belt against its way, and with it.
		for (int yaw : new int[] {90, -90}) {
			stand(x(yaw == 90 ? 34 : 8), this.y + 0.5, z(60.5));
			this.input.lookAt(yaw, 25);
			this.context.waitTicks(4);
			had = has("iron-plate");
			this.input.holdKey(o -> o.keyPickItem);
			this.input.holdKey(o -> o.keyUp);
			rest(1.5);
			shot("gather-2-walking-" + (yaw == 90 ? "against" : "with"));
			rest(1.5);
			this.input.releaseKey(o -> o.keyUp);
			this.input.releaseKey(o -> o.keyPickItem);
			this.context.waitTicks(4);
			say("gathering: walking %s the belt for 3 s: %d plates", yaw == 90 ? "against" : "with", has("iron-plate") - had);
			shot("gather-3-walked-" + (yaw == 90 ? "against" : "with"));
			rest(8);
		}

		// Thrown away and gathered again.
		give(0, "copper-plate", 20);
		slot(0);
		stand(x(20), this.y, z(66));
		this.input.lookAt(180, 40);

		for (int i = 0; i < 5; i++) {
			this.input.pressKey(o -> o.keyDrop);
			this.context.waitTicks(3);
		}

		this.context.waitTicks(50);
		shot("gather-4-thrown");
		int left = has("copper-plate");
		stand(x(20), this.y, z(64.3));
		this.input.holdKey(o -> o.keyPickItem);
		rest(1.5);
		this.input.releaseKey(o -> o.keyPickItem);
		say("gathering: %d in hand after throwing 5, %d after F", left, has("copper-plate"));

		// Something in hand while one gathers: is it still there, and is anything built or picked?
		give(0, "stone-furnace", 5);
		slot(0);
		stand(x(30), this.y, z(62));
		look(new Vec3(x(30.5), this.y + 0.3, z(60.5)));
		had = has("iron-plate");
		this.input.holdKey(o -> o.keyPickItem);
		rest(1.5);
		shot("gather-5-with-a-furnace-in-hand");
		this.input.releaseKey(o -> o.keyPickItem);
		this.context.waitTicks(4);
		say("gathering: with a furnace in hand: %d plates, in hand %s", has("iron-plate") - had, inHand());

		// A bag without room.
		for (int i = 0; i < 36; i++) {
			command("item replace entity @a container." + i + " with minecraft:dirt 64");
		}

		this.context.waitTicks(5);
		this.input.holdKey(o -> o.keyPickItem);
		rest(1.2);
		shot("gather-6-full-bag");
		this.input.releaseKey(o -> o.keyPickItem);
		// And one that is full but for the plates themselves.
		command("clear @a minecraft:dirt 64");
		this.context.waitTicks(5);
		give(4, "iron-plate", 60);
		this.context.waitTicks(5);
		had = has("iron-plate");
		this.input.holdKey(o -> o.keyPickItem);
		rest(1.5);
		shot("gather-7-all-but-full");
		this.input.releaseKey(o -> o.keyPickItem);
		say("gathering: with every place taken but 60 plates in one: %d plates more", has("iron-plate") - had);

		// In creative.
		command("clear @a");
		command("gamemode creative @a");
		walk();
		slot(8);
		stand(x(30), this.y, z(62));
		look(new Vec3(x(30.5), this.y + 0.3, z(60.5)));
		this.input.pressKey(o -> o.keyPickItem);
		this.context.waitTicks(6);
		say("gathering: a tap of F at a belt in creative: in hand %s, %d plates", inHand(), has("iron-plate"));
		this.input.holdKey(o -> o.keyPickItem);
		rest(1.5);
		this.input.releaseKey(o -> o.keyPickItem);
		this.context.waitTicks(4);
		say("gathering: F held in creative: in hand %s, %d plates", inHand(), has("iron-plate"));
		shot("gather-8-creative");
		// How long may a tap be? People press a key for 0.05 to 0.3 s.
		StringBuilder taps = new StringBuilder();

		for (int ticks : new int[] {1, 2, 3, 4, 5, 6, 8}) {
			command("clear @a");
			slot(8);
			stand(x(4.5), this.y, z(63));
			look(new Vec3(x(4.5), this.y + 0.6, z(60.9)));
			this.input.holdKeyFor(o -> o.keyPickItem, ticks);
			this.context.waitTicks(8);
			taps.append(String.format(Locale.ROOT, " %d ticks (%.2f s): %s;", ticks, ticks / 20.0, inHand()));
		}

		say("gathering: F pressed so long at a chest in creative gives:%s", taps);
	}

	/** What the hand, the words by the crosshair and the wire say. */
	private String wire() {
		return client(mc -> (Wiring.kind() == null ? "no wire in hand" : Wiring.kind() + " in hand") + ", " + (Wiring.from() == null ? "not begun" : "begun") + ", a click would: " + Wiring.deed()
				+ (Wiring.said() == null ? "" : " \"" + Wiring.said().getString() + "\""));
	}

	private void wireAt(String name, double mx, double up, double mz, double sx, double sz, boolean click) {
		stand(x(sx), this.y, z(sz));
		look(new Vec3(x(mx), this.y + up, z(mz)));
		this.context.waitTicks(3);
		String before = wire();

		if (click) {
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTicks(8);
		}

		say("wires, %s: %s%s", name, before, click ? " | after the click: " + wire() + "; " + told() : "");
		shot("wires-" + name);
		escape();
	}

	/** 49, 50: wires by hand. First only the key J, as somebody who has been told nothing else; then what one tries next. */
	private void wiresByHand() {
		command("clear @a");
		walk();
		stand(x(10), this.y, z(16));

		for (int i = 0; i < 3; i++) {
			scenery("medium-electric-pole", 8 + 5 * i, 12, 0);
		}

		slot(8);
		stand(x(13), this.y, z(17));
		look(new Vec3(x(13.5), this.y + 1, z(12.5)));
		shot("wires-00-before");

		for (int i = 1; i <= 4; i++) {
			this.input.pressKey(Wiring.KEY);
			this.context.waitTicks(4);
			say("wires, J pressed %d times: %s", i, wire());
			shot("wires-01-J-" + i);
		}

		// Now it is copper again; twice more for green, over red.
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(4);
		wireAt("02-red-at-the-first-pole", 8.5, 1, 12.5, 9.5, 16, false);
		wireAt("03-red-begun", 8.5, 1, 12.5, 9.5, 16, true);
		wireAt("04-red-over-the-grass", 11, 0, 13.5, 11, 16, false);
		wireAt("05-red-at-the-second", 13.5, 1, 12.5, 13, 16, false);
		wireAt("06-red-laid", 13.5, 1, 12.5, 13, 16, true);
		wireAt("07-red-goes-on-to-the-third", 18.5, 1, 12.5, 18, 16, true);
		say("wires: first to second%s, second to third%s", colours(8, 12, 13, 12), colours(13, 12, 18, 12));
		// Out of it, as one tries: Escape, another slot, Q.
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(4);
		say("wires: after Escape: %s; %s", wire(), told());
		escape();
		slot(2);
		say("wires: after another slot: %s", wire());
		slot(8);
		say("wires: and back: %s", wire());
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(3);
		say("wires: J again: %s", wire());
		wireAt("08-begun-again", 8.5, 1, 12.5, 9.5, 16, true);
		this.input.pressKey(o -> o.keyDrop);
		this.context.waitTicks(3);
		say("wires: Q once: %s", wire());
		this.input.pressKey(o -> o.keyDrop);
		this.context.waitTicks(3);
		say("wires: Q twice: %s", wire());

		// Every kind of pole with copper, red and green from its neighbour, looked at from below and from ten blocks off.
		int row = 0;

		for (String pole : List.of("small-electric-pole", "medium-electric-pole", "big-electric-pole", "substation")) {
			int size = pole.startsWith("big") || pole.equals("substation") ? 2 : 1;
			int gap = pole.startsWith("big") ? 12 : pole.equals("substation") ? 10 : 6;
			int tz = 22 + 8 * row++;
			stand(x(6 + gap / 2.0), this.y, z(tz + 4));
			boolean both = scenery(pole, 6, tz, 0) & scenery(pole, 6 + gap, tz, 0);
			double m = size / 2.0;

			for (Wiring.Kind kind : List.of(Wiring.Kind.RED, Wiring.Kind.GREEN)) {
				slot(8);

				for (int i = 0; i < 4 && client(mc -> Wiring.kind()) != kind; i++) {
					this.input.pressKey(Wiring.KEY);
					this.context.waitTicks(3);
				}

				wireAt("10-" + pole + "-" + kind + "-1", 6 + m, 1, tz + m, 6 + m, tz + 3.8, true);
				wireAt("10-" + pole + "-" + kind + "-2", 6 + gap + m, 1, tz + m, 6 + gap + m, tz + 3.8, true);
				slot(7);
			}

			say("wires, %s: both stand %b, joined by%s", pole, both, colours(6, tz, 6 + gap, tz));
			slot(8);

			for (int end = 0; end < 2; end++) {
				double px = 6 + end * gap + m;
				double inward = end == 0 ? 1 : -1;
				stand(x(px + 0.8 * inward), this.y, z(tz + m + 1.4));
				look(new Vec3(x(px), this.y + (size == 2 && !pole.equals("substation") ? 14 : 6), z(tz + m)));
				shot("wires-11-" + pole + "-from-below-" + end);
			}

			stand(x(6 + gap / 2.0), this.y, z(tz + m + 5));
			look(new Vec3(x(6 + m), this.y + (pole.startsWith("big") ? 11 : 5), z(tz + m)));
			shot("wires-12-" + pole + "-ten-blocks");
			fly();
			hang(x(6 + gap / 2.0), this.y + (pole.startsWith("big") ? 13 : 6), z(tz + m + 3));
			look(new Vec3(x(6 + m), this.y + (pole.startsWith("big") ? 12 : 5.5), z(tz + m)));
			shot("wires-13-" + pole + "-at-its-height");
			walk();
		}

		// A copper cable cut by hand between two poles, and laid again.
		slot(8);

		for (int i = 0; i < 4 && client(mc -> Wiring.kind()) != Wiring.Kind.COPPER; i++) {
			this.input.pressKey(Wiring.KEY);
			this.context.waitTicks(3);
		}

		wireAt("20-copper-begun", 8.5, 1, 12.5, 9.5, 16, true);
		wireAt("21-copper-over-the-neighbour", 13.5, 1, 12.5, 13, 16, false);
		wireAt("22-copper-cut", 13.5, 1, 12.5, 13, 16, true);
		say("wires: after cutting copper: first to second%s", colours(8, 12, 13, 12));
		wireAt("23-copper-begun", 8.5, 1, 12.5, 9.5, 16, true);
		wireAt("24-copper-laid", 13.5, 1, 12.5, 13, 16, true);
		say("wires: after laying copper: first to second%s", colours(8, 12, 13, 12));
		slot(7);

		// Combinators each way round, each end; and a power switch.
		stand(x(36), this.y, z(16));
		int[] dirs = {0, 4, 8, 12};

		for (int i = 0; i < 4; i++) {
			boolean flat = (dirs[i] & 7) == 4;
			set("decider-combinator", 30 + 4 * i + (flat ? 1 : 0.5), 12 + (flat ? 0.5 : 1), dirs[i]);
		}

		scenery("power-switch", 46, 12, 0);
		scenery("medium-electric-pole", 38, 16, 0);
		slot(8);

		for (int i = 0; i < 4 && client(mc -> Wiring.kind()) != Wiring.Kind.RED; i++) {
			this.input.pressKey(Wiring.KEY);
			this.context.waitTicks(3);
		}

		for (int i = 0; i < 4; i++) {
			boolean flat = (dirs[i] & 7) == 4;
			double cx = 30 + 4 * i + (flat ? 1 : 0.5);
			double cz = 12 + (flat ? 0.5 : 1);

			for (int e = -1; e <= 1; e += 2) {
				wireAt("30-combinator-dir-" + dirs[i] + (e < 0 ? "-first-half" : "-second-half"), cx + (flat ? 0.5 * e : 0), 0.6, cz + (flat ? 0 : 0.5 * e), cx, cz + 3.4, false);
			}
		}

		wireAt("31-from-an-output", 30.5, 0.6, 12.5, 30.5, 16, true);
		wireAt("32-to-an-input", 35.5, 0.6, 12.5, 35, 16, true);
		slot(7);
		slot(8);
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(3);
		say("wires: %s", wire());

		for (int i = 0; i < 4 && client(mc -> Wiring.kind()) != Wiring.Kind.COPPER; i++) {
			this.input.pressKey(Wiring.KEY);
			this.context.waitTicks(3);
		}

		wireAt("40-switch-left", 46.4, 1, 13, 46.4, 16.5, true);
		wireAt("41-switch-left-to-a-pole", 38.5, 1, 16.5, 38.5, 19.5, true);
		wireAt("42-switch-right", 47.6, 1, 13, 47.6, 16.5, true);

		// What cannot be: too far, no machine that takes a wire, a machine that goes while one holds its end.
		slot(7);
		slot(8);
		scenery("medium-electric-pole", 50, 20, 0);
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(3);
		wireAt("50-far-begun", 8.5, 1, 12.5, 9.5, 16, true);
		wireAt("51-far-too-far", 38.5, 1, 16.5, 38.5, 19.5, false);
		wireAt("52-far-too-far-clicked", 38.5, 1, 16.5, 38.5, 19.5, true);
		stand(x(24), this.y, z(16));
		scenery("wooden-chest", 24, 12, 0);
		scenery("transport-belt", 26, 12, 0);
		scenery("pipe", 28, 12, 0);

		for (String[] o : new String[][] {{"chest", "24.5"}, {"belt", "26.5"}, {"pipe", "28.5"}}) {
			wireAt("53-at-a-" + o[0], Double.parseDouble(o[1]), 0.3, 12.5, Double.parseDouble(o[1]), 15.5, true);
		}

		slot(7);
		slot(8);
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(3);
		wireAt("54-begun-at-what-goes", 50.5, 1, 20.5, 50.5, 23.8, true);
		this.input.holdKey(o -> o.keyAttack);

		for (int i = 0; i < 100 && stands(50, 20); i++) {
			this.context.waitTick();
		}

		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(5);
		say("wires: the pole %s with the left button while its wire was in hand; %s", stands(50, 20) ? "STILL STANDS" : "went", wire());
		shot("wires-55-its-pole-is-gone");
		// With something else in the hand that J covers.
		give(1, "stone-furnace", 5);
		slot(1);
		this.input.pressKey(Wiring.KEY);
		this.context.waitTicks(4);
		stand(x(54), this.y, z(24));
		look(new Vec3(x(54), this.y, z(21)));
		shot("wires-56-wire-over-a-furnace-in-hand");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
		say("wires: J with a furnace in the slot, a click on the grass: %s, furnaces in the bag %d, a furnace stands %b", wire(), has("stone-furnace"), stands(53, 20) || stands(54, 20));
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(6);
		shot("wires-57-the-bag-meanwhile");
		escape();
		say("wires: after E and Escape: %s", wire());
	}

	private boolean mapOpen() {
		return client(mc -> mc.gui.screen() instanceof BigMap);
	}

	/** Waits until the map has drawn itself, says how long that took, and takes a picture. */
	private void mapped(String name) {
		long from = System.nanoTime();
		double at = -1;

		while (at < 0 && System.nanoTime() - from < 60e9) {
			at = client(mc -> mc.gui.screen() instanceof BigMap m && m.settled()) ? (System.nanoTime() - from) / 1e9 : -1;
			this.context.waitTick();
		}

		String told = client(mc -> mc.gui.screen() instanceof BigMap m ? m.told() + (m.says() == null ? "" : ", says \"" + m.says() + "\"") + String.format(Locale.ROOT, ", at %.0f %.0f, %.3f pixels a tile", m.view()[0], m.view()[1], m.view()[2]) : "no map");
		say("big map, %s: drawn after %.1f s; %s", name, at, told);
		shot("bigmap-" + name);
	}

	/** 6: the key M, as somebody tries it who has not read how it goes. */
	private void bigMap() {
		slot(8);
		this.input.lookAt(0, 20);
		this.input.pressKey(BigMap.KEY);
		this.context.waitTicks(2);
		shot("bigmap-00-at-once");
		check(mapOpen(), "M opens nothing");
		mapped("01-open");
		int w = client(mc -> mc.getWindow().getScreenWidth());
		int h = client(mc -> mc.getWindow().getScreenHeight());

		// Closer with the wheel, the pointer beside the middle.
		this.input.setCursorPos(w * 0.6, h * 0.45);

		for (int i = 1; i <= 6; i++) {
			this.input.scroll(1);
			this.context.waitTicks(3);

			if (i % 2 == 0) {
				mapped("02-closer-" + i);
			}
		}

		for (int i = 1; i <= 13; i++) {
			this.input.scroll(-1);
			this.context.waitTicks(3);

			if (i % 4 == 1) {
				mapped("03-further-" + i);
			}
		}

		for (int i = 0; i < 6; i++) {
			this.input.scroll(1);
			this.context.waitTicks(3);
		}

		// Dragging, and the walking keys.
		this.input.setCursorPos(w * 0.5, h * 0.5);
		this.context.waitTicks(2);
		this.input.holdMouse(InputConstants.MOUSE_BUTTON_LEFT);

		for (int i = 0; i < 10; i++) {
			this.input.moveCursor(-20, 10);
			this.context.waitTicks(1);
		}

		shot("bigmap-04-while-dragged");
		this.input.releaseMouse(InputConstants.MOUSE_BUTTON_LEFT);
		mapped("05-dragged");
		this.input.holdKey(o -> o.keyRight);
		rest(1);
		this.input.releaseKey(o -> o.keyRight);
		mapped("06-key-right");
		this.input.pressKey(o -> o.keyJump);
		this.context.waitTicks(3);
		mapped("07-back");

		// Everything round the middle, as one looks for something to point at.
		for (int i = 0; i < 4; i++) {
			this.input.scroll(1);
			this.context.waitTicks(3);
		}

		mapped("08-close");
		Set<String> found = new HashSet<>();

		for (int k = 0; k < 60; k++) {
			this.input.setCursorPos(w * (0.12 + 0.076 * (k % 12)), h * (0.2 + 0.15 * (k / 12)));
			this.context.waitTicks(6);
			List<String> told = client(mc -> mc.gui.screen() instanceof BigMap m ? m.told() : List.<String>of());

			if (!told.isEmpty() && found.add(told.getFirst()) && found.size() <= 8) {
				rest(0.5);
				say("big map, pointed at: %s", client(mc -> ((BigMap) mc.gui.screen()).told()));
				shot("bigmap-09-pointed-" + found.size());
			}
		}

		// The other worlds in the list.
		List<String> worlds = client(mc -> ((BigMap) mc.gui.screen()).worldNames());
		say("big map, the list: %s, this one is %d", worlds, client(mc -> ((BigMap) mc.gui.screen()).world()));

		for (int i = 0; i < Math.min(8, worlds.size()); i++) {
			int row = i;
			double[] at = client(mc -> ((BigMap) mc.gui.screen()).worldAt(row));
			point(at);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(3);
			mapped("10-world-" + i);
		}

		this.input.pressKey(o -> o.keyJump);
		this.context.waitTicks(3);

		// Out by each of the keys that close something.
		for (int key : new int[] {InputConstants.KEY_M, InputConstants.KEY_E, InputConstants.KEY_ESCAPE}) {
			if (!mapOpen()) {
				this.input.pressKey(BigMap.KEY);
				this.context.waitTicks(4);
			}

			this.input.pressKey(key);
			this.context.waitTicks(4);
			say("big map: key %d closes it: %b, then %s", key, !mapOpen(), told());
			escape();
		}

		// Walking on while it is open?
		double[] from = client(mc -> new double[] {mc.player.getX(), mc.player.getZ()});
		this.input.holdKey(o -> o.keyUp);
		this.context.waitTicks(10);
		this.input.pressKey(BigMap.KEY);
		rest(2);
		mapped("11-opened-while-walking");
		this.input.releaseKey(o -> o.keyUp);
		this.input.pressKey(BigMap.KEY);
		this.context.waitTicks(6);
		double[] to = client(mc -> new double[] {mc.player.getX(), mc.player.getZ()});
		say("big map: opened while walking, one stands %.1f blocks further when it is closed again", Math.hypot(to[0] - from[0], to[1] - from[1]));
		shot("bigmap-12-closed");
		window(1920, 1080, 2);
		this.input.pressKey(BigMap.KEY);
		this.context.waitTicks(4);
		mapped("13-large-window");
		escape();
		window(854, 480, 2);
		this.input.pressKey(BigMap.KEY);
		this.context.waitTicks(4);
		mapped("14-small-window");
		escape();
		window(1280, 720, 2);
	}

	/** Worlds the fourth demo left, opened out of the list by the mouse, walked in, left and opened again. {@code left} holds copies. */
	private void oldDemo(String left) {
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.heard.add((overlay ? "(above the bar) " : "") + text.getString()));

		try {
			Path saves = client(mc -> mc.getLevelSource().getBaseDir());
			copy(Path.of(left, "rules"), FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules"));
			copy(Path.of(left, "worlds"), saves);
		} catch (IOException e) {
			throw new java.io.UncheckedIOException(e);
		}

		for (int round = 0; round < 4; round++) {
			String name = round % 2 == 0 ? "flat" : "hills";
			String step = "old-" + name + "-" + (round / 2 + 1);
			this.heard.clear();
			this.context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
			this.context.waitTicks(30);
			shot(step + "-0-list");
			int row = round % 2;
			double[] at = client(mc -> {
				for (GuiEventListener c : mc.gui.screen().children()) {
					if (c instanceof WorldSelectionList l) {
						List<WorldSelectionList.WorldListEntry> all = l.children().stream().filter(e -> e instanceof WorldSelectionList.WorldListEntry).map(e -> (WorldSelectionList.WorldListEntry) e).toList();
						say("the list of worlds: %s", all.stream().map(e -> e.getLevelName() + " | " + e.getLevelSummary().getInfo().getString()).toList());
						// The one opened last is at the top, so the other is the second from the second round on.
						WorldSelectionList.WorldListEntry e = all.stream().filter(w -> w.getLevelSummary().getLevelId().equals(name)).findFirst().orElse(all.get(Math.min(row, all.size() - 1)));
						return new double[] {e.getContentX() + 120, e.getContentYMiddle()};
					}
				}

				return null;
			});
			check(at != null, "no list of worlds");
			point(at);
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(4);
			shot(step + "-1-chosen");
			long from = System.nanoTime();
			press("Play Selected World");
			this.context.waitTicks(10);

			for (int i = 0; i < 1200 && client(mc -> mc.level == null || mc.player == null || mc.gui.screen() != null); i++) {
				if (i == 100 || i == 600) {
					shot(step + "-2-waits-" + i);
					say("%s: after %d ticks one sees %s", step, i, told());
				}

				this.context.waitTick();
			}

			say("%s: one is in it %.1f s after the click; %s", step, (System.nanoTime() - from) / 1e9, told());
			MinecraftServer server = client(mc -> mc.getSingleplayerServer());
			check(server != null, "the world did not open");
			Path folder = server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize();
			TestSingleplayerContext g = new TestSingleplayerContextImpl(this.context, new TestWorldSaveImpl(this.context, folder), server);
			this.game = g;
			rest(5);
			shot(step + "-3-arrived");
			say("%s: heard %s", step, this.heard);
			say("%s: bag %s, %s", step, bag(), this.<String>host(s -> SimHost.active() == null ? "NO FACTORY" : SimHost.active().stats().entities() + " things stand"));

			for (int yaw = 0; yaw < 360; yaw += 90) {
				this.input.lookAt(yaw, 15);
				this.context.waitTicks(6);
				shot(step + "-4-look-" + yaw);
			}

			this.input.pressKey(BigMap.KEY);
			this.context.waitTicks(4);
			mapped(step);
			escape();
			this.input.pressKey(o -> o.keyInventory);
			this.context.waitTicks(6);
			shot(step + "-5-bag");
			escape();
			this.input.holdKey(o -> o.keyUp);
			rest(3);
			this.input.releaseKey(o -> o.keyUp);
			shot(step + "-6-walked");
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			this.context.waitTicks(6);
			shot(step + "-7-pause");
			escape();
			g.close();
		}
	}

	private static void copy(Path from, Path to) throws IOException {
		try (Stream<Path> all = Files.walk(from)) {
			for (Path f : all.toList()) {
				Path t = to.resolve(from.relativize(f).toString());

				if (Files.isDirectory(f)) {
					Files.createDirectories(t);
				} else {
					Files.copy(f, t, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
				}
			}
		}
	}

	// ---- tonight's combination: the bar with its rows, and the small map ----

	private void bar() {
		own();
		shot("bar-01-start");
		this.input.pressKey(Bar.ALL);
		this.context.waitTicks(8);
		shot("bar-02-rows");
		press("Shown: one row");
		shot("bar-03-two-rows-shown");
		this.input.typeChars("inserter");
		this.context.waitTicks(5);
		shot("bar-04-typed-without-a-click");
		escape();
		this.context.waitTicks(3);
		shot("bar-05-two-rows");
		this.input.pressKey(Bar.OTHER);
		this.context.waitTicks(6);
		shot("bar-06-after-x");
		state("after X");
		this.input.pressKey(Bar.OTHER);
		this.context.waitTicks(6);
		this.input.holdKey(Bar.CHOOSE);
		this.context.waitTicks(4);
		shot("bar-07-z-held");
		this.input.pressKey(InputConstants.KEY_3);
		this.context.waitTicks(4);
		this.input.releaseKey(Bar.CHOOSE);
		this.context.waitTicks(4);
		shot("bar-08-after-z-3");
		state("after Z and 3");
		this.input.holdKey(Bar.CHOOSE);
		this.context.waitTicks(2);
		this.input.pressKey(InputConstants.KEY_1);
		this.context.waitTicks(4);
		this.input.releaseKey(Bar.CHOOSE);
		this.context.waitTicks(4);
		state("after Z and 1");
		slot(8);
		this.input.pressKey(Bar.KEEP);
		this.context.waitTicks(8);
		shot("bar-09-k-on-an-empty-place");
		say("K on an empty place: %s", told());
		escape();
		slot(0);
		this.input.pressKey(Bar.KEEP);
		this.context.waitTicks(4);
		shot("bar-10-k-on-the-drill");
		this.input.pressKey(FreeMouse.KEY);
		this.context.waitTicks(5);
		shot("bar-11-mouse-freed");
		say("the mouse freed: %s", told());
		this.input.pressKey(FreeMouse.KEY);
		this.context.waitTicks(3);
		escape();
	}
}
