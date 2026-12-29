package dev.throughput.test;

import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Layout;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPlan;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.util.Mth;

/** How track is laid, one picture a tick, for whoever wants to see it: {@code -Ponly=LayingFilm}. */
public final class LayingFilm implements FabricClientGameTest {
	/** How long it takes to get there, in ticks; where one stands and looks to, in tiles; how high one's eyes are, in blocks; and whether one clicks then. */
	private record Move(int ticks, double x, double z, double up, double atX, double atZ, boolean click) {
	}

	private static final Move[] MOVES = {
			new Move(1, 1, 21, 4, 1, 19, false), new Move(20, 1, 21, 4, 1, 19, true),
			// Straight on, further and further.
			new Move(60, 1, 21, 6, 1, 12, false), new Move(10, 1, 21, 6, 1, 12, false),
			// To the right, over to the left, and back again.
			new Move(50, 1, 21, 6, 8, 13.5, false), new Move(70, 1, 21, 6, -6, 13.5, false), new Move(50, 1, 21, 6, 1, 12, false), new Move(12, 1, 21, 6, 1, 12, true),
			// Along with it, and round to the right.
			new Move(40, 0, 15, 6, 2, 6, false), new Move(40, 0, 14, 6, 6, 5.5, false), new Move(16, 0, 14, 6, 6, 5.5, true),
			// It keeps going the way it points, past what stands in the way.
			new Move(50, 3, 7, 7, 10, 0, false), new Move(60, 3, 4, 7, 8.5, -4, false), new Move(16, 3, 4, 7, 8.5, -4, true),
			// Past the crate at 8, -11, and on beyond it.
			new Move(60, 7, -3, 7, 12, -13, false), new Move(16, 7, -3, 7, 12, -13, true),
			new Move(50, 10, -11, 7, 13, -20, false), new Move(16, 10, -11, 7, 13, -20, true), new Move(40, 8, -8, 9, 12, -16, false),
	};

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		Path file = Path.of("laying-film.tps").toAbsolutePath();

		try (InputStream in = LayingFilm.class.getResourceAsStream("/track.tps")) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			g.getServer().runCommand("gamemode creative @a");
			g.getServer().runCommand("time set noon");
			g.getServer().runCommand("throughput open " + file);
			g.getServer().runCommand("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			g.getServer().runCommand("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"tie-stock\"] 60");
			context.runOnClient(mc -> {
				mc.player.getInventory().setSelectedSlot(0);
				mc.player.getAbilities().flying = true;
				mc.player.onUpdateAbilities();
			});
			context.getInput().resizeWindow(1280, 720);
			Move was = MOVES[0];
			stand(context, was, was, 1);
			context.waitTicks(20);

			// The line is to lead north, whichever way another test in this game has left the rail in hand.
			for (int i = 0; i < 4 && context.computeOnClient(mc -> Interaction.ghost(mc) == null || (Interaction.ghost(mc).dir() & 7) != 0); i++) {
				context.getInput().pressKey(Interaction.ROTATE);
				context.waitTicks(3);
			}

			g.getConnection().waitForChunksRender();
			context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
			int picture = 0;
			int laid = 0;
			TrackPlan.End end = null;
			int before = g.getServer().computeOnServer(s -> SimHost.active().stats().entities());

			for (Move m : MOVES) {
				for (int i = 1; i <= m.ticks; i++) {
					double part = (double) i / m.ticks;
					stand(context, was, m, part * part * (3 - 2 * part));

					if (i == m.ticks && m.click) {
						List<TrackPlan.Piece> way = context.computeOnClient(Interaction::track);

						if (laid > 0) {
							check(!way.isEmpty(), "track is shown on the way to " + m + ", after " + laid);
							check(end == null || end.equals(way.getFirst().from()), "from where the last ended, " + end + ": " + way);
							end = way.getLast().to();
							// A bend is five tiles long, so the best way may well end a few beside it.
							check(end.from(m.atX * Layout.FX, m.atZ * Layout.FX) < 4 * Layout.FX, "it leads to the crosshair, " + m + ": " + end);
						}

						laid += Math.max(1, way.size());
						context.getInput().pressKey(o -> o.keyUse);
					}

					context.waitTicks(1);
					context.takeScreenshot(TestScreenshotOptions.of(String.format("film-%04d", picture++)).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
				}

				was = m;
			}

			check(laid >= 11, "ten pieces follow the first: " + laid);
			int lie = g.getServer().computeOnServer(s -> SimHost.active().stats().entities()) - before;
			check(lie == laid, laid + " were laid, " + lie + " lie there");
		}
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void stand(ClientGameTestContext context, Move a, Move b, double part) {
		context.runOnClient(mc -> {
			double x = Scale.blocks(Mth.lerp(part, a.x, b.x));
			double z = Scale.blocks(Mth.lerp(part, a.z, b.z));
			double up = Mth.lerp(part, a.up, b.up);
			double east = Scale.blocks(Mth.lerp(part, a.atX, b.atX)) - x;
			double south = Scale.blocks(Mth.lerp(part, a.atZ, b.atZ)) - z;
			mc.player.setPos(x, Surfaces.PART_Y + up - mc.player.getEyeHeight(), z);
			mc.player.setDeltaMovement(0, 0, 0);
			mc.player.setYRot((float) Math.toDegrees(Math.atan2(-east, south)));
			mc.player.setXRot((float) Math.toDegrees(Math.atan2(up, Math.hypot(east, south))));
			mc.player.setOldPosAndRot();
		});
	}
}
