package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.Models;
import dev.throughput.nat.ChunkData;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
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

	/** "x y z yaw pitch" with places in tiles and heights in tiles from 65, as a command wants it. */
	private static String blocks(String where) {
		String[] w = where.split(" ");
		w[0] = Double.toString(Scale.blocks(Double.parseDouble(w[0])));
		w[1] = Double.toString(Surfaces.PART_Y + Scale.blocks(Double.parseDouble(w[1]) - Surfaces.PART_Y));
		w[2] = Double.toString(Scale.blocks(Double.parseDouble(w[2])));
		return String.join(" ", w);
	}

	private static void look(TestSingleplayerContext game, ClientGameTestContext context, String where) {
		game.getServer().runCommand("execute in throughput:surface_0 run teleport @a " + blocks(where));
		context.waitTicks(5);
		game.getConnection().waitForChunksRender();
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		DebugScreenEntryStatus before = context.computeOnClient(mc -> mc.debugEntries.getStatus(ThroughputClient.DEBUG_LINE));
		context.runOnClient(mc -> mc.debugEntries.setStatus(ThroughputClient.DEBUG_LINE, DebugScreenEntryStatus.ALWAYS_ON));

		try {
			factory(context);
		} finally {
			// While the line stands there the small map hides; those that run after this want to see it.
			context.runOnClient(mc -> mc.debugEntries.setStatus(ThroughputClient.DEBUG_LINE, before));
		}
	}

	private static void factory(ClientGameTestContext context) {
		TestWorldSave save;

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			save = game.getWorldSave();
			game.getServer().runCommand("gamemode spectator @a");
			if (Boolean.getBoolean("throughput.test.review")) {
				review(context, game);
				return;
			}

			gallery(context, game);
			game.getServer().runCommand("throughput open demo");
			check(game.getServer().computeOnServer(s -> SimHost.active() != null), "/throughput open must start a sim");
			game.getServer().runCommand("execute as @a run throughput goto proving-ground");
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
			lateLight(context, game);
		}
	}

	/** With the sim stopped at once, what stands in a chunk is still lit when the chunk's light comes after it. */
	private static void lateLight(ClientGameTestContext context, TestSingleplayerContext game) {
		game.getServer().runCommand("execute in throughput:gallery run teleport @a 0 78 14 180 50");
		context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION);
		game.getServer().runCommand("execute as @a run throughput goto proving-ground");
		context.waitFor(mc -> mc.level != null && Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null && ThroughputClient.sim().frame().sections().iterator().hasNext(), 400);
		game.getServer().runCommand("tick freeze");
		game.getConnection().waitForChunksRender();
		context.waitTicks(20);
		int misread = context.computeOnClient(mc -> DynamicRenderer.INSTANCE.misread(mc.level));
		int drawn = context.computeOnClient(mc -> DynamicRenderer.INSTANCE.vertices() + DynamicRenderer.INSTANCE.kept());
		Throughput.LOG.info("TEST late light: {} tiles lit wrong, {} vertices", misread, drawn);
		shot(context, "late-light");
		game.getServer().runCommand("tick unfreeze");
		check(drawn > 0, "something must be drawn in the stopped world");
		check(misread == 0, misread + " tiles have another light than what stands on them");
	}

	/** The whole loop: client asks, sim decides, blocks and meshes follow. */
	private static void buildAndMine(ClientGameTestContext context, TestSingleplayerContext game) {
		BlockPos pos = new BlockPos(Scale.block(3), Surfaces.PART_Y, Scale.block(1));
		// Spectators may look but not act.
		game.getServer().runCommand("gamemode creative @a");
		look(game, context, "3.5 65 5 180 20");
		shot(context, "before-build");
		context.runOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			int press = -1;

			for (int i = 0; i < sim.entities().size(); i++) {
				press = sim.entities().get(i).name().equals("stub-press") ? i : press;
			}

			// Turned east, straddling the sim chunk border at z = 0.
			// The stand-in knows a single quality.
			sim.push(Action.build(0, press, 3 * 256 + 128, 0 * 256 + 128, 4, 0, 0));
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

	/** Every exhibit, from in front and above, then a few from eye level and close by. */
	private static void review(ClientGameTestContext context, TestSingleplayerContext game) {
		context.runOnClient(mc -> mc.gui.hud.toggle());
		game.getServer().runCommand("execute as @a run throughput gallery");
		context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
		int north = Gallery.get().entities.stream().mapToInt(e -> e.z() >> 8).min().orElse(0);
		inGallery(context, game, "review-eye", "0.5 65 13.5 180 2");

		for (int z = 4, row = 0; z > north - 2; z -= 13, row++) {
			for (int x = -36; x <= 36; x += 24) {
				inGallery(context, game, String.format(Locale.ROOT, "review-%02d-%d", row, (x + 36) / 24), x + " 77 " + z + " 180 48");
			}
		}

		for (String model : new String[] {"assembling-machine-2", "steam-engine", "electric-mining-drill", "stone-furnace", "oil-refinery", "bulk-inserter",
				"locomotive", "gun-turret", "rail-ramp", "straight-rail", "tree-05", "iron-ore", "transport-belt", "lab"}) {
			ChunkData.Entity e = Gallery.get().find(model, 0);

			if (e != null) {
				double back = 1.2 + Math.max(e.width(Gallery.get().protos.get(e.proto())), e.depth(Gallery.get().protos.get(e.proto()))) * 0.75;
				inGallery(context, game, "close-" + model, String.format(Locale.ROOT, "%.2f %.2f %.2f 145 30", e.x() / 256.0 + back * 0.7,
						Surfaces.PART_Y + back * 0.9 - 0.8, e.z() / 256.0 + back * 1.1));
			}
		}

		int middle = (north + 16) / 2;
		distance(context, game, Math.min(32, 14 * Scale.BLOCKS_PER_TILE), "review-top-a", "0 " + (90 + (16 - north) / 2) + " " + middle + " 180 89");
		sleep(400);
		shot(context, "review-top-b");
		report(context, "review");
	}

	private static void gallery(ClientGameTestContext context, TestSingleplayerContext game) {
		context.runOnClient(mc -> mc.gui.hud.toggle());
		game.getServer().runCommand("execute as @a run throughput gallery");
		context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
		inGallery(context, game, "gallery-eye", "0.5 65 13.5 180 5");
		inGallery(context, game, "gallery-items", "0.5 67 7.5 180 40");
		inGallery(context, game, "gallery-measure", "0.5 80 18 180 30");
		report(context, "gallery");

		// The same view at a usual render distance, then a short one from high up:
		// whatever lies beyond it can only come from a distant-terrain mod.
		distance(context, game, 12 * Scale.BLOCKS_PER_TILE, "gallery-far12", "0.5 80 18 180 30");
		distance(context, game, 3 * Scale.BLOCKS_PER_TILE, "gallery-far3", "0.5 120 60 180 40");
		distance(context, game, DISTANCE, "gallery-restored", "0.5 80 18 180 30");
		context.runOnClient(mc -> mc.gui.hud.toggle());
	}

	private static void distance(ClientGameTestContext context, TestSingleplayerContext game, int chunks, String name, String where) {
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(chunks);
			// Otherwise the server goes on sending the old distance.
			mc.options.broadcastOptions();
		});
		game.getServer().runCommand("execute in throughput:gallery run teleport @a " + blocks(where));

		// Not waitForChunksRender: it expects every chunk of the new distance at
		// once, but the server hands them over at its own pace.
		for (int i = 0; i < 10; i++) {
			context.waitTicks(20);
			sleep(300);
		}

		// Whether what is missing in the distance was ever sent.
		String sent = context.computeOnClient(mc -> {
			int cx = mc.player.chunkPosition().x();
			int cz = mc.player.chunkPosition().z();
			int far = 0;

			while (far < 40 && mc.level.getChunkSource().hasChunk(cx, cz - far - 1)) {
				far++;
			}

			return "render distance " + mc.options.getEffectiveRenderDistance() + ", chunks received to the north " + far;
		});
		int server = game.getServer().computeOnServer(s -> s.getPlayerList().getViewDistance());
		Throughput.LOG.info("TEST {}{}: {}, server view distance {}", name, SUFFIX, sent, server);
		shot(context, name);
	}

	private static void inGallery(ClientGameTestContext context, TestSingleplayerContext game, String name, String where) {
		game.getServer().runCommand("execute in throughput:gallery run teleport @a " + blocks(where));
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
		game.getServer().runCommand("throughput open demo#stress=24");
		context.waitTicks(20);
		look(game, context, "-10 90 58 180 45");
		report(context, "stress");
		shot(context, "stress");
	}
}
