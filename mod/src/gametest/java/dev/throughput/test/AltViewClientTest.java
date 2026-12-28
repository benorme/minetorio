package dev.throughput.test;

import dev.throughput.client.AltView;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.AltIcons;
import dev.throughput.world.Surfaces;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import javax.imageio.ImageIO;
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

	private static Path shot(ClientGameTestContext context, String name) {
		return context.takeScreenshot(TestScreenshotOptions.of("alt-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Pixels in the colour of the letters on the marks: whatever lay over them would darken them all. */
	private static int letters(Path picture) {
		try {
			BufferedImage i = ImageIO.read(picture.toFile());
			return (int) Arrays.stream(i.getRGB(0, 0, i.getWidth(), i.getHeight(), null, 0, i.getWidth()))
					.filter(c -> Math.abs((c >> 16 & 255) - 0xE8) <= 8 && Math.abs((c >> 8 & 255) - 0xE4) <= 8 && Math.abs((c & 255) - 0xD8) <= 8).count();
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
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
			int before = letters(shot(context, "off"));

			context.getInput().pressKey(o -> AltView.KEY);
			context.waitFor(mc -> AltView.on() && AltView.settled());
			context.waitTicks(3);
			check(context.computeOnClient(mc -> AltIcons.INSTANCE.drawn() > 0), "a press shows marks");
			int letters = letters(shot(context, "on"));
			check(letters > before + 100, "the letters lie over the dark spots: " + letters + " pixels of theirs, " + before + " without marks");

			long asked = context.computeOnClient(mc -> AltView.questions());
			context.waitTicks(100);
			long more = context.computeOnClient(mc -> AltView.questions()) - asked;
			check(more > 0 && more <= 500, "asked " + more + " times in five seconds");

			// The machines are ninety blocks off: beyond the land there is at first, and well within it then.
			int far = context.computeOnClient(mc -> mc.options.renderDistance().get());
			context.runOnClient(mc -> mc.options.renderDistance().set(2));
			game.getServer().runCommand("execute in throughput:surface_0 run teleport @a 14 80 100 180 12");
			context.waitTicks(100);
			context.waitFor(mc -> AltView.settled());
			context.waitTicks(3);
			shot(context, "no-land");
			int hang = context.computeOnClient(mc -> AltIcons.INSTANCE.drawn());
			check(hang == 0, hang + " pictures hang where there is no land");
			context.runOnClient(mc -> {
				mc.options.renderDistance().set(10);
				// The server has to know as well.
				mc.options.broadcastOptions();
			});
			context.waitFor(mc -> AltIcons.INSTANCE.drawn() > 0, 1200);
			context.waitTicks(100);
			shot(context, "land");
			context.runOnClient(mc -> {
				mc.options.renderDistance().set(far);
				mc.options.broadcastOptions();
			});

			context.getInput().pressKey(o -> AltView.KEY);
			context.waitTicks(3);
			check(context.computeOnClient(mc -> !AltView.on() && AltIcons.INSTANCE.drawn() == 0 && AltIcons.INSTANCE.millis() == 0), "another press takes them away");
			asked = context.computeOnClient(mc -> AltView.questions());
			context.waitTicks(40);
			check(asked == context.computeOnClient(mc -> AltView.questions()), "nothing is asked while it is off");
		}
	}
}
