package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.client.screen.StatisticsScreen.Tab;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;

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
			context.waitTicks(100);
			context.getInput().pressKey(InputConstants.KEY_K);
			context.waitFor(mc -> screen(mc) != null, 40);

			for (Tab t : Tab.values()) {
				context.runOnClient(mc -> screen(mc).open(t));
				context.waitFor(mc -> screen(mc).ready(), 400);
				context.waitTicks(5);
				int[] n = context.computeOnClient(mc -> screen(mc).lengths());
				Throughput.LOG.info("STATISTICS {}: {} lines", t, Arrays.toString(n));
				context.takeScreenshot(TestScreenshotOptions.of("statistics-" + t.name().toLowerCase(Locale.ROOT)).disableCounterPrefix()
						.withDestinationDir(Path.of("../../../run/screenshots")));

				if (t == Tab.ITEMS) {
					check(n[0] > 0, "something must have been made");
				}
			}

			context.getInput().pressKey(InputConstants.KEY_K);
			context.waitTicks(2);
			check(context.computeOnClient(mc -> mc.gui.screen() == null), "the key must close it too");
		}
	}
}
