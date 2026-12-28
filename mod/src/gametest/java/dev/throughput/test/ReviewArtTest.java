package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.BakedTpModel;
import dev.throughput.client.render.Models;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Gallery;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.world.phys.Vec3;

/**
 * Photographs designs under review, packed by {@code review_art.py} and given with
 * {@code -Part=}, and logs where the camera stood so that the art's own previewer
 * can draw the same view. Does nothing otherwise.
 */
public final class ReviewArtTest implements FabricClientGameTest {
	@Override
	public void runTest(ClientGameTestContext context) {
		List<String> names = ModelInfo.families().getOrDefault("review", List.of());

		if (names.isEmpty()) {
			return;
		}

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("gamemode spectator @a");
			context.runOnClient(mc -> {
				mc.gui.hud.toggle();
				mc.options.fov().set(70);
				// Flying would widen the view.
				mc.options.fovEffectScale().set(0.0);
			});
			game.getServer().runCommand("execute as @a run throughput gallery");
			context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);

			for (String name : names) {
				for (ChunkData.Entity e : Gallery.get().entities) {
					Protos.EntityProto p = Gallery.get().protos.get(e.proto());

					if (p.name().equals(name) && (e.dir() == 0 || e.dir() == 4)) {
						view(context, game, name, e, p);
					}
				}
			}
		}
	}

	private static void view(ClientGameTestContext context, TestSingleplayerContext game, String name, ChunkData.Entity e, Protos.EntityProto p) {
		String cost = context.computeOnClient(mc -> {
			long start = System.nanoTime();
			BakedTpModel m = Models.current().get(p);
			StringBuilder cuts = new StringBuilder();

			for (float t : new float[] {0.05f, 0.07f, 0.1f, 0.15f, 9}) {
				cuts.append(String.format(Locale.ROOT, " %.2f:%d", t, m.cost(e.shape(), t)[2]));
			}

			int[] c = m.cost(e.shape(), 9);
			int moving = 0;

			for (int i = 0; i < m.model.parts().size(); i++) {
				moving += m.dynamicQuads(i).length * 4;
			}

			int raw = m.model.parts().stream().filter(k -> k.dynamic()).mapToInt(k -> k.quads().size() * 4).sum();
			return String.format(Locale.ROOT, "still %d whole, %d on tiles, darkened by tolerance%s, lit %d; moving %d, %d; %.1f ms", c[0], c[1], cuts, c[3], raw, moving,
					(System.nanoTime() - start) / 1e6);
		});
		Throughput.LOG.info("REVIEW cost {} {}: {}", name, e.shape(), cost);
		double size = Math.max(p.w(), Math.max(p.h(), ModelInfo.of(name).height()));

		for (int side = 0; side < 2; side++) {
			// From the south-east, then the north-west.
			int s = side == 0 ? 1 : -1;
			double back = size * 0.85 + 0.6; // In tiles, like all of this.
			game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:gallery run teleport @a %.3f %.3f %.3f %d 28", Scale.blocks(e.x() / 256.0 + s * back),
					Surfaces.PART_Y + Scale.blocks(size * 1.05 + 0.2), Scale.blocks(e.z() / 256.0 + s * back), side == 0 ? 135 : -45));
			context.waitTicks(4);
			game.getConnection().waitForChunksRender();
			String shot = String.format(Locale.ROOT, "%s-%d%s-%s", name, e.shape(), e.dir() == 0 ? "" : "-east", side == 0 ? "se" : "nw");
			String eye = context.computeOnClient(mc -> {
				Vec3 at = mc.gameRenderer.mainCamera().position();
				return String.format(Locale.ROOT, "%.4f %.4f %.4f %.2f %.2f", Scale.tiles(at.x) - e.minX(p), Scale.tiles(at.y - Surfaces.PART_Y),
						Scale.tiles(at.z) - e.minZ(p), mc.player.getYRot(),
						mc.player.getXRot());
			});
			Throughput.LOG.info("REVIEW shot {} {} {} {} {}", shot, name, e.shape(), e.dir(), eye);
			context.takeScreenshot(TestScreenshotOptions.of(shot).withSize(900, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		}
	}
}
