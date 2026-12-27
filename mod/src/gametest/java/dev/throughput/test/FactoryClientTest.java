package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.StaticCache;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.Models;
import dev.throughput.nat.ChunkData;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.minecraft.client.gui.components.debug.DebugScreenEntryStatus;
import net.minecraft.core.BlockPos;

/** Opens a factory, looks at it, changes it, and measures drawing it. */
public final class FactoryClientTest implements FabricClientGameTest {
	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void sleep(long ms) {
		try {
			Thread.sleep(ms);
		} catch (InterruptedException e) {
			throw new AssertionError(e);
		}
	}

	/** Into mod/run/screenshots; tests run in mod/build/run/clientGameTest. */
	private static void shot(ClientGameTestContext context, String name) {
		context.takeScreenshot(TestScreenshotOptions.of(name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private static void look(TestSingleplayerContext game, ClientGameTestContext context, String where) {
		game.getServer().runCommand("execute in throughput:surface_0 run teleport @a " + where);
		context.waitTicks(5);
		game.getConnection().waitForChunksRender();
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		context.runOnClient(mc -> mc.debugEntries.setStatus(ThroughputClient.DEBUG_LINE, DebugScreenEntryStatus.ALWAYS_ON));

		TestWorldSave save;

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			save = game.getWorldSave();
			game.getServer().runCommand("gamemode spectator @a");
			game.getServer().runCommand("tp open anything");
			check(game.getServer().computeOnServer(s -> SimHost.active() != null), "/tp open must start a sim");
			game.getServer().runCommand("execute as @a run tp goto 0");
			context.waitFor(mc -> mc.level != null && Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);

			look(game, context, "0 78 14 180 50");
			long t0 = context.computeOnClient(mc -> ThroughputClient.sim().stats().tick());
			shot(context, "factory-a");
			sleep(1000);
			shot(context, "factory-b");
			long t1 = context.computeOnClient(mc -> ThroughputClient.sim().stats().tick());
			Throughput.LOG.info("TEST sim ticks over the 1 s gap (plus screenshots): {}", t1 - t0);
			check(t1 - t0 >= 55, "the sim must keep its own clock, got " + (t1 - t0));
			check(context.computeOnClient(mc -> Models.current().count()) > 0, "tpmodels must load");
			look(game, context, "-9 71 -2 160 35");
			shot(context, "machines-near");

			buildAndMine(context, game);

			// The item: a real icon and a fallback one.
			game.getServer().runCommand("gamemode creative @a");
			game.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"stub-gear\"] 5");
			game.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"stub-coil\"] 9");
			context.waitTicks(5);
			shot(context, "items-held");
			game.getServer().runCommand("gamemode spectator @a");
			game.getServer().runCommand("execute as @a run tp stats");

			measure(context, game);
		}

		check(SimHost.active() == null, "leaving the world must stop the sim");

		try (TestSingleplayerContext game = save.open()) {
			context.waitFor(mc -> ThroughputClient.sim() != null);
			game.getConnection().waitForChunksRender();
			check(context.computeOnClient(mc -> ThroughputClient.sim().stats().tick()) > 500, "the sim must resume where it was saved");
			shot(context, "resumed");
		}
	}

	/** The whole loop: client asks, sim decides, blocks and meshes follow. */
	private static void buildAndMine(ClientGameTestContext context, TestSingleplayerContext game) {
		BlockPos pos = new BlockPos(3, Surfaces.PART_Y, 1);
		look(game, context, "3.5 72 7 180 50");
		shot(context, "before-build");
		context.runOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			int press = -1;

			for (int i = 0; i < sim.protos().entities.size(); i++) {
				press = sim.protos().entities.get(i).name().equals("stub-press") ? i : press;
			}

			// Turned east, straddling the sim chunk border at z = 0.
			sim.push(Action.build(0, press, pos.getX() * 256 + 128, 0 * 256 + 128, 4));
		});
		context.waitFor(mc -> mc.level.getBlockState(pos).is(Throughput.PART), 100);
		context.waitTicks(3);
		game.getConnection().waitForChunksRender();
		shot(context, "after-build");
		int id = context.computeOnClient(mc -> {
			StaticCache statics = ThroughputClient.statics();
			ChunkData.Entity a = statics.at(0, 3, 1);
			ChunkData.Entity b = statics.at(0, 3, -1);
			check(a != null && b != null && a.id() == b.id(), "both sim chunks must know the new entity");
			return a.id();
		});
		context.runOnClient(mc -> ThroughputClient.sim().push(Action.mine(id)));
		context.waitFor(mc -> mc.level.getBlockState(pos).isAir() && ThroughputClient.statics().at(0, 3, 1) == null, 100);
	}

	private static void measure(ClientGameTestContext context, TestSingleplayerContext game) {
		game.getServer().runCommand("tp open anything#stress=24");
		context.waitTicks(20);
		look(game, context, "-10 90 58 180 45");

		for (int i = 0; i < 10; i++) {
			sleep(100);
			context.waitTicks(20);
		}

		String result = context.computeOnClient(mc -> String.format(Locale.ROOT,
				"%d vertices, %.3f ms render thread, %d belt items, sim %.3f ms/tick, %d fps", DynamicRenderer.INSTANCE.vertices(),
				DynamicRenderer.INSTANCE.millis(), ThroughputClient.sim().stats().beltItems(),
				ThroughputClient.sim().stats().avgTickNanos() / 1e6, mc.getFps()));
		Throughput.LOG.info("TEST dynamic layer under load: {}", result);
		shot(context, "stress");
	}
}
