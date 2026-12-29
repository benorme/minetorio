package dev.throughput.test;

import dev.throughput.client.ThroughputClient;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.core.BlockPos;

/**
 * Photographs the winding belt of every tier in the gallery, from above, from the side and from inside a bend, and
 * where it meets a splitter and comes out of the ground.
 * Whether bends close is measured from the models, by {@code art/field/joints.py}; this shows them in the game.
 * Only when {@code -Ponly=} names it.
 */
public final class BeltBendsTest implements FabricClientGameTest {
	private static final int TIERS = 4;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		int fov = context.computeOnClient(mc -> mc.options.fov().get());
		double effect = context.computeOnClient(mc -> mc.options.fovEffectScale().get());

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("gamemode spectator @a");
			context.runOnClient(mc -> {
				mc.gui.hud.toggle();
				mc.options.fov().set(50);
				mc.options.fovEffectScale().set(0.0);
			});
			game.getServer().runCommand("execute as @a run throughput gallery");
			context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
			var windings = Gallery.get().windings();

			if (windings.size() != TIERS) {
				throw new AssertionError("belts that wind: " + windings.keySet());
			}

			windings.forEach((name, at) -> {
				view(context, game, name + "-above", at, 3, 9.4, 1.5, 180, 90);
				view(context, game, name + "-side", at, 3.25, 2.6, 4.4, 166, 36);
				view(context, game, name + "-inside", at, 2.3, 2.6, 1.9, 150, 38);
				view(context, game, name + "-splitter", at, 5.4, 3.4, 4.3, 144, 34);
				view(context, game, name + "-underground", at, -0.4, 3, 4.3, -147, 34);
			});
			// The next test may want to see the small map, which goes with all else that lies over the world.
			context.runOnClient(mc -> {
				mc.gui.hud.toggle();
				mc.options.fov().set(fov);
				mc.options.fovEffectScale().set(effect);
			});
		}
	}

	/** From tiles east and south of the corner, and blocks above the ground. */
	private static void view(ClientGameTestContext context, TestSingleplayerContext game, String name, BlockPos at, double x, double y, double z, int yaw, int pitch) {
		double eyes = context.computeOnClient(mc -> (double) mc.player.getEyeHeight());
		game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:gallery run teleport @a %.3f %.3f %.3f %d %d", Scale.blocks(at.getX() + x),
				Surfaces.PART_Y + y - eyes, Scale.blocks(at.getZ() + z), yaw, pitch));
		context.waitTicks(4);
		game.getConnection().waitForChunksRender();
		context.takeScreenshot(TestScreenshotOptions.of("bend-" + name).withSize(1200, 880).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}
}
