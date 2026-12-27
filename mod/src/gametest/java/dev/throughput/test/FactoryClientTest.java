package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.Models;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.debug.DebugScreenEntryStatus;
import net.minecraft.core.BlockPos;
import org.jspecify.annotations.Nullable;

/** Opens a factory, looks at it, changes it, and measures drawing it. */
public final class FactoryClientTest implements FabricClientGameTest {
	/** Set for the run with other mods, so screenshots sit side by side. */
	private static final String SUFFIX = System.getProperty("throughput.test.suffix", "");

	/** What the test framework starts with. */
	private static final int DISTANCE = 5;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static ChunkData.@Nullable Entity at(Minecraft mc, int x, int z) {
		return ThroughputClient.view(mc.level).statics().at(0, x, z);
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
		context.takeScreenshot(TestScreenshotOptions.of(name + SUFFIX).withSize(1600, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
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
			gallery(context, game);
			game.getServer().runCommand("throughput open anything");
			check(game.getServer().computeOnServer(s -> SimHost.active() != null), "/throughput open must start a sim");
			game.getServer().runCommand("execute as @a run throughput goto 0");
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
			game.getServer().runCommand("execute as @a run throughput stats");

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

			for (int i = 0; i < sim.entities().size(); i++) {
				press = sim.entities().get(i).name().equals("stub-press") ? i : press;
			}

			// Turned east, straddling the sim chunk border at z = 0.
			sim.push(Action.build(0, press, pos.getX() * 256 + 128, 0 * 256 + 128, 4));
		});
		context.waitFor(mc -> mc.level.getBlockState(pos).is(Throughput.PART), 100);
		context.waitTicks(3);
		game.getConnection().waitForChunksRender();
		shot(context, "after-build");
		int id = context.computeOnClient(mc -> {
			ChunkData.Entity a = at(mc, 3, 1);
			ChunkData.Entity b = at(mc, 3, -1);
			check(a != null && b != null && a.id() == b.id(), "both sim chunks must know the new entity");
			return a.id();
		});
		context.runOnClient(mc -> ThroughputClient.sim().push(Action.mine(id)));
		context.waitFor(mc -> mc.level.getBlockState(pos).isAir() && at(mc, 3, 1) == null, 100);
	}

	private static void gallery(ClientGameTestContext context, TestSingleplayerContext game) {
		context.runOnClient(mc -> mc.gui.hud.toggle());
		game.getServer().runCommand("execute as @a run throughput gallery");
		context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
		inGallery(context, game, "gallery-eye", "0.5 65 13.5 180 5");
		inGallery(context, game, "gallery-items", "0.5 67 7.5 180 40");
		inGallery(context, game, "gallery-top-a", "0 99 -14 180 89");
		sleep(400);
		shot(context, "gallery-top-b");

		// Along the rows, close enough to judge texels and slices.
		int row = 0;

		for (int z = 2; z > -52; z -= 9) {
			for (int x = -20; x <= 20; x += 20) {
				inGallery(context, game, "gallery-row" + row + "-" + (x + 20) / 20, x + " 74 " + z + " 180 45");
			}

			row++;
		}

		// Multi-tile machines from the corner, where slices and moving parts meet.
		closeUp(context, game, "assembling-machine-3", 1, 0);
		closeUp(context, game, "assembling-machine-2", 1, 4);
		closeUp(context, game, "steam-engine", 0, 4);
		closeUp(context, game, "electric-mining-drill", 1, 8);
		closeUp(context, game, "lab", 0, 12);
		closeUp(context, game, "storage-tank", 0, 0);
		closeUp(context, game, "transport-belt", 1, 0);
		closeUp(context, game, "bulk-inserter", 0, 0);
		inGallery(context, game, "gallery-turned", "0 95 -45 180 50");
		inGallery(context, game, "gallery-measure", "0.5 80 18 180 30");
		report(context, "gallery");

		// The same view at a usual render distance, then a short one from high up:
		// whatever lies beyond it can only come from a distant-terrain mod.
		distance(context, game, 12, "gallery-far12", "0.5 80 18 180 30");
		distance(context, game, 3, "gallery-far3", "0.5 120 60 180 40");
		distance(context, game, DISTANCE, "gallery-restored", "0.5 80 18 180 30");
		context.runOnClient(mc -> mc.gui.hud.toggle());
	}

	private static void distance(ClientGameTestContext context, TestSingleplayerContext game, int chunks, String name, String where) {
		context.runOnClient(mc -> mc.options.renderDistance().set(chunks));
		game.getServer().runCommand("execute in throughput:gallery run teleport @a " + where);

		// Not waitForChunksRender: it expects every chunk of the new distance at
		// once, but the server hands them over at its own pace.
		for (int i = 0; i < 10; i++) {
			context.waitTicks(20);
			sleep(300);
		}

		shot(context, name);
	}

	private static void closeUp(ClientGameTestContext context, TestSingleplayerContext game, String model, int shape, int dir) {
		ChunkData.Entity e = Gallery.get().find(model, shape, dir);
		Protos.EntityProto p = Gallery.get().protos.get(e.proto());
		double back = 1 + Math.max(p.w(), p.h()) * 0.75;
		inGallery(context, game, "close-" + model, String.format(Locale.ROOT, "%.2f %.2f %.2f 135 35", e.x() / 256.0 + back,
				Surfaces.PART_Y + back - 0.6, e.z() / 256.0 + back));
	}

	private static void inGallery(ClientGameTestContext context, TestSingleplayerContext game, String name, String where) {
		game.getServer().runCommand("execute in throughput:gallery run teleport @a " + where);
		context.waitTicks(3);
		game.getConnection().waitForChunksRender();
		shot(context, name);
	}

	private static void report(ClientGameTestContext context, String what) {
		for (int i = 0; i < 10; i++) {
			sleep(100);
			context.waitTicks(20);
		}

		String result = context.computeOnClient(mc -> String.format(Locale.ROOT,
				"%d vertices, %.3f ms render thread, %d belt items, sim %.3f ms/tick, %d fps", DynamicRenderer.INSTANCE.vertices(),
				DynamicRenderer.INSTANCE.millis(), ThroughputClient.sim().stats().beltItems(),
				ThroughputClient.sim().stats().avgTickNanos() / 1e6, mc.getFps()));
		Throughput.LOG.info("TEST dynamic layer{}, {}: {}", SUFFIX, what, result);
	}

	private static void measure(ClientGameTestContext context, TestSingleplayerContext game) {
		game.getServer().runCommand("throughput open anything#stress=24");
		context.waitTicks(20);
		look(game, context, "-10 90 58 180 45");
		report(context, "stress");
		shot(context, "stress");
	}
}
