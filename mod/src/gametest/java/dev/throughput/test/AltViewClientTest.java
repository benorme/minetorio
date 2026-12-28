package dev.throughput.test;

import dev.throughput.client.AltView;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.AltIcons;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;

/** Switches the Alt view on and off with its key in {@code yard.tps}: marks come, follow what changes, and are gone at once. */
public final class AltViewClientTest implements FabricClientGameTest {
	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void shot(ClientGameTestContext context, String name) {
		context.takeScreenshot(TestScreenshotOptions.of("alt-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		Path yard = Path.of("yard.tps").toAbsolutePath();

		try (InputStream in = AltViewClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("throughput open " + yard);
			game.getServer().runCommand("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			game.getServer().runCommand("gamemode spectator @a");
			game.getServer().runCommand("execute in throughput:surface_0 run teleport @a 14 72 8 135 35");
			context.waitTicks(20);
			game.getConnection().waitForChunksRender();
			check(context.computeOnClient(mc -> !AltView.on() && AltIcons.INSTANCE.drawn() == 0 && AltView.questions() == 0), "off at first, and nothing asked");
			shot(context, "off");

			context.getInput().pressKey(o -> AltView.KEY);
			context.waitFor(mc -> AltView.on() && AltView.settled());
			context.waitTicks(3);
			check(context.computeOnClient(mc -> AltIcons.INSTANCE.drawn() > 0), "a press shows marks");
			shot(context, "on");

			long asked = context.computeOnClient(mc -> AltView.questions());
			context.waitTicks(100);
			long more = context.computeOnClient(mc -> AltView.questions()) - asked;
			check(more > 0 && more <= 500, "asked " + more + " times in five seconds");

			context.getInput().pressKey(o -> AltView.KEY);
			context.waitTicks(3);
			check(context.computeOnClient(mc -> !AltView.on() && AltIcons.INSTANCE.drawn() == 0 && AltIcons.INSTANCE.millis() == 0), "another press takes them away");
			asked = context.computeOnClient(mc -> AltView.questions());
			context.waitTicks(40);
			check(asked == context.computeOnClient(mc -> AltView.questions()), "nothing is asked while it is off");
		}
	}
}
