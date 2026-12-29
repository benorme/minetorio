package dev.throughput.test;

import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.Running;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.core.BlockPos;

/** Looks at the bars in the menus of a drill and a bench while they work ({@code bars.tps}, written by tp-ffi's tests): a row of pictures of each. */
public final class BarsClientTest implements FabricClientGameTest {
	private static final int PICTURES = 8;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		Path file = Path.of("bars.tps").toAbsolutePath();

		try (InputStream in = BarsClientTest.class.getResourceAsStream("/bars.tps")) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("gamemode survival @a");
			game.getServer().runCommand("throughput open " + file);
			game.getServer().runCommand("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			look(context, game, "drill", 0, 1);
			look(context, game, "bench", 2, 7);
		}
	}

	private static void look(ClientGameTestContext context, TestSingleplayerContext game, String name, int id, int x) {
		BlockPos at = new BlockPos(Scale.block(x), Surfaces.PART_Y, Scale.block(-6));
		game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f 65 %.2f facing %.2f %.2f %.2f",
				Scale.blocks(x + 0.5), Scale.blocks(-3.5), at.getX() + Scale.blocks(0.5), at.getY() + 0.5, at.getZ() + Scale.blocks(0.5)));
		context.waitTicks(5);
		game.getConnection().waitForChunksRender();
		context.waitFor(mc -> Interaction.target() != null && Interaction.target().entity().id() == id);
		context.getInput().pressKey(o -> o.keyUse);
		context.waitFor(mc -> mc.gui.screen() instanceof SimScreen);
		// Away from the recipe, whose words would cover the bar.
		context.getInput().setCursorPos(0, 0);
		context.waitTicks(4);

		for (int i = 1; i <= PICTURES; i++) {
			EntityDetail d = SimHost.active().entity(id);
			System.out.printf(Locale.ROOT, "BARS %s %d: job %.3f, bonus %.3f by the core just before%n", name, i, d.progress() / 65535.0, d.bonusProgress() / 10000.0);
			context.takeScreenshot(TestScreenshotOptions.of("bars-" + name + "-" + i).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		}

		if (name.equals("bench")) {
			empties(context);
		}

		context.runOnClient(mc -> mc.gui.screen().onClose());
		context.waitFor(mc -> mc.gui.screen() == null);
	}

	/** The free piece is there in the very picture in which its bar empties: seven times, looked at after every picture. */
	private static void empties(ClientGameTestContext context) {
		double[] before = null;
		int seen = 0;

		for (int k = 0; k < 1200 && seen < 7; k++) {
			context.waitTick();
			double[] now = context.computeOnClient(mc -> {
				EntityDetail d = ((SimScreen) mc.gui.screen()).shown();
				double at = ThroughputClient.sim().simTime();
				return new double[] {Running.job(d, at), Running.bonus(d, at), d.inventory(Layout.ROLE_OUTPUT).slots().stream().mapToInt(EntityDetail.Slot::count).sum()};
			});

			if (before != null && now[1] < before[1] - 0.5) {
				seen++;
				int jobs = now[0] < before[0] ? 1 : 0;
				System.out.printf(Locale.ROOT, "BARS free piece: job %.3f to %.3f, bonus %.3f to %.3f, output %.0f to %.0f%n", before[0], now[0], before[1], now[1], before[2], now[2]);

				if (now[2] != before[2] + jobs + 1) {
					throw new AssertionError("the bar of the bonus emptied without its piece");
				}
			} else if (before != null && now[2] > before[2] + 1) {
				throw new AssertionError("a free piece came while its bar stood at " + now[1]);
			}

			before = now;
		}

		if (seen < 7) {
			throw new AssertionError("only " + seen + " free pieces");
		}
	}
}
