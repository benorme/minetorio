package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.client.screen.StatisticsScreen.Tab;
import dev.throughput.nat.ChunkData;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

/**
 * Opens the statistics with their key, looks at every page, and takes a picture of each. With {@code -Pstatistics=<file.tps>} those
 * of a real factory.
 */
public final class StatisticsClientTest implements FabricClientGameTest {
	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static StatisticsScreen screen(net.minecraft.client.Minecraft mc) {
		return mc.gui.screen() instanceof StatisticsScreen s ? s : null;
	}

	private static void picture(ClientGameTestContext context, String name) {
		context.waitFor(mc -> screen(mc).ready(), 400);
		context.waitTicks(5);
		context.takeScreenshot(TestScreenshotOptions.of("statistics-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Takes away one machine of every kind near the middle, and builds every second again. */
	private static void rebuild(SimHost host) {
		Map<Integer, ChunkData.Entity> found = new TreeMap<>();

		for (int cz = -8; cz < 8; cz++) {
			for (int cx = -8; cx < 8; cx++) {
				for (ChunkData.Entity e : host.chunk(0, cx, cz).data().entities) {
					found.putIfAbsent(e.proto(), e);
				}
			}
		}

		List<ChunkData.Entity> some = found.values().stream().limit(12).toList();
		some.forEach(e -> host.tell(Action.mine(e.id())));

		for (int i = 0; i < some.size(); i += 2) {
			ChunkData.Entity e = some.get(i);
			host.tell(Action.build(0, e.proto(), e.x(), e.z(), e.dir(), host.protos().baseQuality, 0));
		}
	}

	/** Moves the mouse to a place given in the screen's own pixels. */
	private static void point(ClientGameTestContext context, Function<StatisticsScreen, int[]> where) {
		double[] at = context.computeOnClient(mc -> {
			int[] p = where.apply(screen(mc));
			double k = (double) mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth() * screen(mc).scale();
			return new double[] {p[0] * k, p[1] * k};
		});
		context.getInput().setCursorPos(at[0], at[1]);
		context.waitTicks(3);
	}

	private static void size(ClientGameTestContext context, int w, int h, int scale) {
		context.getInput().resizeWindow(w, h);
		context.runOnClient(mc -> {
			mc.options.guiScale().set(scale);
			mc.resizeGui();
		});
		context.waitTicks(5);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		context.getInput().resizeWindow(1280, 800);
		String factory = System.getProperty("throughput.test.statistics");
		String world = factory != null ? factory : Path.of("../../../src/test/resources/line.tps").toAbsolutePath().normalize().toString();

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("gamemode creative @a");
			game.getServer().runCommand("throughput open " + world);
			check(game.getServer().computeOnServer(s -> SimHost.active() != null), "the world must open");
			game.getServer().runCommand("execute as @a run throughput goto " + game.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
			game.getServer().runOnServer(s -> rebuild(SimHost.active()));
			context.waitTicks(100);
			// The game's own key for Other Players is the same one: with Shift it stays that.
			context.getInput().holdShift();
			context.getInput().pressKey(InputConstants.KEY_P);
			context.waitTicks(3);
			context.getInput().releaseShift();
			check(context.computeOnClient(mc -> mc.gui.screen() == null), "Shift and the key must leave it to the game");
			context.getInput().pressKey(InputConstants.KEY_P);
			context.waitFor(mc -> screen(mc) != null, 40);

			context.getInput().setCursorPos(0, 0);
			// A large dense screen with large writing, as many play.
			size(context, 3024, 1898, 5);

			for (Tab t : Tab.values()) {
				context.runOnClient(mc -> screen(mc).open(t));
				context.waitFor(mc -> screen(mc).ready(), 400);
				context.waitTicks(5);
				int[] n = context.computeOnClient(mc -> screen(mc).lengths());
				Throughput.LOG.info("STATISTICS {}: {} lines", t, Arrays.toString(n));
				picture(context, t.name().toLowerCase(Locale.ROOT));

				if (t == Tab.MACHINES) {
					check(n[0] > 0 && n[1] > 0, "what was built and what was taken away must both be there");
				}

				if (t == Tab.ITEMS) {
					check(n[0] > 0, "something must have been made");
				}
			}

			choosing(context);
			opened(context);
			cost(context);
			sizes(context);
			context.getInput().pressKey(InputConstants.KEY_P);
			context.waitTicks(2);
			check(context.computeOnClient(mc -> mc.gui.screen() == null), "the key must close it too");
		}
	}

	/** A row that is pointed at, lines taken out of the graph and put back, and what stands under the mouse in the graph. */
	private static void choosing(ClientGameTestContext context) {
		context.runOnClient(mc -> screen(mc).open(Tab.FLUIDS));
		context.waitFor(mc -> screen(mc).ready(), 400);

		if (context.computeOnClient(mc -> screen(mc).lengths()[0]) < 2) {
			return;
		}

		int before = context.computeOnClient(mc -> screen(mc).drawn());
		point(context, s -> s.rowAt(0, 0));
		picture(context, "row");
		context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);
		context.waitTicks(20);
		check(context.computeOnClient(mc -> screen(mc).drawn()) == before - 1, "a right click must take one line out of the graph");
		point(context, s -> s.graphAt(0));
		picture(context, "without-the-largest");
		point(context, s -> s.rowAt(0, 1));
		context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		context.waitTicks(20);
		check(context.computeOnClient(mc -> screen(mc).drawn()) == before - 2, "a click must take one more out of it");
		context.getInput().setCursorPos(0, 0);
	}

	/** As other screens open it: with one network, and with a name searched for; and the list of planets. */
	private static void opened(ClientGameTestContext context) {
		context.runOnClient(mc -> screen(mc).open(Tab.POWER));
		context.waitFor(mc -> screen(mc).ready(), 400);
		List<Integer> nets = context.computeOnClient(mc -> screen(mc).networks());

		List<String> all = context.computeOnClient(mc -> screen(mc).names(0));

		// The second is often a few machines cut off from the rest, which get nothing; the largest is what a pole is clicked for.
		for (int net : nets.isEmpty() ? List.<Integer>of() : List.of(nets.get(Math.min(1, nets.size() - 1)), nets.getFirst())) {
			context.runOnClient(mc -> StatisticsScreen.network(net).show());
			picture(context, net == nets.getFirst() ? "one-network" : "another-network");
			check(context.computeOnClient(mc -> screen(mc).networks()).equals(List.of(net)), "only the network asked for");
			List<String> its = context.computeOnClient(mc -> screen(mc).names(0));
			check(factoryIsSmall() || (net == nets.getFirst() ? !its.isEmpty() : !its.equals(all)), "what is in that network: " + its);
		}

		context.runOnClient(mc -> screen(mc).open(Tab.ITEMS));
		context.waitFor(mc -> screen(mc).ready(), 400);
		String name = context.computeOnClient(mc -> screen(mc).names(0).getLast());
		context.runOnClient(mc -> StatisticsScreen.find(Tab.ITEMS, name).show());
		picture(context, "searched");
		check(context.computeOnClient(mc -> screen(mc).names(0)).stream().allMatch(n -> n.contains(name)), "only what was searched for");
		context.runOnClient(mc -> screen(mc).onClose());
		context.getInput().pressKey(InputConstants.KEY_P);
		context.waitFor(mc -> screen(mc) != null && screen(mc).ready(), 400);
		check(context.computeOnClient(mc -> screen(mc).names(0).size()) > 1 || factoryIsSmall(), "a search made by another screen is not kept");
		point(context, StatisticsScreen::planets);
		context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		picture(context, "planets");
		context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		context.waitTicks(2);
		check(context.computeOnClient(mc -> screen(mc) != null), "Escape closes the list first and not the screen");
		context.getInput().setCursorPos(0, 0);
	}

	private static boolean factoryIsSmall() {
		return System.getProperty("throughput.test.statistics") == null;
	}

	/** What the open screen costs beside an empty one of the game's; said and not judged, for other work runs beside it. */
	private static void cost(ClientGameTestContext context) {
		context.runOnClient(mc -> screen(mc).open(Tab.ITEMS));
		context.waitFor(mc -> screen(mc).ready(), 400);
		double ours = frame(context);
		context.runOnClient(mc -> mc.gui.setScreen(new Screen(Component.empty()) {
		}));
		double empty = frame(context);
		context.runOnClient(mc -> mc.gui.setScreen(null));
		double none = frame(context);
		Throughput.LOG.info(String.format(Locale.ROOT, "STATISTICS a frame takes %.2f ms with the screen, %.2f with an empty one, %.2f with none", ours, empty, none));
		context.getInput().pressKey(InputConstants.KEY_P);
		context.waitFor(mc -> screen(mc) != null && screen(mc).ready(), 400);
	}

	/** The middle one of many, in milliseconds. */
	private static double frame(ClientGameTestContext context) {
		context.waitTicks(20);
		long[] all = new long[101];

		for (int i = 0; i < all.length; i++) {
			context.waitTick();
			all[i] = context.computeOnClient(Minecraft::getFrameTimeNs);
		}

		Arrays.sort(all);
		return all[all.length / 2] / 1e6;
	}

	/** The graphs are drawn in the pixels of the window: no scale of the menu may make them coarse. */
	private static void sizes(ClientGameTestContext context) {
		context.runOnClient(mc -> screen(mc).open(Tab.ITEMS));

		for (int[] w : new int[][] {{1280, 800}, {3024, 1898}}) {
			for (int scale : w[0] == 1280 ? new int[] {0, 1, 2, 3} : new int[] {0, 1, 2, 3, 5}) {
				size(context, w[0], w[1], scale);
				picture(context, w[0] + "-scale-" + (scale == 0 ? "auto" : scale));
				int rows = context.computeOnClient(mc -> screen(mc).rows());
				Throughput.LOG.info("STATISTICS {} x {} at scale {}: {} rows", w[0], w[1], scale, rows);
				check(rows >= (w[0] == 1280 ? 4 : 8), "a list must have room for its first rows: " + rows);
			}
		}

		size(context, 1280, 800, 0);
	}
}
