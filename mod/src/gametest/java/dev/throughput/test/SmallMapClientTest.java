package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.map.FreeMouse;
import dev.throughput.client.map.SmallMap;
import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Scale;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.client.gui.components.debug.DebugScreenEntries;
import net.minecraft.client.gui.components.debug.DebugScreenEntryStatus;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * The small map over {@code yard.tps} and over a world of the game's own: what it shows, what it leaves out,
 * and how often it asks. {@code -Pmap=<file.tps>} photographs it over that factory as well.
 */
public final class SmallMapClientTest implements FabricClientGameTest {
	/** Where to look at the real one from: tiles. */
	private static final int[][] PLACES = {{-126, -477}, {-208, 180}, {-528, -44}, {-190, -300}};

	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		// The game's messages lie over the same corner.
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.context.waitTick();
		this.context.takeScreenshot(TestScreenshotOptions.of("map-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private int at(int x, int z) {
		return this.context.computeOnClient(mc -> SmallMap.at(x, z));
	}

	private void settle() {
		this.context.waitTicks(25);
		this.context.waitFor(mc -> SmallMap.settled());
		this.context.waitTicks(2);
	}

	private void go(double x, int up, double z) {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f 135 35", Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z)));
		settle();
		this.game.getConnection().waitForChunksRender();
	}

	private void open(String file) {
		command("throughput open " + file);
		// By its number: the first surface of a real factory has a name.
		command("execute in throughput:surface_0 run teleport @a 0 " + (Surfaces.PART_Y + 35) + " 0");
		// The large one takes its time.
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 2400);
		command("gamemode creative @a");
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);
		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			open(unpacked("yard.tps"));
			yard();
			moments();
			research();
		}

		String real = System.getProperty("throughput.test.map");

		if (real != null) {
			try (TestSingleplayerContext g = context.worldBuilder().create()) {
				this.game = g;
				open(real);
				real();
			}
		}

		try (TestSingleplayerContext g = context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> {
			Which.fields(w);
			w.setSeed("throughput");
		}).create()) {
			this.game = g;
			ordinary();
		}

		try (TestSingleplayerContext g = context.worldBuilder().adjustSettings(w -> {
			w.setSeed("77000");
			w.setWorldType(w.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst().orElseThrow());
		}).create()) {
			this.game = g;
			flat();
		}
	}

	private static String unpacked(String name) {
		Path file = Path.of(name).toAbsolutePath();

		try (InputStream in = SmallMapClientTest.class.getResourceAsStream("/" + name)) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		return file.toString();
	}

	private void yard() {
		go(7, 12, 4);
		int unseen = at(9 * Layout.CHUNK, 0);
		// A tile with a machine on it, and one beside it without.
		int[] found = this.context.computeOnClient(mc -> {
			SimClient.Statics s = ThroughputClient.sim().chunk(0, 0, 0);

			for (int i = 0; i < s.coverage().length - 1; i++) {
				if (s.coverage()[i] != 0 && s.coverage()[i + 1] == 0 && s.ore()[i + 1] == 0 && i % Layout.CHUNK < Layout.CHUNK - 1) {
					return new int[] {i % Layout.CHUNK, i / Layout.CHUNK, s.entities()[s.coverage()[i] - 1].id()};
				}
			}

			throw new AssertionError("no machine in the yard");
		});
		int machine = at(found[0], found[1]);
		int ground = at(found[0] + 1, found[1]);
		check(machine != 0 && ground != 0 && machine != ground, "a machine stands out from the ground");
		check(unseen == 0, "nothing is shown of land that nobody has seen");
		shot("yard");

		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.mine(found[2])));
		settle();
		check(at(found[0], found[1]) != machine, "what is taken away is gone from the map");

		long asked = this.context.computeOnClient(mc -> SmallMap.questions());
		this.context.waitTicks(100);
		long more = this.context.computeOnClient(mc -> SmallMap.questions()) - asked;
		Throughput.LOG.info("MAP {} questions in five seconds of standing still", more);
		check(more <= 40, "asked " + more + " times in five seconds, and nothing has changed");

		go(20 * Layout.CHUNK + 1, 12, 4);
		check(at(20 * Layout.CHUNK, 0) != 0 && at(24 * Layout.CHUNK, 0) == 0, "where one comes to it shows, two chunks each way");
		go(7, 12, 4);

		// Screens and the game's own figures come first, the free mouse does not hide it.
		check(shown() > 0, "there is a map");
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		check(shown() > 0 && this.context.computeOnClient(mc -> mc.gui.screen() instanceof FreeMouse), "the mouse is free, and the map stays");
		this.context.getInput().scroll(1);
		this.context.waitTicks(2);
		shot("yard-closer");
		this.context.getInput().scroll(-1);
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the same key takes the mouse back");

		// A button does what its key does.
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		double[] button = this.context.computeOnClient(mc -> {
			int[] b = SmallMap.button(0);
			return new double[] {b[0] * mc.getWindow().getGuiScale(), b[1] * mc.getWindow().getGuiScale()};
		});
		this.context.getInput().setCursorPos(button[0], button[1]);
		this.context.waitTicks(2);
		shot("yard-button");
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(5);
		check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof StatisticsScreen), "the first button opens the statistics");
		this.context.setScreen(() -> null);
		this.context.waitTicks(2);
		this.context.getInput().pressKey(o -> o.keyInventory);
		this.context.waitTicks(3);
		check(shown() == 0, "no map under a screen");
		this.context.setScreen(() -> null);
		command("effect give @a minecraft:speed 60");
		this.context.waitTicks(5);
		shot("yard-effect");
		this.context.runOnClient(mc -> SystemToast.add(mc.gui.toastManager(), new SystemToast.SystemToastId(), Component.literal("A notice"), Component.literal("of the game's own")));
		this.context.waitTicks(30);
		shot("yard-notice");

		this.context.runOnClient(mc -> {
			SmallMap.KEY.setKey(InputConstants.Type.KEYBOARD.getOrCreate(InputConstants.KEY_F7));
			KeyMapping.resetMapping();
		});
		this.context.getInput().pressKey(SmallMap.KEY);
		this.context.waitTicks(3);
		check(shown() == 0, "its key puts it away");
		asked = this.context.computeOnClient(mc -> SmallMap.questions());
		this.context.waitTicks(40);
		check(asked == this.context.computeOnClient(mc -> SmallMap.questions()), "nothing is asked while it is off");
		this.context.getInput().pressKey(SmallMap.KEY);
		settle();
		check(shown() > 0, "and brings it back");
		figures();
	}

	/** Those in which something could stay on the screen, or a key stay down. */
	/** The game's own lines: with one that is always on the map makes room, with F3 open it is gone. */
	private void figures() {
		int before = this.context.computeOnClient(mc -> SmallMap.upper());

		for (boolean on : new boolean[] {true, false}) {
			for (var line : List.of(DebugScreenEntries.FPS, ThroughputClient.DEBUG_LINE)) {
				this.context.runOnClient(mc -> mc.debugEntries.setStatus(line, on ? DebugScreenEntryStatus.ALWAYS_ON : DebugScreenEntryStatus.NEVER));
				this.context.waitTicks(5);
				check(shown() > 0, "the map stays while a single line of the game's figures is on");
			}

			int upper = this.context.computeOnClient(mc -> SmallMap.upper());

			if (on) {
				shot("figures");
			}

			// The game may draw its figures at half the size of everything else, and a line is then some six units high.
			check(on ? upper >= before + 5 : upper == before, (on ? "and makes room for those in its corner: " : "and goes back to its place without them: ") + before + " to " + upper);

			if (on) {
				this.context.runOnClient(mc -> mc.debugEntries.setOverlayVisible(true));
				this.context.waitTicks(5);
				check(shown() == 0, "no map while F3 is open");
				shot("figures-open");
				this.context.runOnClient(mc -> mc.debugEntries.setOverlayVisible(false));
				this.context.waitTicks(5);
				check(shown() > 0, "and it is back when F3 is closed");
			}
		}
	}

	private void moments() {
		bench();
		command("gamemode survival @a");
		settle();
		boolean held = this.context.computeOnClient(mc -> mc.mouseHandler.isMouseGrabbed());

		// The page behind the button, from the freed mouse, with a key still down.
		this.context.getInput().holdKey(o -> o.keyLeft);
		this.context.waitTicks(3);
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		double[] button = this.context.computeOnClient(mc -> {
			int[] b = SmallMap.button(0);
			return new double[] {b[0] * mc.getWindow().getGuiScale(), b[1] * mc.getWindow().getGuiScale()};
		});
		this.context.getInput().setCursorPos(button[0], button[1]);
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitForScreen(StatisticsScreen.class);
		this.context.getInput().releaseKey(o -> o.keyLeft);
		this.context.waitTicks(3);
		check(shown() == 0, "no map under the statistics");
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "one Escape leads back into the game");
		check(held == this.context.computeOnClient(mc -> mc.mouseHandler.isMouseGrabbed()), "the mouse is the game's again");
		check(shown() > 0, "and the map is back");
		check(walked(null) < 0.01, "nobody walks on by themselves");
		check(walked(o -> o.keyRight) > 0.5, "the keys walk as before");
		this.context.getInput().pressKey(o -> o.keyInventory);
		this.context.waitTicks(3);
		check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof InventoryScreen), "the inventory's key opens the inventory");
		this.context.setScreen(() -> null);

		// A machine's menu.
		bench();
		settle();
		this.context.waitFor(mc -> Interaction.target() != null);
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen);
		this.context.waitTicks(3);
		check(shown() == 0, "no map under the menu of a machine");
		shot("moment-menu");
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(3);
		check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen), "a menu stays when the key of the free mouse is pressed in it");
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null) && shown() > 0, "with the menu gone the map is back, and no free mouse comes after it");

		// Death, while the mouse is free.
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitForScreen(FreeMouse.class);
		command("kill @a");
		this.context.waitForScreen(DeathScreen.class);
		this.context.waitTicks(3);
		check(shown() == 0, "no map over one's death");
		shot("moment-death");
		// Its buttons can be pressed only after a second.
		this.context.waitTicks(25);
		this.context.clickScreenButton("deathScreen.respawn");
		this.context.waitFor(mc -> mc.gui.screen() == null && mc.player != null && mc.player.isAlive(), 400);
		this.context.waitTicks(40);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "nothing is left of the free mouse");
		check(held == this.context.computeOnClient(mc -> mc.mouseHandler.isMouseGrabbed()), "the mouse is the game's after dying");
		check(shown() > 0, "whoever comes back has the map again");
		shot("moment-back");
	}

	/** The button, the strip below the map and the key all lead to the technologies, and what one chooses there is researched. */
	private void research() {
		open(Path.of("../../../src/test/resources/line.tps").toAbsolutePath().normalize().toString());
		go(12, 12, 9);
		int before = current();
		// What the world before had is still there for a moment.
		this.context.waitFor(mc -> SmallMap.research() != null && SmallMap.research().isEmpty() == before < 0, 200);
		shot("research-strip-before");
		mouse(mc -> SmallMap.button(1));
		this.context.waitFor(mc -> mc.gui.screen() instanceof ResearchScreen, 40);
		this.context.waitTicks(20);
		shot("research");
		String[] open = this.game.getServer().computeOnServer(s -> {
			SimHost h = SimHost.active();
			Part.Research r = h.force(h.force(s.getPlayerList().getPlayers().getFirst())).research();
			List<Protos.TechProto> techs = h.protos().techs;
			int t = IntStream.range(0, techs.size()).filter(i -> i != r.current() && r.techs().get(i).units() > 0 && r.techs().get(i).level() == 0
					&& techs.get(i).needs().stream().allMatch(n -> r.techs().get(n).level() > 0)).findFirst().orElseThrow(() -> new AssertionError("nothing to research: " + r));
			return new String[] {Integer.toString(t), Names.of(Names.Kind.TECHNOLOGY, techs.get(t).name()).getString()};
		});
		press(open[1]);
		press("Research now");
		this.context.waitFor(mc -> open[1].equals(SmallMap.research()) || SmallMap.research().startsWith(open[1] + ","), 200);
		check(current() == Integer.parseInt(open[0]), "the core researches it");
		shot("research-chosen");
		this.context.getInput().pressKey(ResearchScreen.KEY);
		this.context.waitTicks(2);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the same key closes it");
		shot("research-strip");
		mouse(mc -> SmallMap.researchAt());
		this.context.waitFor(mc -> mc.gui.screen() instanceof ResearchScreen, 40);
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(2);
		this.context.getInput().pressKey(ResearchScreen.KEY);
		this.context.waitFor(mc -> mc.gui.screen() instanceof ResearchScreen, 40);
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(2);
	}

	/** Of the player's own side, which has another number in every world. */
	private int current() {
		return this.game.getServer().computeOnServer(s -> {
			SimHost h = SimHost.active();
			return h.force(h.force(s.getPlayerList().getPlayers().getFirst())).research().current();
		});
	}

	/** Frees the mouse and clicks there. */
	private void mouse(Function<Minecraft, int[]> where) {
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		click(this.context.computeOnClient(mc -> {
			int[] at = where.apply(mc);
			return new double[] {at[0], at[1]};
		}));
	}

	private void press(String name) {
		double[] at = this.context.computeOnClient(mc -> ((ResearchScreen) mc.gui.screen()).buttonCentre(name));

		if (at == null) {
			shot("without-" + name.toLowerCase(Locale.ROOT).replace(' ', '-'));
		}

		check(at != null, "there is no " + name);
		click(at);
	}

	private void click(double[] at) {
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.context.getInput().setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(2);
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(3);
	}

	/** North of the bench of the yard, looking at it. */
	private void bench() {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f %d %.2f facing %.2f %.2f %.2f", Scale.blocks(1.5), Surfaces.PART_Y,
				Scale.blocks(-10.5), Scale.blocks(1.5), Surfaces.PART_Y + 0.5, Scale.blocks(-7.5)));
	}

	/** How far somebody comes in half a second, across, in blocks. */
	private double walked(@Nullable Function<Options, KeyMapping> key) {
		Vec3 from = this.context.computeOnClient(mc -> mc.player.position());

		if (key == null) {
			this.context.waitTicks(10);
		} else {
			this.context.getInput().holdKeyFor(key, 10);
		}

		return this.context.computeOnClient(mc -> mc.player.position().subtract(from).horizontalDistance());
	}

	private int shown() {
		return this.context.computeOnClient(mc -> SmallMap.shown());
	}

	private void real() {
		for (int[] p : PLACES) {
			go(p[0], 35, p[1]);
			Throughput.LOG.info("MAP at {} {}: the last question {} ms aside, a frame's drawing {} ms", p[0], p[1],
					this.context.computeOnClient(mc -> SmallMap.millis()), this.context.computeOnClient(mc -> SmallMap.drawing()));
			shot("real" + p[0] + "_" + p[1]);
		}

		this.context.getInput().resizeWindow(854, 480);
		settle();
		shot("real-small");
		this.context.getInput().resizeWindow(1920, 1080);
		settle();
		shot("real-large");
		this.context.getInput().resizeWindow(1280, 800);
	}

	private void ordinary() {
		command("gamemode creative @a");
		command("time set noon");
		this.context.waitTicks(20);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(200);
		int[] here = this.context.computeOnClient(mc -> new int[] {Scale.tile(mc.player.getBlockX()), Scale.tile(mc.player.getBlockZ())});
		int before = at(here[0], here[1]);
		check(shown() > 0 && before != 0, "an ordinary world has a map");
		Throughput.LOG.info("MAP ordinary: a chunk took {} ms of the client's time, a frame's drawing {} ms", this.context.computeOnClient(mc -> SmallMap.millis()),
				this.context.computeOnClient(mc -> SmallMap.drawing()));
		shot("ordinary");
		command("execute at @a run fill ~-6 ~20 ~-6 ~6 ~20 ~6 minecraft:red_concrete");
		this.context.waitTicks(400);
		check(at(here[0], here[1]) != before, "what is built shows after a while");
		shot("ordinary-built");

		// A field is blocks of the land like any other: it shows once one is near.
		CompletableFuture<Optional<Sites.Site>> found = this.game.getServer().computeOnServer(h -> Sites.nearest(h.overworld(), h.getPlayerList().getPlayers().getFirst().blockPosition(), Land.Ore.IRON));

		for (int i = 0; i < 600 && !found.isDone(); i++) {
			this.context.waitTicks(10);
		}

		Sites.Site field = found.join().orElseThrow();
		command(String.format(Locale.ROOT, "execute in minecraft:overworld run teleport @a %d %d %d 180 60", Scale.block(field.x()), field.y() + 30, Scale.block(field.z())));
		this.context.waitTicks(300);
		int[] ore = this.context.computeOnClient(mc -> {
			int reach = field.patch().reach();
			Set<Integer> of = new HashSet<>();
			Set<Integer> other = new HashSet<>();
			int n = 0;

			for (int z = field.z() - reach; z <= field.z() + reach; z++) {
				for (int x = field.x() - reach; x <= field.x() + reach; x++) {
					int bx = Scale.block(x);
					int bz = Scale.block(z);
					boolean is = mc.level.getBlockState(new BlockPos(bx, mc.level.getHeight(Heightmap.Types.WORLD_SURFACE, bx, bz) - 1, bz)).getBlock() instanceof FieldBlock;
					(is ? of : other).add(SmallMap.at(x, z));
					n += is ? 1 : 0;
				}
			}

			Set<Integer> both = new HashSet<>(of);
			both.retainAll(other);
			return new int[] {n, of.contains(0) ? 1 : 0, both.size()};
		});
		shot("ordinary-ore");
		check(ore[0] > 100 && ore[1] == 0 && ore[2] == 0, "an ore field stands out from the land round it: " + Arrays.toString(ore));
	}

	/** The land is the factory's, in Minecraft's own first level: only what was seen of it shows, though the game has more of it loaded. */
	private void flat() {
		this.context.waitTicks(100);
		check(shown() > 0 && at(0, 0) != 0, "a flat world has a map before anything runs in it");
		command("throughput start " + unpacked("land.tps"));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 2400);
		command("gamemode creative @a");
		this.context.waitTicks(200);
		settle();
		shot("flat");
		int[] here = this.context.computeOnClient(mc -> new int[] {Scale.tile(mc.player.getBlockX()), Scale.tile(mc.player.getBlockZ())});
		check(at(here[0], here[1]) != 0, "the land one stands on shows");
		int[] wrong = this.context.computeOnClient(mc -> {
			Seen seen = ThroughputClient.sim().seen(0);
			int known = 0;
			int more = 0;
			int less = 0;

			for (int z = -6; z <= 6; z++) {
				for (int x = -6; x <= 6; x++) {
					boolean is = seen.has(Math.floorDiv(here[0], Layout.CHUNK) + x, Math.floorDiv(here[1], Layout.CHUNK) + z);
					boolean shows = SmallMap.at(here[0] + x * Layout.CHUNK, here[1] + z * Layout.CHUNK) != 0;
					known += is ? 1 : 0;
					more += shows && !is ? 1 : 0;
					less += is && !shows && Math.max(Math.abs(x), Math.abs(z)) <= 2 ? 1 : 0;
				}
			}

			return new int[] {known, more, less};
		});
		Throughput.LOG.info("MAP flat: of 169 chunks {} are seen, {} show that are not, {} near do not show", wrong[0], wrong[1], wrong[2]);
		check(wrong[0] >= 25 && wrong[1] == 0 && wrong[2] == 0, "what shows of a flat world is what was seen: " + Arrays.toString(wrong));

		int[] trees = this.context.computeOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			Set<Integer> of = new HashSet<>();
			Set<Integer> beside = new HashSet<>();
			int n = 0;

			for (int c = 0; c < 25; c++) {
				int cx = Math.floorDiv(here[0], Layout.CHUNK) + c % 5 - 2;
				int cz = Math.floorDiv(here[1], Layout.CHUNK) + c / 5 - 2;
				SimClient.Statics s = sim.chunk(0, cx, cz);

				for (int i = 0; i < s.coverage().length; i++) {
					if (s.coverage()[i] != 0 && sim.protos().entity(s.entities()[s.coverage()[i] - 1].proto()).entityClass() == Layout.CLASS_TREE) {
						int x = cx * Layout.CHUNK + i % Layout.CHUNK;
						int z = cz * Layout.CHUNK + i / Layout.CHUNK;
						n++;
						of.add(SmallMap.at(x, z));

						if (i % Layout.CHUNK < Layout.CHUNK - 1 && s.coverage()[i + 1] == 0 && s.ore()[i + 1] == 0) {
							beside.add(SmallMap.at(x + 1, z));
						}
					}
				}
			}

			return new int[] {n, of.size(), of.equals(beside) ? 1 : 0};
		});
		check(trees[0] > 10 && trees[1] == 1 && trees[2] == 1, "a tree shows with its crown: " + Arrays.toString(trees));
		wells(here);
	}

	/** An oil field: each well has a mark of five tiles, until something is built on it. */
	private void wells(int[] here) {
		List<int[]> bare = this.context.computeOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			List<int[]> out = new ArrayList<>();

			for (int z = here[1] - 24; z <= here[1] + 24 && out.size() < 5; z++) {
				for (int x = here[0] - 24; x <= here[0] + 24 && out.size() < 5; x++) {
					int x0 = x;
					int z0 = z;
					boolean free = out.stream().allMatch(o -> Math.max(Math.abs(o[0] - x0), Math.abs(o[1] - z0)) > 6) && Math.max(Math.abs(x - here[0]), Math.abs(z - here[1])) > 6;

					for (int i = 0; free && i < 49; i++) {
						int tx = x + i % 7 - 3;
						int tz = z + i / 7 - 3;
						SimClient.Statics s = sim.chunk(0, Math.floorDiv(tx, Layout.CHUNK), Math.floorDiv(tz, Layout.CHUNK));
						int t = Math.floorMod(tz, Layout.CHUNK) * Layout.CHUNK + Math.floorMod(tx, Layout.CHUNK);
						free = s.coverage() != null && s.coverage()[t] == 0 && s.ore()[t] == 0;
					}

					if (free) {
						out.add(new int[] {x, z});
					}
				}
			}

			return out;
		});
		check(bare.size() == 5, "there is room for an oil field: " + bare.size());
		int before = at(bare.getFirst()[0], bare.getFirst()[1]);
		int[] on = bare.get(2);
		int ground = at(on[0] + 2, on[1]);
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			int oil = h.protos().resources.stream().map(Protos.ResourceProto::name).toList().indexOf("crude-oil");
			h.tell(Action.setOre(0, bare.stream().map(b -> new Action.OreTile(b[0], b[1], oil, 300_000)).toList()));
		});
		this.context.waitTicks(20);
		// No event tells of ore that is laid; a player's map would find it within a minute.
		this.context.runOnClient(mc -> bare.forEach(b -> SmallMap.changed(0, b[0], b[1], b[0], b[1])));
		this.context.waitTicks(40);
		settle();
		shot("wells");

		for (int[] b : bare) {
			int middle = at(b[0], b[1]);
			int ring = at(b[0] + 2, b[1]);
			check(middle != before && ring != before && middle != ring && at(b[0] + 1, b[1] + 1) == middle && at(b[0] - 1, b[1] - 2) == ring,
					String.format("a well has a middle and a ring: %08x %08x on %08x", middle, ring, before));
		}

		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			h.tell(Action.build(0, h.protos().entities.stream().map(Protos.EntityProto::name).toList().indexOf("bench-mid"), on[0] * 256 + 128, on[1] * 256 + 128, 0,
					h.protos().baseQuality, h.force(s.getPlayerList().getPlayers().getFirst())));
		});
		this.context.waitTicks(60);
		settle();
		shot("wells-built");
		int ring = at(bare.getFirst()[0] + 2, bare.getFirst()[1]);
		check(at(on[0], on[1]) != at(bare.getFirst()[0], bare.getFirst()[1]) && at(on[0] + 2, on[1]) != ring && at(on[0] + 2, on[1]) == ground,
				"what is built on a well stands there, and the mark is gone");
		check(at(bare.get(1)[0] + 2, bare.get(1)[1]) == ring, "the others have theirs");
	}
}
