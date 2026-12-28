package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import javax.imageio.ImageIO;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.world.level.storage.LevelResource;

/**
 * What lies past the loaded chunks, with Distant Horizons in {@code -Pmods=} and
 * without: no planet may begin as a sea. And a world whose factory this version
 * cannot read. With a factory given by {@code -Pfar=}; does nothing otherwise.
 */
public final class FarLandClientTest implements FabricClientGameTest {
	private record Spot(String name, String surface, int x, int y, int z, int yaw, int pitch) {
	}

	private static final Spot[] SPOTS = {
		new Spot("vulcanus-low", "vulcanus", 240, 75, 76, 180, 18),
		new Spot("vulcanus-above", "vulcanus", 240, 135, 128, 180, 25),
		new Spot("vulcanus-rocks", "vulcanus", -1140, 75, 854, 180, 28),
		new Spot("fulgora-low", "fulgora", -1680, 75, 328, 180, 18),
		new Spot("platform", "platform-1", -48, 135, 128, 180, 40),
		new Spot("nauvis-above", "nauvis", 0, 140, 0, 180, 15),
		new Spot("nauvis-lake", "nauvis", -2374, 62, 764, 180, 5),
		// A far jump within a planet: what is between the loaded chunks and the far land comes last.
		new Spot("nauvis-jump", "nauvis", -210, 80, 1310, 180, 20),
	};

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	/** All of it is looked at before it fails. */
	private final List<String> wrong = new ArrayList<>();

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.far");

		if (factory == null) {
			return;
		}

		this.context = context;
		List<String> which = Arrays.stream(System.getProperty("throughput.test.which", "").split(",")).filter(s -> !s.isBlank()).toList();
		boolean with = FabricLoader.getInstance().isModLoaded("distanthorizons");
		Throughput.LOG.info("FAR Distant Horizons is {}", with ? "there" : "not there");
		context.runOnClient(mc -> mc.options.renderDistance().set(8));
		TestWorldSave save;
		Path file;

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			file = g.getServer().computeOnServer(s -> s.getWorldPath(LevelResource.ROOT).resolve("throughput").resolve("core.tps"));
			command("gamemode spectator @a");
			command("throughput open " + factory);
			context.runOnClient(mc -> mc.gui.hud.toggle());
			context.waitTicks(20);
			Map<String, Double> blue = new TreeMap<>();

			for (Spot s : SPOTS) {
				if (!which.isEmpty() && !which.contains(s.name)) {
					continue;
				}

				int surface = g.getServer().computeOnServer(x -> SimHost.active().protos().surfaces.stream().map(p -> p.name()).toList().indexOf(s.surface));
				command(String.format(Locale.ROOT, "execute in %s run tp @a %d %d %d %d %d", Surfaces.dimension(surface).identifier(), s.x, s.y, s.z, s.yaw, s.pitch));
				context.waitFor(mc -> Surfaces.of(mc.level) == surface, 400);

				for (int wait : s.name.endsWith("jump") ? new int[] {60, 200, 400, 800} : new int[] {60, 200, 400}) {
					context.waitTicks(wait);
					Path shot = context.takeScreenshot(TestScreenshotOptions.of("far-" + (with ? "with" : "without") + "-" + s.name + "-" + wait).withSize(1600, 900));
					blue.merge(s.name, blue(shot), Math::max);
				}
			}

			context.runOnClient(mc -> mc.gui.hud.toggle());
			Throughput.LOG.info("FAR share of the picture that is the blue of water, at most: {}", blue);

			// Nothing on Vulcanus has that colour, nor anything in space.
			for (String s : new String[] {"vulcanus-low", "vulcanus-above", "vulcanus-rocks", "platform"}) {
				if (blue.getOrDefault(s, 0.0) >= 0.0005) {
					this.wrong.add(String.format(Locale.ROOT, "%s: %.2f %% of the picture is sea", s, blue.get(s) * 100));
				}
			}
		}

		unreadable(save, file, factory);
		check(this.wrong.isEmpty(), String.join("; ", this.wrong));
		Throughput.LOG.info("FAR all well");
	}

	/** Share of a picture in the flat colour that far water has, by day or by night. */
	private static double blue(Path picture) {
		try {
			BufferedImage im = ImageIO.read(picture.toFile());
			int n = 0;

			for (int y = 0; y < im.getHeight(); y++) {
				for (int x = 0; x < im.getWidth(); x++) {
					int c = im.getRGB(x, y);
					int r = c >> 16 & 255;
					int g = c >> 8 & 255;
					int b = c & 255;
					n += near(r, g, b, 39, 78, 104) || near(r, g, b, 15, 36, 71) ? 1 : 0;
				}
			}

			return n / (double) (im.getWidth() * im.getHeight());
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private static boolean near(int r, int g, int b, int toR, int toG, int toB) {
		return Math.abs(r - toR) < 9 && Math.abs(g - toG) < 9 && Math.abs(b - toB) < 9;
	}

	/** A world saved by another version: whoever joins is told, nothing runs, and nothing is written over it. */
	private void unreadable(TestWorldSave save, Path file, String factory) {
		try {
			byte[] bytes = Files.readAllBytes(file);
			ByteBuffer b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
			b.putInt(4, b.getInt(4) - 1);
			Files.write(file, bytes);

			try (TestSingleplayerContext g = save.open()) {
				this.game = g;
				this.context.waitTicks(40);
				expect(g.getServer().computeOnServer(s -> SimHost.active() == null), "a factory of another version must not run");
				String why = g.getServer().computeOnServer(s -> SimHost.unopened());
				expect(why != null && why.contains("another version"), "and why is said: " + why);
				this.context.takeScreenshot(TestScreenshotOptions.of("far-unreadable").withSize(1600, 900));

				for (String how : new String[] {"open ", "start "}) {
					command("throughput " + how + factory);
					this.context.waitTicks(20);
					expect(g.getServer().computeOnServer(s -> SimHost.active() == null), "nor may another take its place by /throughput " + how);
				}
			}

			expect(Arrays.equals(bytes, Files.readAllBytes(file)), "the save must be left as it was");
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void command(String line) {
		this.game.getServer().runCommand(line);
	}

	private void expect(boolean is, String what) {
		if (!is) {
			this.wrong.add(what);
		}
	}

	private static void check(boolean is, String what) {
		if (!is) {
			throw new AssertionError(what);
		}
	}
}
