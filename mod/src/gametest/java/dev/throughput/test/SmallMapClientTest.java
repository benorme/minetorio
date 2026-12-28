package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.map.FreeMouse;
import dev.throughput.client.map.SmallMap;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.Layout;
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
import net.minecraft.client.KeyMapping;

/**
 * The small map over {@code yard.tps} and over a world of the game's own: what it shows, what it leaves out,
 * and how often it asks. {@code -Pmap=<file.tps>} photographs it over that factory as well.
 */
public final class SmallMapClientTest implements FabricClientGameTest {
	/** Where to look at the real one from: tiles. */
	private static final int[][] PLACES = {{-126, -477}, {-208, 180}, {-528, -44}, {-190, -300}};

	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		// The game's messages lie over the same corner.
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.context.waitTick();
		this.context.takeScreenshot(TestScreenshotOptions.of("map-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private int at(int x, int z) {
		return this.context.computeOnClient(mc -> SmallMap.at(x, z));
	}

	private void settle() {
		this.context.waitTicks(25);
		this.context.waitFor(mc -> SmallMap.settled());
		this.context.waitTicks(2);
	}

	private void go(double x, int up, double z) {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f 135 35", Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z)));
		settle();
		this.game.getConnection().waitForChunksRender();
	}

	private void open(String file) {
		command("throughput open " + file);
		// By its number: the first surface of a real factory has a name.
		command("execute in throughput:surface_0 run teleport @a 0 " + (Surfaces.PART_Y + 35) + " 0");
		// The large one takes its time.
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 2400);
		command("gamemode creative @a");
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);
		Path yard = Path.of("yard.tps").toAbsolutePath();

		try (InputStream in = SmallMapClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			open(yard.toString());
			yard();
		}

		String real = System.getProperty("throughput.test.map");

		if (real != null) {
			try (TestSingleplayerContext g = context.worldBuilder().create()) {
				this.game = g;
				open(real);
				real();
			}
		}

		try (TestSingleplayerContext g = context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> w.setSeed("throughput")).create()) {
			this.game = g;
			ordinary();
		}
	}

	private void yard() {
		go(7, 12, 4);
		int unseen = at(9 * Layout.CHUNK, 0);
		// A tile with a machine on it, and one beside it without.
		int[] found = this.context.computeOnClient(mc -> {
			SimClient.Statics s = ThroughputClient.sim().chunk(0, 0, 0);

			for (int i = 0; i < s.coverage().length - 1; i++) {
				if (s.coverage()[i] != 0 && s.coverage()[i + 1] == 0 && s.ore()[i + 1] == 0 && i % Layout.CHUNK < Layout.CHUNK - 1) {
					return new int[] {i % Layout.CHUNK, i / Layout.CHUNK, s.entities()[s.coverage()[i] - 1].id()};
				}
			}

			throw new AssertionError("no machine in the yard");
		});
		int machine = at(found[0], found[1]);
		int ground = at(found[0] + 1, found[1]);
		check(machine != 0 && ground != 0 && machine != ground, "a machine stands out from the ground");
		check(unseen == 0, "nothing is shown of land that nobody has seen");
		shot("yard");

		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.mine(found[2])));
		settle();
		check(at(found[0], found[1]) != machine, "what is taken away is gone from the map");

		long asked = this.context.computeOnClient(mc -> SmallMap.questions());
		this.context.waitTicks(100);
		long more = this.context.computeOnClient(mc -> SmallMap.questions()) - asked;
		Throughput.LOG.info("MAP {} questions in five seconds of standing still", more);
		check(more <= 40, "asked " + more + " times in five seconds, and nothing has changed");

		go(20 * Layout.CHUNK + 1, 12, 4);
		check(at(20 * Layout.CHUNK, 0) != 0 && at(24 * Layout.CHUNK, 0) == 0, "where one comes to it shows, two chunks each way");
		go(7, 12, 4);

		// Screens and the game's own figures come first, the free mouse does not hide it.
		check(shown() > 0, "there is a map");
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		check(shown() > 0 && this.context.computeOnClient(mc -> mc.gui.screen() instanceof FreeMouse), "the mouse is free, and the map stays");
		this.context.getInput().scroll(1);
		this.context.waitTicks(2);
		shot("yard-closer");
		this.context.getInput().scroll(-1);
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the same key takes the mouse back");

		// A button does what its key does.
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		double[] button = this.context.computeOnClient(mc -> {
			int[] b = SmallMap.button(0);
			return new double[] {b[0] * mc.getWindow().getGuiScale(), b[1] * mc.getWindow().getGuiScale()};
		});
		this.context.getInput().setCursorPos(button[0], button[1]);
		this.context.waitTicks(2);
		shot("yard-button");
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(5);
		check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof StatisticsScreen), "the first button opens the statistics");
		this.context.setScreen(() -> null);
		this.context.waitTicks(2);
		this.context.getInput().pressKey(o -> o.keyInventory);
		this.context.waitTicks(3);
		check(shown() == 0, "no map under a screen");
		this.context.setScreen(() -> null);
		command("effect give @a minecraft:speed 60");
		this.context.waitTicks(5);
		shot("yard-effect");

		this.context.runOnClient(mc -> {
			SmallMap.KEY.setKey(InputConstants.Type.KEYBOARD.getOrCreate(InputConstants.KEY_F7));
			KeyMapping.resetMapping();
		});
		this.context.getInput().pressKey(SmallMap.KEY);
		this.context.waitTicks(3);
		check(shown() == 0, "its key puts it away");
		asked = this.context.computeOnClient(mc -> SmallMap.questions());
		this.context.waitTicks(40);
		check(asked == this.context.computeOnClient(mc -> SmallMap.questions()), "nothing is asked while it is off");
		this.context.getInput().pressKey(SmallMap.KEY);
		settle();
		check(shown() > 0, "and brings it back");
	}

	private int shown() {
		return this.context.computeOnClient(mc -> SmallMap.shown());
	}

	private void real() {
		for (int[] p : PLACES) {
			go(p[0], 35, p[1]);
			Throughput.LOG.info("MAP at {} {}: the last question {} ms aside, a frame's drawing {} ms", p[0], p[1],
					this.context.computeOnClient(mc -> SmallMap.millis()), this.context.computeOnClient(mc -> SmallMap.drawing()));
			shot("real" + p[0] + "_" + p[1]);
		}

		this.context.getInput().resizeWindow(854, 480);
		settle();
		shot("real-small");
		this.context.getInput().resizeWindow(1920, 1080);
		settle();
		shot("real-large");
		this.context.getInput().resizeWindow(1280, 800);
	}

	private void ordinary() {
		command("gamemode creative @a");
		command("time set noon");
		this.context.waitTicks(20);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(200);
		int[] here = this.context.computeOnClient(mc -> new int[] {Scale.tile(mc.player.getBlockX()), Scale.tile(mc.player.getBlockZ())});
		int before = at(here[0], here[1]);
		check(shown() > 0 && before != 0, "an ordinary world has a map");
		Throughput.LOG.info("MAP ordinary: a chunk took {} ms of the client's time, a frame's drawing {} ms", this.context.computeOnClient(mc -> SmallMap.millis()),
				this.context.computeOnClient(mc -> SmallMap.drawing()));
		shot("ordinary");
		command("execute at @a run fill ~-6 ~20 ~-6 ~6 ~20 ~6 minecraft:red_concrete");
		this.context.waitTicks(400);
		check(at(here[0], here[1]) != before, "what is built shows after a while");
		shot("ordinary-built");
	}
}
