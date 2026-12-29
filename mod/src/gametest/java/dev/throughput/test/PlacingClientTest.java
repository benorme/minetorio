package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Random;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiConsumer;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.stream.IntStream;
import javax.imageio.ImageIO;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import net.minecraft.world.item.Items;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;

/**
 * Builds by hand as a player does, with the mouse and the keys: rows laid with the button
 * held, and an outline that is what a click does.
 */
public final class PlacingClientTest implements FabricClientGameTest {
	private static final String BELT = "yard-slatway";
	private static final String CRATE = "yard-crate";
	private static final String ARM = "yard-claw";
	private static final String WALL = "yard-stone-wall";
	private static final int NORTH = 0;
	private static final int EAST = 4;
	private static final int WEST = 12;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;
	private final AtomicInteger refused = new AtomicInteger();

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void same(String what, Object want, Object got) {
		check(want.equals(got), what + ": expected " + want + ", got " + got);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("placing-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		Path yard = Path.of("placing-yard.tps").toAbsolutePath();

		try (InputStream in = PlacingClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode survival @a");
			command("throughput open " + yard);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			Consumer<SimEvent> count = e -> this.refused.addAndGet(e instanceof SimEvent.Rejected ? 1 : 0);
			g.getServer().runOnServer(s -> SimHost.active().addListener(count));
			// One that fails does not keep the others from being tried: a run of all of it takes minutes.
			Map<String, Runnable> scenes = new LinkedHashMap<>();
			scenes.put("backwards", this::backwards);
			scenes.put("quickly", this::quickly);
			scenes.put("corner", this::corner);
			scenes.put("runsOut", this::runsOut);
			scenes.put("next", this::next);
			scenes.put("once", this::once);
			scenes.put("walls", this::walls);
			scenes.put("bright", this::bright);
			scenes.put("close", this::close);
			scenes.put("menu", this::menu);
			scenes.put("truth", this::truth);
			scenes.put("keys", this::keys);
			scenes.put("picking", this::picking);
			scenes.put("nextStack", this::nextStack);
			scenes.put("otherThing", this::otherThing);
			scenes.put("pickingWithRows", this::pickingWithRows);
			scenes.put("ontoNobody", this::ontoNobody);
			scenes.put("fades", this::fades);
			scenes.put("arms", this::arms);
			scenes.put("areas", this::areas);
			scenes.put("under", this::under);
			scenes.put("gathers", this::gathers);
			scenes.put("betterBelts", this::betterBelts);
			scenes.put("betterChest", this::betterChest);
			scenes.put("betterBench", this::betterBench);
			scenes.put("sameAgain", this::sameAgain);
			// The last one: it stays in the other world.
			scenes.put("badGround", this::badGround);
			Map<String, Throwable> failed = new LinkedHashMap<>();
			scenes.forEach((name, scene) -> {
				try {
					scene.run();
				} catch (AssertionError e) {
					Throughput.LOG.error("PLACING {} failed", name, e);
					failed.put(name, e);
					shot("failed-" + name);
					List.<Function<Options, KeyMapping>>of(o -> o.keyUse, o -> o.keyAttack, o -> o.keyDown, o -> o.keyUp, o -> o.keySprint, o -> o.keyPickItem).forEach(this.input::releaseKey);
					context.runOnClient(mc -> {
						if (mc.gui.screen() != null) {
							mc.gui.screen().onClose();
						}
					});
					command("clear @a");
					this.context.waitTicks(10);
				}
			});
			context.runOnClient(mc -> {
				// Between tests the keys are put back, but not what the game looks a pressed key up in: the next test's presses would go nowhere.
				List.of(mc.options.keySwapOffhand, mc.options.keyPickItem, mc.options.keyRepeatRecipeOrTrade).forEach(k -> k.setKey(k.getDefaultKey()));
				KeyMapping.resetMapping();
			});
			check(failed.isEmpty(), "failed: " + failed);
		}
	}

	// ---- helpers ----

	/** Stands on the ground and looks at a place on it, all in tiles. */
	private void look(double x, double z, double atX, double atZ) {
		look(x, z, atX, 0, atZ);
	}

	private void look(double x, double z, double atX, double blocksUp, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f 65 %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Scale.blocks(z),
				Scale.blocks(atX), Surfaces.PART_Y + blocksUp, Scale.blocks(atZ)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
	}

	private void hold(String item, int count) {
		command("clear @a");
		// Not given: that goes past a slot which still waits for what has run out there.
		command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"" + item + "\"] " + count);
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		this.context.waitTicks(4);
		same("in hand", count, inHand());
		same("and on the player's side", item, this.context.computeOnClient(mc -> String.valueOf(mc.player.getMainHandItem().get(Throughput.SIM_ITEM))));
	}

	private int inHand() {
		return this.game.getServer().computeOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			return p.getInventory().getItem(0).getCount();
		});
	}

	private Placing.Ghost ghost() {
		return this.context.computeOnClient(Interaction::ghost);
	}

	private static String tile(Placing.Ghost g) {
		return g == null ? "none" : (g.clear() ? "" : "not ") + (g.x() >> 8) + "," + (g.z() >> 8);
	}

	/** The line over the bar that says why something was not done. */
	static String told(Minecraft mc) {
		try {
			java.lang.reflect.Field f = mc.gui.hud.getClass().getDeclaredField("overlayMessageString");
			f.setAccessible(true);
			return f.get(mc.gui.hud) instanceof net.minecraft.network.chat.Component c ? c.getString() : "";
		} catch (ReflectiveOperationException e) {
			return e.toString();
		}
	}

	private String message() {
		return this.context.computeOnClient(PlacingClientTest::told);
	}

	/** What the core has on the tiles of a shape. */
	private String around(Placing.Ghost g) {
		StringBuilder all = new StringBuilder();

		for (int z = g.z() / 256 - 2; z <= g.z() / 256 + 2; z++) {
			for (int x = g.x() / 256 - 2; x <= g.x() / 256 + 2; x++) {
				all.append(' ').append(x).append(',').append(z).append(' ').append(name(on(x, z)));
			}
		}

		return all.toString();
	}

	/** What the core has on a tile, or null. */
	private ChunkData.Entity on(int x, int z) {
		return this.game.getServer().computeOnServer(s -> SimHost.active().at(0, x, z));
	}

	private int dir(int x, int z) {
		ChunkData.Entity e = on(x, z);
		return e == null ? -1 : e.dir();
	}

	private String name(ChunkData.Entity e) {
		return e == null ? "nothing" : this.game.getServer().computeOnServer(s -> SimHost.active().protos().entity(e.proto()).name());
	}

	/** Long enough for client, server and sim to have answered each other. */
	private void settle() {
		this.context.waitTicks(8);
	}

	/** Waits with the button down, during which nothing may open. */
	private void held(int ticks) {
		for (int i = 0; i < ticks; i++) {
			this.context.waitTick();
			check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the button held must not open anything");
		}
	}

	private void turnTo(double yaw, double pitch) {
		this.context.runOnClient(mc -> {
			mc.player.setYRot((float) yaw);
			mc.player.setXRot((float) pitch);
		});
	}

	// ---- scenes ----

	/** What nobody could do before: one belt was laid, and its menu covered the screen. */
	private void backwards() {
		hold(BELT, 40);
		look(40.5, 40.5, 40.5, 38.5);

		// A turn stays with the game, also one of the test before this one.
		for (int i = 0; i < 3 && ghost().dir() != NORTH; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		int before = this.refused.get();
		same("first, where one points", "40,38", tile(ghost()));
		this.input.holdKey(o -> o.keyUse);
		held(3);
		this.input.holdKey(o -> o.keyDown);
		held(70);
		shot("backwards");
		this.input.releaseKey(o -> o.keyDown);
		held(5);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		int last = 38;

		while (on(40, last + 1) != null) {
			last++;
		}

		int laid = last - 38 + 1;
		check(laid >= 6, "walking backwards lays a row, got " + laid);
		same("each costs one", 40 - laid, inHand());
		same("nothing was asked for twice", before, this.refused.get());

		for (int z = 38; z <= last; z++) {
			same("the way it faces at " + z, NORTH, dir(40, z));
		}

		check(on(40, 37) == null && on(39, 38) == null && on(41, 38) == null, "and nothing beside");
		same("the outline is the next one along the row", "40," + (last + 1), tile(ghost()));
	}

	/** A jerk of the mouse from one side to the other. */
	private void quickly() {
		hold(CRATE, 40);
		look(30.5, 46.5, 27.5, 43.5);
		same("first", "27,43", tile(ghost()));
		this.input.holdKey(o -> o.keyUse);
		held(2);
		// From the north-west to the north-east in three ticks.
		turnTo(180, 40);
		held(1);
		turnTo(215, 38);
		held(1);
		turnTo(225, 41);
		held(3);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		int laid = 40 - inHand();
		int found = 0;
		int neighbours = 0;

		for (int z = 38; z < 50; z++) {
			for (int x = 24; x < 37; x++) {
				if (on(x, z) != null) {
					found++;
					neighbours += (on(x + 1, z) != null ? 1 : 0) + (on(x, z + 1) != null ? 1 : 0);
				}
			}
		}

		shot("quickly");
		check(laid >= 6, "a row of crates, got " + laid);
		same("each stands where one was paid for", laid, found);
		check(neighbours >= laid - 1, "edge to edge: " + laid + " crates with " + neighbours + " shared edges");
	}

	/** Turned with the button down, the last belt becomes a corner and the line goes on from there. */
	private void corner() {
		hold(BELT, 40);
		look(50.5, 42.5, 50.5, 41.5);
		this.input.holdKey(o -> o.keyUse);
		held(2);
		look(50.5, 42.5, 50.5, 39.5);
		held(2);
		this.input.pressKey(Interaction.ROTATE);
		held(2);
		look(50.5, 42.5, 53.5, 39.5);
		held(3);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		shot("corner");
		same("the line up to it", List.of(NORTH, NORTH), List.of(dir(50, 41), dir(50, 40)));
		same("the corner and what follows", List.of(EAST, EAST, EAST, EAST), List.of(dir(50, 39), dir(51, 39), dir(52, 39), dir(53, 39)));
		same("none twice", 40 - 6, inHand());
		// As it was, for what follows.
		this.input.pressKey(Interaction.ROTATE);
		this.input.pressKey(Interaction.ROTATE);
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(2);
	}

	private void runsOut() {
		hold(CRATE, 3);
		look(60.5, 44.5, 57.5, 41.5);
		int before = this.refused.get();
		this.input.holdKey(o -> o.keyUse);
		held(2);
		look(60.5, 44.5, 63.5, 41.5);
		held(3);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		same("as many as were in hand", 0, inHand());
		check(on(57, 41) != null && on(58, 41) != null && on(59, 41) != null && on(60, 41) == null, "and no more stand");
		same("nor were asked for", before, this.refused.get());
	}

	/** One click after the other on the same spot. */
	private void next() {
		hold(BELT, 10);
		look(40.5, 60.5, 40.5, 58.5);

		for (int i = 0; i < 3; i++) {
			same("click " + i + " goes to", "40," + (58 - i), tile(ghost()));
			this.input.pressKey(o -> o.keyUse);
			this.context.waitTick();
			same("at once, before the server has answered", "40," + (57 - i), tile(ghost()));
			settle();
			same("and after", "40," + (57 - i), tile(ghost()));
			check(on(40, 58 - i) != null, "built");
			check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "no menu");
		}

		shot("next");
		same("three were laid", 7, inHand());

		// Against the side of something wide.
		hold("yard-bench-mid", 5);
		look(50.5, 62.5, 50.5, 58.5);
		this.input.pressKey(o -> o.keyUse);
		settle();
		check(on(50, 58) != null, "a bench");
		hold("yard-bench-mid", 5);
		look(50.5, 63.5, 53.5, 63.5);
		look(50.5, 63.5, 50.5, 0.4, 59.9);
		Placing.Ghost g = ghost();
		check(g != null && g.clear() && g.z() >> 8 == 61, "a wide thing goes edge to edge against another's side, not " + tile(g));
	}

	/** Of what is not laid in lines one click builds one, however often one clicks in the same place. */
	private void once() {
		for (String item : new String[] {ARM, CRATE, "yard-bench-mid"}) {
			hold(item, 5);
			double x = item.equals(ARM) ? 60.5 : item.equals(CRATE) ? 63.5 : 68.5;
			look(x, 62.5, x, 58.5);
			String first = tile(ghost());
			check(!first.equals("none"), item + ": a shape before the first click");
			int refusals = this.refused.get();
			this.input.pressKey(o -> o.keyUse);

			for (int i = 0; i < 12; i++) {
				same(item + ": no shape before what was just built, tick " + i, "none", tile(ghost()));
				this.context.waitTick();
			}

			shot("once-" + item);
			this.input.pressKey(o -> o.keyUse);
			settle();
			same(item + ": a second click builds no second one", 4, inHand());
			same(item + ": nor is it asked for", refusals, this.refused.get());

			if (this.context.computeOnClient(mc -> mc.gui.screen() != null)) {
				this.context.runOnClient(mc -> mc.gui.screen().onClose());
				this.context.waitFor(mc -> mc.gui.screen() == null);
			}

			// Another item in hand is meant for what is there, at once.
			look(x + 3, 62.5, x + 3, 61);
			check(ghost() != null, item + ": elsewhere there is a shape again");
			look(x, 62.5, x, 58.5);
			check(!tile(ghost()).equals(first), item + ": where the first one stands there is no room");
		}
	}

	/** Builds one with a click and leaves the hand empty. */
	private ChunkData.Entity built(String item, double x, double z, double fromX, double fromZ) {
		hold(item, 1);
		look(fromX, fromZ, x, z);
		Placing.Ghost g = ghost();
		check(g != null && g.clear(), item + " goes to " + tile(g));
		this.input.pressKey(o -> o.keyUse);
		settle();
		ChunkData.Entity e = on(g.x() >> 8, g.z() >> 8);
		check(e != null, item + " stands at " + tile(g));
		command("clear @a");
		this.context.waitTicks(4);
		return e;
	}

	/** The tester's fault 39: with a second machine in hand a click on the first, from close by, built that where one stood. */
	private void ontoNobody() {
		ChunkData.Entity bench = built("yard-bench-mid", -40.5, 38.5, -40.5, 43.5);
		double x = bench.x() / 256.0;
		double edge = bench.z() / 256.0 + 1.5;
		hold("yard-bench-mid", 5);
		// Where one has just built, a second click builds nothing until one has looked elsewhere.
		look(x + 8, edge + 4.5, x + 8, edge);
		check(ghost() != null && ghost().clear(), "elsewhere it can stand: " + tile(ghost()));
		look(x, edge + 0.7, x, 1, edge);
		same("against its side, where one stands oneself, nothing is offered", "none", tile(ghost()));
		this.input.pressKey(o -> o.keyUse);
		settle();
		check(this.context.computeOnClient(mc -> mc.gui.screen() != null), "so the click opens it");
		this.context.runOnClient(mc -> mc.gui.screen().onClose());
		this.context.waitFor(mc -> mc.gui.screen() == null);
		same("and builds nothing", 5, inHand());
		check(on(bench.x() >> 8, (int) edge) == null, "nothing stands where one stood");
		look(x, edge + 4.5, x, 1, edge);
		check(ghost() != null && ghost().clear(), "from further off there is room between: " + tile(ghost()));

		// Straight down before one's feet: a crate would stand in one's legs.
		hold(CRATE, 5);
		look(-30.5, 40.5, -30.5, 40.4);
		check(ghost() != null && !ghost().clear(), "no crate where one stands: " + tile(ghost()));
		this.input.pressKey(o -> o.keyUse);
		settle();
		same("a click there builds none", 5, inHand());
		check(message().contains("standing there"), "and one is told why, not: " + message());
		hold(BELT, 5);
		look(-30.5, 40.5, -30.5, 40.4);
		check(ghost() != null && ghost().clear(), "but a belt is in nobody's way");
	}

	private float presence() {
		return this.context.computeOnClient(mc -> Interaction.presence());
	}

	/** The tester's fault 42: what is in hand hides neither what one digs nor where one goes. */
	private void fades() {
		hold("yard-bench-mid", 5);
		look(-20.5, 45.5, -20.5, 42.5);
		this.context.waitTicks(30);
		same("whoever looks for a place sees all of it", 1f, presence());
		shot("shape-stands");
		this.input.holdKey(o -> o.keyAttack);
		this.context.waitTicks(4);
		same("who digs sees what is dug", 0f, presence());
		shot("shape-digs");
		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(4);
		same("nor does it come back between two blows", 0f, presence());
		this.context.waitTicks(30);
		same("but after", 1f, presence());
		this.input.holdKey(o -> o.keyDown);
		this.context.waitTicks(10);
		float walks = presence();
		check(walks > 0.2 && walks < 0.6, "faint while one walks, not " + walks);
		shot("shape-walks");
		this.input.releaseKey(o -> o.keyDown);
		hold(CRATE, 5);
		look(-20.5, 45.5, -20.5, 42.5);
		this.context.waitTicks(30);
		this.input.holdKey(o -> o.keyDown);
		this.context.waitTicks(10);
		same("something small is in nobody's way", 1f, presence());
		this.input.releaseKey(o -> o.keyDown);
		look(-20.5, 45.5, -20.5, 42.5);
		this.input.holdKey(o -> o.keySprint);
		this.input.holdKey(o -> o.keyUp);
		this.context.waitTicks(12);
		check(this.context.computeOnClient(mc -> mc.player.isSprinting()), "one runs");
		same("who runs sees where they go", 0f, presence());
		this.input.releaseKey(o -> o.keyUp);
		this.input.releaseKey(o -> o.keySprint);
	}

	/** Where an arm takes from and puts down, in hand and when one looks at one that stands. For pictures. */
	private void arms() {
		built(CRATE, -8.5, 38.5, -8.5, 41.5);
		hold(ARM, 5);
		look(-8.5, 43, -8.5, 39.5);
		shot("arm-in-hand");
		look(-5, 41, -8.5, 39.5);
		shot("arm-in-hand-side");
		command("clear @a");
		built(ARM, -8.5, 39.5, -8.5, 43);
		look(-5, 41, -8.5, 1, 39.5);
		check(this.context.computeOnClient(mc -> Interaction.target()) != null, "one looks at the arm");
		shot("arm-stands");
		hold("yard-claw-long", 5);
		look(2.5, 43, 2.5, 39.5);
		shot("arm-long-in-hand");
	}

	private int[] shown() {
		this.context.waitTicks(4);
		this.context.waitFor(mc -> Interaction.settled());
		return this.context.computeOnClient(mc -> Interaction.areas());
	}

	/** What the poles that stand supply is shown to whoever has a pole in hand or something that needs one, and to nobody else. */
	private void areas() {
		int[] none = new int[6];
		look(20.5, 44.5, 20.5, 40.5);
		check(Arrays.equals(none, shown()), "nothing with an empty hand");
		hold("yard-mast", 5);
		int before = shown()[Layout.AREA_POWER];
		ChunkData.Entity mast = built("yard-mast", 20.5, 40.5, 20.5, 44.5);
		check(Arrays.equals(none, shown()), "nor once it stands and the hand is empty");
		shot("pole-stands");
		hold("yard-mast", 5);
		look(23.5, 44.5, 23.5, 40.5);
		same("a pole of seven by seven tiles", before + 49, shown()[Layout.AREA_POWER]);
		shot("pole-in-hand");
		built("yard-mast", 23.5, 40.5, 23.5, 44.5);
		hold("yard-bench-mid", 5);
		look(26.5, 46.5, 26.5, 42.5);
		same("what two supply is counted once", before + 49 + 3 * 7, shown()[Layout.AREA_POWER]);
		shot("pole-for-a-machine");
		hold(CRATE, 5);
		check(Arrays.equals(none, shown()), "a crate needs none");
		look(20.5, 44, 20.5, 1, 40.5);
		check(mast != null, "it stands");
	}

	/** The way under the ground, for pictures; which ends belong together has a test of its own. */
	private void under() {
		hold("yard-slat-dive", 5);
		look(40.5, 27.5, 40.5, 24.5);

		for (int i = 0; i < 3 && ghost().dir() != NORTH; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		same("its other end is to be in line", NORTH, ghost().dir());
		built("yard-slat-dive", 40.5, 24.5, 40.5, 27.5);
		hold("yard-slat-dive", 5);

		for (int far = 1; far <= 6; far++) {
			look(41.8, 27 - far, 40.5, 24.5 - far);
			shot("under-" + far);
		}
	}

	private static final String PLATE = "plate-blank";

	/** Plates in the bag, and on the ground round the player. */
	private String plates() {
		return this.game.getServer().computeOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			int bag = IntStream.range(0, p.getInventory().getContainerSize()).mapToObj(p.getInventory()::getItem).filter(i -> PLATE.equals(Exchange.name(i))).mapToInt(ItemStack::getCount).sum();
			int ground = p.level().getEntitiesOfClass(ItemEntity.class, p.getBoundingBox().inflate(60)).stream().filter(e -> PLATE.equals(Exchange.name(e.getItem()))).mapToInt(e -> e.getItem().getCount()).sum();
			return bag + " in the bag, " + ground + " on the ground";
		});
	}

	/** The owner's wish 38: a tap of the key picks, and held down it gathers from belts and the ground, also while one walks; nothing is lost or doubled. */
	private void gathers() {
		int row = 60;
		// A crate, an arm that burns coal and lays on a belt what is in it, and thirty tiles of that. As robots build it: nobody asks.
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			BiConsumer<String, int[]> put = (name, at) -> h.tell(Action.build(0, IntStream.range(0, h.protos().entities.size()).filter(i -> h.protos().entity(i).name().equals(name))
					.findFirst().orElseThrow(), at[0] * 256 + 128, row * 256 + 128, at[1], h.protos().baseQuality, 255));
			put.accept("crate", new int[] {-62, NORTH});
			put.accept("claw-coal", new int[] {-61, WEST});

			for (int x = -60; x < -30; x++) {
				put.accept("slatway", new int[] {x, EAST});
			}
		});
		settle();
		check(on(-62, row) != null && on(-61, row) != null && on(-60, row) != null && on(-31, row) != null, "a crate, an arm and a row of belts");
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			h.tell(Action.putStack(h.at(0, -61, row).id(), Layout.ROLE_FUEL, Layout.ANY_SLOT, h.protos().itemId("peat-brick"), h.protos().baseQuality, 12));
			h.tell(Action.putStack(h.at(0, -62, row).id(), Layout.ROLE_MAIN, Layout.ANY_SLOT, h.protos().itemId(PLATE), h.protos().baseQuality, 40));
		});
		command("clear @a");

		// What was thrown away: within an arm's length it is gathered, the rest stays.
		look(-20.5, row + 0.5, -16.5, row + 0.5);
		String item = "execute as @a at @s run summon minecraft:item ~%s ~ ~%s {Item:{id:\"throughput:item\",count:3,components:{\"throughput:sim_item\":\"" + PLATE + "\"}},PickupDelay:0,NoGravity:1b}";
		command(String.format(Locale.ROOT, item, "1.9", "0.3"));
		command(String.format(Locale.ROOT, item, "0", "9"));
		this.context.waitTicks(10);
		same("nothing comes by itself", "0 in the bag, 6 on the ground", plates());
		this.input.holdKey(o -> o.keyPickItem);
		this.context.waitTicks(12);
		same("what lies near is gathered", "3 in the bag, 3 on the ground", plates());
		this.input.releaseKey(o -> o.keyPickItem);
		this.context.waitTicks(4);

		// To and fro along the belt with the key held down, until all has come out of the crate and off the belt, and once more.
		look(-61, row + 1.2, -50, row + 0.5);
		this.input.holdKey(o -> o.keyPickItem);
		boolean all = false;

		for (int pass = 0; pass < 30 && !all; pass++) {
			all = plates().startsWith("43");

			for (double x = -60; x < -29; x += 1.5) {
				look(x, row + 0.5, x + 5, row + 0.5);
				this.context.waitTicks(4);
				check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "nothing opens");

				if (pass == 1 && x == -45) {
					shot("gathers");
				}
			}

			Throughput.LOG.info("PLACING gathers, pass {}: {}, {} left in the crate", pass, plates(), left(-62, row));
		}

		this.input.releaseKey(o -> o.keyPickItem);
		settle();
		same("all that lay on the belts, each once", "43 in the bag, 3 on the ground", plates());
		look(-45.5, row + 3.5, -45.5, 0.2, row + 0.5);
		pick();
		same("a tap on a belt picks nothing one has not, and gathers nothing", "43 in the bag, 3 on the ground", plates());
	}

	// ---- straight over what stands there ----

	/** Puts things up as robots do: nobody asks. By the tile of the middle. */
	private void put(String name, int dir, int... at) {
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			int proto = IntStream.range(0, h.protos().entities.size()).filter(i -> h.protos().entity(i).name().equals(name)).findFirst().orElseThrow();

			for (int i = 0; i < at.length; i += 2) {
				h.tell(Action.build(0, proto, at[i] * 256 + 128, at[i + 1] * 256 + 128, dir, h.protos().baseQuality, 255));
			}
		});
		settle();
	}

	private void fill(int x, int z, int role, String item, int count) {
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			h.tell(Action.putStack(h.at(0, x, z).id(), role, Layout.ANY_SLOT, h.protos().itemId(item), h.protos().baseQuality, count));
		});
		settle();
	}

	/** How many of an item one has, wherever in the bag. */
	private int carried(String item) {
		return this.game.getServer().computeOnServer(s -> {
			int n = 0;

			for (ItemStack i : s.getPlayerList().getPlayers().getFirst().getInventory()) {
				n += item.equals(i.get(Throughput.SIM_ITEM)) ? i.getCount() : 0;
			}

			return n;
		});
	}

	private void noMenu() {
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "no menu opens");
	}

	private void north(double x, double z) {
		look(x, z, x, z - 2);

		for (int i = 0; i < 3 && ghost().dir() != NORTH; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		same("one faces north", NORTH, ghost().dir());
	}

	/** A better belt over a lesser one lies as that did, whichever way one looks, and the button held goes on along the line. */
	private void betterBelts() {
		String swift = "yard-slatway-swift";
		put("slatway", EAST, 5, 80, 6, 80, 7, 80, 8, 80, 9, 80, 10, 80);
		hold(swift, 20);
		north(7.5, 86.5);
		// At the top of the belt, half a block up: at the ground below it one would point at the side of the one before.
		look(7.5, 82.5, 5.5, 0.5, 80.5);
		Placing.Ghost g = ghost();
		check(g != null && g.clear() && g.over(), "the outline lies over the lesser one, not " + g);
		same("where, and which way", "5,80 " + EAST, tile(g) + " " + g.dir());
		shot("better-belt");
		this.input.pressKey(o -> o.keyUse);
		settle();
		noMenu();
		same("the better one lies there, the same way round", "slatway-swift " + EAST, name(on(5, 80)) + " " + dir(5, 80));
		same("one was spent, and the lesser one came into the bag", List.of(19, 1), List.of(inHand(), carried(BELT)));
		same("the next click goes on along the line", "6,80 " + EAST, tile(ghost()) + " " + ghost().dir());

		this.input.holdKey(o -> o.keyUse);
		held(2);
		aim(10.5, 80.5);
		held(4);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		shot("better-belts");

		for (int x = 5; x <= 10; x++) {
			same("at " + x, "slatway-swift " + EAST, name(on(x, 80)) + " " + dir(x, 80));
		}

		same("each paid for once, each lesser one back", List.of(14, 6), List.of(inHand(), carried(BELT)));
		check(on(5, 79) == null && on(6, 79) == null && on(11, 80) == null, "and nothing beside them");
	}

	/** A deeper crate over a small one has what lay in it. */
	private void betterChest() {
		put("crate", NORTH, 15, 80);
		fill(15, 80, Layout.ROLE_MAIN, PLATE, 40);
		hold("yard-bin", 5);
		look(15.5, 83, 15.5, 0.7, 80.9);
		Placing.Ghost g = ghost();
		check(g != null && g.clear() && g.over(), "pointed at from the side, it goes over it, not " + g);
		same("where", "15,80", tile(g));
		this.input.pressKey(o -> o.keyUse);
		settle();
		noMenu();
		same("the deeper one with what was in the other", "bin 40", name(on(15, 80)) + " " + left(15, 80));
		same("spent and got back", List.of(4, 1, 0), List.of(inHand(), carried(CRATE), carried(PLATE)));
		// The same once more is no better: from the side it goes beside it, as ever, once one has looked away from what was just built.
		look(15.5, 83, 18.5, 83);
		look(15.5, 83, 15.5, 0.7, 80.9);
		same("and the next one beside it", "15,81", tile(ghost()));
	}

	/** A quicker bench goes on with the recipe and what lies ready for it. */
	private void betterBench() {
		put("bench-mid", NORTH, 21, 80);
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			int recipe = IntStream.range(0, h.protos().recipes.size()).filter(i -> h.protos().recipes.get(i).name().equals("press-ratchet")).findFirst().orElseThrow();
			h.tell(Action.setRecipe(h.at(0, 21, 80).id(), recipe, h.protos().baseQuality));
		});
		settle();
		fill(21, 80, Layout.ROLE_INPUT, PLATE, 20);
		hold("yard-bench-quick", 2);
		look(21.5, 84.5, 21.5, 1, 81.9);
		Placing.Ghost g = ghost();
		check(g != null && g.clear() && g.over(), "over the bench, not " + g);
		this.input.pressKey(o -> o.keyUse);
		settle();
		noMenu();
		shot("better-bench");
		String now = this.game.getServer().computeOnServer(s -> {
			SimHost h = SimHost.active();
			EntityDetail d = h.entity(h.at(0, 21, 80).id());
			return h.protos().entity(d.entity().proto()).name() + " " + (d.recipe() < 0 ? "nothing" : h.protos().recipes.get(d.recipe()).name());
		});
		same("the quicker one, making the same", "bench-quick press-ratchet", now);
		same("spent and got back, and no plates", List.of(1, 1, 0), List.of(inHand(), carried("yard-bench-mid"), carried(PLATE)));
	}

	/** The same belt once more, pointed at from above, is only turned, and costs nothing. */
	private void sameAgain() {
		put("slatway", EAST, 26, 80);
		int id = on(26, 80).id();
		hold(BELT, 5);
		north(26.5, 86.5);
		look(26.5, 82.5, 26.5, 0.5, 80.5);
		Placing.Ghost g = ghost();
		check(g != null && g.clear() && g.over(), "over the belt, not " + g);
		same("the way one looks", NORTH, g.dir());
		this.input.pressKey(o -> o.keyUse);
		settle();
		noMenu();
		same("it is the one that lay there, turned", List.of(id, NORTH), List.of(on(26, 80).id(), dir(26, 80)));
		same("and none was spent", 5, inHand());
	}

	/** Pieces in what stands on a tile. */
	private int left(int x, int z) {
		return this.game.getServer().computeOnServer(s -> SimHost.active().entity(SimHost.active().at(0, x, z).id()).inventory(Layout.ROLE_MAIN).slots().stream()
				.mapToInt(EntityDetail.Slot::count).sum());
	}

	/** Without moving, to a place on the ground, in tiles. */
	private void aim(double atX, double atZ) {
		double[] eye = this.context.computeOnClient(mc -> new double[] {mc.player.getX(), mc.player.getEyeY(), mc.player.getZ()});
		double dx = Scale.blocks(atX) - eye[0];
		double dz = Scale.blocks(atZ) - eye[2];
		turnTo(Math.toDegrees(Math.atan2(-dx, dz)), Math.toDegrees(Math.atan2(eye[1] - Surfaces.PART_Y, Math.hypot(dx, dz))));
	}

	/** A belt is turned, and then walls are laid. These have no direction: they stand alike and join, whichever way the row goes and one looks. */
	private void walls() {
		hold(BELT, 3);
		look(76.5, 25.5, 76.5, 23.5);
		int before = ghost().dir();
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		same("a belt turns", before + 4 & 15, ghost().dir());
		hold(WALL, 40);
		look(83.5, 25.5, 80.5, 23.5);
		same("a wall does not", 0, ghost().dir());
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		same("nor by the key", 0, ghost().dir());
		this.input.holdKey(o -> o.keyUse);
		held(3);

		for (double x = 82; x <= 86.5; x += 1.5) {
			aim(x, 23.5);
			held(2);
		}

		this.input.releaseKey(o -> o.keyUse);
		settle();
		look(90.5, 23.5, 92.5, 20.5);
		same("nor by the way one looks", 0, ghost().dir());
		this.input.holdKey(o -> o.keyUse);
		held(3);

		for (double z = 22; z <= 26.5; z += 1.5) {
			aim(92.5, z);
			held(2);
		}

		this.input.releaseKey(o -> o.keyUse);
		settle();
		look(86.5, 28.5, 87.5, 23.5);
		shot("walls");

		for (int i = 0; i <= 6; i++) {
			// North, east, south and west are 1, 2, 4 and 8.
			wall("from west to east", 80 + i, 23, (i < 6 ? 2 : 0) | (i > 0 ? 8 : 0));
			wall("from north to south", 92, 20 + i, (i > 0 ? 1 : 0) | (i < 6 ? 4 : 0));
		}

		hold(BELT, 3);
		look(76.5, 25.5, 76.5, 23.5);
		same("and the belt is turned as it was", before + 4 & 15, ghost().dir());
	}

	private void wall(String row, int x, int z, int joined) {
		ChunkData.Entity e = on(x, z);
		String at = row + ", at " + x + "," + z;
		same(at, "stone-wall", name(e));
		same(at + " it stands as all do", 0, e.dir());
		same(at + " it joins its neighbours", joined, e.shape());
	}

	/**
	 * The shape glows blue, by day and before grass, in every start of the game: its glow lies over its texture, and not
	 * under it, as the game would have it in some starts.
	 */
	private void bright() {
		command("time set noon");
		hold(WALL, 1);
		look(70.5, 25.5, 70.5, 23.5);
		check(ghost() != null && ghost().clear(), "a shape to look at");
		int[] with = middle("bright");
		command("clear @a");
		this.context.waitTicks(4);
		int[] without = middle("bright-none");
		Throughput.LOG.info("TEST colour of the shape {} and without it {}", Arrays.toString(with), Arrays.toString(without));
		check(with[2] - without[2] >= BLUE, "bright blue before the grass: " + Arrays.toString(with) + " before " + Arrays.toString(without));
	}

	/** How much blue it adds at least, of 255: 146 as it should be, 74 with the glow drawn over it. */
	private static final int BLUE = 110;

	/** The mean red, green and blue of the plain face of what stands under the crosshair, a little above it and to the left, clear of flowers. */
	private int[] middle(String name) {
		Path file = this.context.takeScreenshot(TestScreenshotOptions.of("placing-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		BufferedImage image;

		try {
			image = ImageIO.read(file.toFile());
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		long[] sum = new long[3];
		int n = 0;
		int h = image.getHeight();

		for (int y = h * 32 / 100; y < h * 37 / 100; y++) {
			for (int x = image.getWidth() / 2 - h * 9 / 100; x < image.getWidth() / 2; x++, n++) {
				int rgb = image.getRGB(x, y);
				sum[0] += rgb >> 16 & 255;
				sum[1] += rgb >> 8 & 255;
				sum[2] += rgb & 255;
			}
		}

		return new int[] {(int) (sum[0] / n), (int) (sum[1] / n), (int) (sum[2] / n)};
	}

	/** Pointed at the ground at one's feet, something large stays in front, where one sees it; and grass in between does not matter. */
	private void close() {
		hold("yard-bench-mid", 5);
		look(30.5, 62.5, 30.5, 61.5);
		same("a wide thing, pointed at right before one's feet", "30,59", tile(ghost()));
		look(30.5, 62.5, 30.5, 58.5);
		same("and further off, just where one points", "30,58", tile(ghost()));
		hold(CRATE, 5);
		String at = "execute as @a at @s run setblock %d " + Surfaces.PART_Y + " %d minecraft:%s";
		command(String.format(Locale.ROOT, at, (int) Scale.blocks(30), (int) Scale.blocks(61), "short_grass"));
		command(String.format(Locale.ROOT, at, (int) Scale.blocks(31), (int) Scale.blocks(61), "poppy"));
		look(30.25, 62.5, 30.25, 60.2);
		same("through a tuft of grass", "30,60", tile(ghost()));
		look(31.25, 62.5, 31.25, 60.2);
		same("and through a flower", "31,60", tile(ghost()));
	}

	/** With something else in hand a machine still opens, by a fresh click, and only by one. */
	private void menu() {
		hold(BELT, 5);
		look(40.5, 60.5, 38.5, 58.5);
		this.input.pressKey(o -> o.keyUse);
		settle();
		check(on(38, 58) != null, "a belt");
		hold(CRATE, 4);
		look(40.5, 62.5, 42.5, 61.5);
		// Its top, from above: there is no room for a crate.
		look(38.5, 60.5, 38.5, 0.5, 58.5);
		same("no outline where nothing can be built", "none", tile(ghost()));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen);
		this.context.runOnClient(mc -> mc.gui.screen().onClose());
		this.context.waitFor(mc -> mc.gui.screen() == null);
		settle();
		same("the crate was not used", 4, inHand());
	}

	/** Anywhere: a clear outline is what is built, without one the machine opens, and nothing else happens. */
	private void truth() {
		Random random = new Random(11);
		String[] items = {BELT, CRATE, "yard-kiln", "yard-bench-mid", "yard-vault"};
		int built = 0;
		int opened = 0;

		for (int i = 0; i < 40; i++) {
			String item = items[random.nextInt(items.length)];
			hold(item, 9);
			double x = 2 + random.nextDouble(-4, 4);
			// From outside of what is built here, or one would look out of it.
			look(x, 37.5, x + random.nextDouble(-1.5, 1.5), random.nextDouble(0, 1.5), random.nextDouble(34.2, 35.8));
			Placing.Ghost g = ghost();
			boolean machine = this.context.computeOnClient(mc -> mc.hitResult instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK
					&& mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART));
			String what = item + " no. " + i + " at " + tile(g);
			int refusals = this.refused.get();
			this.input.pressKey(o -> o.keyUse);
			settle();
			boolean open = this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen);

			if (g != null && g.clear()) {
				ChunkData.Entity e = on(g.x() >> 8, g.z() >> 8);

				if (e == null) {
					shot("truth-nothing");
					what += " (" + (this.refused.get() - refusals) + " refused, " + inHand() + " of 9 in hand, message: " + message() + ", now at "
							+ this.context.computeOnClient(mc -> mc.player.position()) + ", shape " + tile(ghost()) + ", all " + around(g) + ")";
				}

				check(!open && e != null && e.x() == g.x() && e.z() == g.z() && e.dir() == g.dir() && e.proto() == g.proto(), what + " must stand there, not " + name(e));
				same(what + " costs one", 8, inHand());
				same(what + " was not refused", refusals, this.refused.get());
				built++;
			} else {
				same(what + ": a machine opens", machine, open);
				same(what + " costs nothing", 9, inHand());
				opened += open ? 1 : 0;
			}

			if (open) {
				this.context.runOnClient(mc -> mc.gui.screen().onClose());
				this.context.waitFor(mc -> mc.gui.screen() == null);
				settle();
			}
		}

		shot("truth");
		Throughput.LOG.info("TEST placing: {} built, {} opened of 40", built, opened);
		check(built > 10 && opened > 2, "both should have been tried: " + built + " built, " + opened + " opened");
	}

	/** What is in the hand: a thing of ours by name, else the game's, and how many. */
	private String hand() {
		return this.context.computeOnClient(mc -> {
			ItemStack s = mc.player.getMainHandItem();
			return s.isEmpty() ? "nothing" : (s.get(Throughput.SIM_ITEM) == null ? s.getItem().toString() : s.get(Throughput.SIM_ITEM)) + " x" + s.getCount();
		});
	}

	/** A bar full of other things, with the third of them in hand. */
	private void fullBar() {
		command("clear @a");
		int slot = 0;

		for (String item : new String[] {"stone", "dirt", "oak_log", "torch", "glass", "ladder", "bread", "bucket", "iron_pickaxe"}) {
			command("item replace entity @a hotbar." + slot++ + " with minecraft:" + item);
		}

		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(2));
		this.context.waitTicks(4);
	}

	/** On the key a player has put it on. */
	private void pick() {
		this.input.pressKey(o -> o.keyPickItem);
		settle();
	}

	/** Another bind on the key that turns things, as other mods and the game itself have one. */
	private boolean otherHeard() {
		return this.context.computeOnClient(mc -> {
			boolean heard = false;

			for (KeyMapping k : mc.options.keyMappings) {
				while (k != Interaction.ROTATE && k.same(Interaction.ROTATE) && k.consumeClick()) {
					heard = true;
				}
			}

			return heard;
		});
	}

	/**
	 * Keys as a player has set them: picking on F, and on the key that turns things another bind as
	 * well. A press that turned something does nothing else; any other is left to whom it is for.
	 */
	private void keys() {
		this.context.runOnClient(mc -> {
			mc.options.keySwapOffhand.setKey(InputConstants.Type.KEYBOARD.getOrCreate(InputConstants.KEY_G));
			mc.options.keyPickItem.setKey(InputConstants.Type.KEYBOARD.getOrCreate(InputConstants.KEY_F));
			// Only screens ask for this one, so that nothing takes its presses before they are counted.
			mc.options.keyRepeatRecipeOrTrade.setKey(Interaction.ROTATE.getDefaultKey());
			KeyMapping.resetMapping();
		});
		hold(BELT, 5);
		look(60.5, 42.5, 60.5, 39.5);
		int before = ghost().dir();
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		same("one press turns by a quarter", before + 4 & 15, ghost().dir());
		check(!otherHeard(), "a press that turned what is in hand does nothing else");
		command("clear @a");
		look(60.5, 42.5, 60.5, 39.5);
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		check(otherHeard(), "with nothing to turn, the press is another's");
	}

	/** The pick key, as one meets it: with a full bar, something in hand, from afar, and with and without the thing in the bag. */
	private void picking() {
		// Crates the yard came with: one from right before it, and the last of their row from beyond its end, where nothing stands between.
		double[][] from = {{1.5, -1.5, 1.5, -3.5}, {28.5, -3.5, 16.5, -3.5}};
		command("gamemode creative @a");

		for (double[] at : from) {
			String far = " from " + Math.hypot(at[0] - at[2], at[1] - at[3]) + " tiles off";
			look(at[0], at[1], at[2], 0.7, at[3]);
			command("clear @a");
			this.context.waitTicks(4);
			pick();
			same("with nothing in hand" + far, CRATE + " x1", hand());
			fullBar();
			pick();
			same("with a full bar" + far, CRATE + " x1", hand());
			pick();
			same("again, with it in hand" + far, CRATE + " x1", hand());
		}

		command("gamemode survival @a");
		look(1.5, -1.5, 1.5, 0.7, -3.5);
		fullBar();
		pick();
		shot("pick-none");
		same("without one it stays as it is, and one is told", "minecraft:oak_log x1", hand());
		command("item replace entity @a inventory.12 with throughput:item[throughput:sim_item=\"" + CRATE + "\"] 7");
		this.context.waitTicks(4);
		pick();
		same("out of the bag", CRATE + " x7", hand());
		check(this.context.computeOnClient(mc -> mc.player.getInventory().contains(new ItemStack(Items.OAK_LOG))), "what was in hand is in the bag");
		command("item replace entity @a hotbar.7 with throughput:item[throughput:sim_item=\"" + BELT + "\"] 9");
		this.context.waitTicks(4);
		look(52.5, 42.5, 52.5, 0.2, 39.5);
		pick();
		same("from the bar", BELT + " x9", hand());
		// The same way ahead as before: what is in hand turns with whoever holds it.
		look(54.5, 43.5, 54.5, 41.5);
		Placing.Ghost g = ghost();
		same("and it faces as the one that was picked", EAST, g == null ? -1 : g.dir());
	}

	// ---- together with the toolbar ----

	private void bar(int what, int at, String item) {
		this.game.getServer().runOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			ItemStack one = item == null ? ItemStack.EMPTY : Throughput.stack(SimHost.active().protos(), SimHost.active().protos().itemId(item), SimHost.active().protos().baseQuality, 1);
			Toolbar.handle(new Toolbar.Ask(what, at, one.isEmpty() ? Optional.empty() : Optional.of(ItemStackTemplate.fromNonEmptyStack(one))), p);
		});
		this.context.waitTicks(4);
	}

	private void noRows() {
		this.game.getServer().runOnServer(s -> s.getPlayerList().getPlayers().getFirst().setAttached(Rows.TYPE, null));
		command("clear @a");
		this.context.waitTicks(4);
	}

	private void select(int slot) {
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(slot));
		this.context.waitTicks(4);
	}

	private String at(int slot) {
		return this.game.getServer().computeOnServer(s -> {
			ItemStack there = s.getPlayerList().getPlayers().getFirst().getInventory().getItem(slot);
			return there.isEmpty() ? "nothing" : (there.get(Throughput.SIM_ITEM) == null ? there.getItem().toString() : there.get(Throughput.SIM_ITEM)) + " x" + there.getCount();
		});
	}

	private void replace(String slot, String item, int count) {
		command("item replace entity @a " + slot + " with throughput:item[throughput:sim_item=\"" + item + "\"] " + count);
		this.context.waitTicks(4);
	}

	private String row(int x, int to, int z) {
		StringBuilder out = new StringBuilder();

		for (; x <= to; x++) {
			out.append(on(x, z) == null ? '.' : 'o');
		}

		return out.toString();
	}

	/** A stack ends in the middle of a stroke: the next is in the hand at once, and the row has no gap. */
	private void nextStack() {
		for (boolean set : new boolean[] {false, true}) {
			int z = set ? 55 : 50;
			noRows();
			hold(CRATE, 3);
			replace("inventory.12", CRATE, 40);

			if (set) {
				bar(Toolbar.SET, 0, CRATE);
			}

			look(60.5, z + 3, 57.5, z + 0.5);
			int before = this.refused.get();
			this.input.holdKey(o -> o.keyUse);
			held(2);
			look(60.5, z + 3, 63.5, z + 0.5);
			held(12);
			this.input.releaseKey(o -> o.keyUse);
			settle();
			shot("next-stack-" + (set ? "set" : "plain"));
			same("the row goes on over the end of a stack, " + (set ? "set" : "not set"), "ooooooo", row(57, 63, z));
			same("out of the next", CRATE + " x36", at(0));
			same("nothing asked for in vain", before, this.refused.get());
		}
	}

	/** The slot is for belts and only had crates in it. When they are used up the belts come back, but this press of the button does not lay them. */
	private void otherThing() {
		noRows();
		hold(CRATE, 2);
		bar(Toolbar.SET, 0, BELT);
		hold(CRATE, 2);
		replace("inventory.12", BELT, 5);
		same("what is in hand stays", CRATE + " x2", at(0));
		look(70.5, 53, 67.5, 50.5);
		this.input.holdKey(o -> o.keyUse);
		held(2);
		look(70.5, 53, 73.5, 50.5);
		held(20);
		same("the row", "oo.....", row(67, 73, 50));
		same("the belts are there again, and none is laid", BELT + " x5", at(0));
		this.input.releaseKey(o -> o.keyUse);
		this.context.waitTicks(2);
		this.input.pressKey(o -> o.keyUse);
		settle();
		same("pressed anew, one is", BELT + " x4", at(0));
	}

	/** The pick key and rows: a slot that waits for the thing gets it, and no slot that waits for another. */
	private void pickingWithRows() {
		noRows();
		look(1.5, -1.5, 1.5, 0.7, -3.5);
		bar(Toolbar.SET, 6, CRATE);
		select(4);
		pick();
		same("with none there is nothing to pick", "nothing", hand());
		replace("inventory.12", CRATE, 7);
		same("they go to their slot by themselves", CRATE + " x7", at(6));
		pick();
		same("which picking takes in hand", CRATE + " x7", hand());
		same("where it is", 6, this.context.computeOnClient(mc -> mc.player.getInventory().getSelectedSlot()));

		// Slot 2 waits for belts.
		noRows();
		bar(Toolbar.SET, 2, BELT);
		select(2);
		replace("inventory.12", CRATE, 7);
		pick();
		same("picked", CRATE + " x7", hand());
		same("the slot that waits for belts is left alone", "nothing", at(2));

		// Nothing else is free: it lies there as a guest.
		noRows();
		fullBar();
		command("item replace entity @a hotbar.2 with minecraft:air");
		bar(Toolbar.SET, 2, BELT);
		replace("inventory.12", CRATE, 7);
		pick();
		same("into the one that waits, if there is no other", CRATE + " x7", at(2));
		replace("inventory.13", BELT, 9);
		same("and it stays while it is in hand", CRATE + " x7", at(2));
		select(3);
		same("then the belts are back", BELT + " x9", at(2));
		pick();
		same("the crates are still in the bag", CRATE + " x7", hand());

		// A full bag, and a row that is for nothing: what lies there is not of it, but what is picked is.
		noRows();

		for (int i = 0; i < 36; i++) {
			command("item replace entity @a " + (i < 9 ? "hotbar." + i : "inventory." + (i - 9)) + " with minecraft:stick[minecraft:custom_name=\"" + i + "\"]");
		}

		replace("inventory.12", CRATE, 7);
		select(0);
		bar(Toolbar.STEP, 1, null);
		pick();
		same("picked out of a full bag", CRATE + " x7", hand());
		int slot = this.context.computeOnClient(mc -> mc.player.getInventory().getSelectedSlot());
		bar(Toolbar.STEP, 1, null);
		check(this.context.computeOnClient(mc -> Toolbar.of(mc.player).place(1, slot)) != null, "it is of that row from then on");
		check(this.context.computeOnClient(mc -> Toolbar.of(mc.player).place(1, slot == 1 ? 2 : 1)) == null, "and what only lay there is not");
		noRows();
	}

	/** Ground that does not bear it is known beforehand. */
	private void badGround() {
		look(4.5, 40.5, 4.5, 38.5);
		command("execute as @a run throughput goto surface-1");
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 1 && ThroughputClient.view(mc.level) != null);
		hold(CRATE, 2);
		this.context.runOnClient(mc -> mc.player.setXRot(60));
		this.context.waitTicks(10);
		this.game.getConnection().waitForChunksRender();
		Placing.Ghost g = ghost();
		check(g != null && !g.clear(), "a crate cannot stand in the bog: " + tile(g));
	}
}
