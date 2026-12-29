package dev.throughput.test;

import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.sim.Action;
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

/** The cables one sees are those there are: when a pole comes, when it goes, and when one of the two is behind one's back. */
public final class PolesClientTest implements FabricClientGameTest {
	/** Corners of one cable: eight pieces, two ribbons, both faces. */
	private static final int CABLE = 8 * 2 * 8;
	private static final int OWN_FORCE = 255;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		Path yard = Path.of("poles-yard.tps").toAbsolutePath();

		try (InputStream in = PolesClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			g.getServer().runCommand("throughput open " + yard);
			g.getServer().runCommand("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			command("gamemode spectator @a");
			// From above and beside the seam between four of the core's chunks.
			look(64, 36, 92, 64, 66);
			cables("before anything stands", 0);
			build(52, 60);
			cables("one pole", 0);
			build(74, 60);
			cables("a second one in the next chunk", 1);
			build(62, 78);
			cables("a third one, which gets one to the nearer of two that are joined", 2);
			picture("three");
			take(62, 78);
			cables("the third one gone", 1);
			take(74, 60);
			cables("the newer one gone, whose cable the older one draws", 0);
			build(74, 60);
			cables("there again", 1);
			take(52, 60);
			cables("the older one gone", 0);
			build(52, 60);
			cables("and there again", 1);
			// The cable is drawn by the older pole, at 74. Now that one is behind one's back.
			look(66, 6, 60, 40, 60);
			cables("with the pole that draws it out of sight", 1);
			picture("behind");
			look(66, 6, 84, 66, 130);
			cables("with both out of sight", 0);
		}
	}

	private int drawn() {
		return this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.wiresInView()) / CABLE;
	}

	private void cables(String when, int want) {
		this.context.waitTicks(20);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(5);
		int there = this.game.getServer().computeOnServer(s -> {
			int n = 0;

			for (int cz = 0; cz < 4; cz++) {
				for (int cx = 0; cx < 4; cx++) {
					for (var w : SimHost.active().chunk(0, cx, cz).data().wires) {
						n += w.own() ? 1 : 0;
					}
				}
			}

			return n;
		});

		if (drawn() != want) {
			picture("wrong");
			throw new AssertionError(when + ": expected " + want + " cables on screen, got " + drawn() + ", and the host has " + there);
		}
	}

	private void picture(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("poles-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Stands somewhere, so many blocks over the ground, and looks at a place on it; in tiles. */
	private void look(double x, double up, double z, double atX, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Surfaces.PART_Y + up,
				Scale.blocks(z), Scale.blocks(atX), (double) Surfaces.PART_Y, Scale.blocks(atZ)));
		this.context.waitTicks(5);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void build(int x, int z) {
		this.game.getServer().runOnServer(s -> {
			SimHost h = SimHost.active();
			int pole = 0;

			while (!h.protos().entity(pole).name().equals("mast-long")) {
				pole++;
			}

			h.tell(Action.build(0, pole, x * 256 + 128, z * 256 + 128, 0, h.protos().baseQuality, OWN_FORCE));
		});
	}

	private void take(int x, int z) {
		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.mine(SimHost.active().at(0, x, z).id())));
	}
}
