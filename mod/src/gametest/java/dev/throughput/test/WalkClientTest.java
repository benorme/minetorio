package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Gallery;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.phys.Vec3;

/**
 * Walks into every machine of the gallery from all four sides, a lane to each block of its width, falls into whatever is open, and walks back out:
 * nobody may end up inside of something, and everybody has to get away again. By the game's own rules of walking, with the player's own body.
 * Also says what a step costs in there, against machines that are whole blocks. That takes eight minutes on a machine without a graphics chip, so
 * among other tests it walks into one of ten; all of them with {@code -Ponly=WalkClientTest}.
 */
public final class WalkClientTest implements FabricClientGameTest {
	private static final double STEP = 0.2;
	/** As high as one jumps. */
	private static final double JUMP = 1.25;
	private static final int FEW = 10;
	private static final int[][] WAYS = {{0, 1}, {0, -1}, {1, 0}, {-1, 0}};

	private final List<String> wrong = new ArrayList<>();
	private long steps;
	private long nanos;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		context.runOnClient(mc -> mc.options.renderDistance().set(8));

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			g.getServer().runCommand("gamemode creative @a");
			g.getServer().runCommand("execute as @a run throughput gallery");
			context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
			int every = System.getProperty("throughput.test.only", "").equals("WalkClientTest") ? 1 : FEW;
			int stand = 0;
			int walked = 0;
			double[] cost = new double[2];

			for (ChunkData.Entity e : Gallery.get().entities) {
				Protos.EntityProto p = Gallery.get().protos.get(e.proto());

				if (e.dir() != 0 || stand++ % every != 0) {
					continue;
				}

				double x = Scale.blocks(e.x() / 256.0);
				double z = Scale.blocks(e.z() / 256.0);
				g.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:gallery run teleport @a %.3f %d %.3f", x, Surfaces.PART_Y + 24, z));
				context.waitTicks(6);
				walked++;
				// The first time over makes the shapes be worked out, which is done aside.
				context.runOnClient(mc -> walk(mc, p, e, true));
				context.waitTicks(4);
				this.wrong.removeIf(w -> w.startsWith(p.name() + " "));
				context.runOnClient(mc -> {
					for (int k = 0; k < 2; k++) {
						var finder = PartBlock.client;

						if (k == 1) {
							PartBlock.client = l -> null;
						}

						this.steps = this.nanos = 0;
						walk(mc, p, e, k == 0);
						walk(mc, p, e, false);
						PartBlock.client = finder;
						cost[k] += this.nanos / 1000.0 / Math.max(1, this.steps);
					}
				});
			}

			Throughput.LOG.info(String.format(Locale.ROOT, "WALK %d machines; a step in and around one costs %.1f microseconds, %.1f if they were whole blocks", walked, cost[0] / walked, cost[1] / walked));

			if (walked < 300 / every || !this.wrong.isEmpty()) {
				this.wrong.forEach(w -> Throughput.LOG.error("WALK {}", w));
				throw new AssertionError(walked + " machines walked into, wrong: " + this.wrong);
			}
		}
	}

	private void walk(Minecraft mc, Protos.EntityProto p, ChunkData.Entity e, boolean strict) {
		LocalPlayer body = mc.player;
		Vec3 home = body.position();
		double x0 = Scale.block(e.minX(p));
		double z0 = Scale.block(e.minZ(p));
		int w = Scale.block(e.width(p));
		int d = Scale.block(e.depth(p));

		for (int[] way : WAYS) {
			boolean along = way[0] == 0;
			int lanes = along ? w : d;
			int length = along ? d : w;

			for (int lane = 0; lane < lanes; lane++) {
				double x = along ? x0 + lane + 0.5 : way[0] > 0 ? x0 - 1.5 : x0 + w + 1.5;
				double z = !along ? z0 + lane + 0.5 : way[1] > 0 ? z0 - 1.5 : z0 + d + 1.5;
				body.setPos(x, Surfaces.PART_Y, z);

				// Another machine stands there.
				if (!free(mc, body)) {
					continue;
				}

				// In as far as the middle, up what one can jump, and left to fall there.
				go(mc, body, way[0], way[1], (int) ((length / 2.0 + 1.5) / STEP));
				String at = String.format(Locale.ROOT, "%s way %d %d lane %d, at %.2f %.2f %.2f from its corner", p.name(), way[0], way[1], lane, body.getX() - x0, body.getY() - Surfaces.PART_Y, body.getZ() - z0);

				if (strict && !free(mc, body)) {
					this.wrong.add(at + ": inside of something");
					continue;
				}

				boolean away = false;

				for (int[] back : new int[][] {{-way[0], -way[1]}, {way[1], way[0]}, {-way[1], -way[0]}, way}) {
					Vec3 stood = body.position();
					away = go(mc, body, back[0], back[1], (int) ((Math.max(w, d) + 3) / STEP)) && out(body, x0, z0, w, d);

					if (away) {
						break;
					}

					body.setPos(stood);
				}

				if (strict && !away) {
					this.wrong.add(at + ": no way back out");
				}
			}
		}

		body.setPos(home);
		body.setDeltaMovement(Vec3.ZERO);
	}

	private static boolean out(LocalPlayer body, double x0, double z0, int w, int d) {
		return body.getX() < x0 || body.getZ() < z0 || body.getX() > x0 + w || body.getZ() > z0 + d;
	}

	private static boolean free(Minecraft mc, LocalPlayer body) {
		return mc.level.noCollision(body, body.getBoundingBox().deflate(1.0e-3));
	}

	/** So many steps one way; where a wall is, a jump over it if that is enough. */
	private boolean go(Minecraft mc, LocalPlayer body, int dx, int dz, int steps) {
		for (int i = 0; i < steps; i++) {
			Vec3 before = body.position();
			step(body, new Vec3(dx * STEP, 0, dz * STEP));

			if (body.position().subtract(before).horizontalDistance() < STEP / 4) {
				step(body, new Vec3(0, JUMP, 0));

				for (int k = 0; k < 4; k++) {
					step(body, new Vec3(dx * STEP, 0, dz * STEP));
				}
			}

			for (int k = 0; k < 3; k++) {
				step(body, new Vec3(0, -0.4, 0));
			}
		}

		return true;
	}

	private void step(LocalPlayer body, Vec3 by) {
		long from = System.nanoTime();
		body.move(MoverType.SELF, by);
		this.nanos += System.nanoTime() - from;
		this.steps++;
	}
}
