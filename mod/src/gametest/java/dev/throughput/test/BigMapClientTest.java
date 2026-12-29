package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.map.BigMap;
import dev.throughput.client.map.FreeMouse;
import dev.throughput.client.map.SmallMap;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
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
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.world.phys.Vec3;

/**
 * The big map over {@code yard.tps} and over a world of the game's own: moving about on it, what it says of what the
 * pointer is on, and that one comes back from it. {@code -Pmap=<file.tps>} photographs and times it over that factory as well.
 */
public final class BigMapClientTest implements FabricClientGameTest {
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			open(unpacked("yard.tps"));
			go(7, 12, 4);
			move();
			point();
			leave();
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

		try (TestSingleplayerContext g = context.worldBuilder().adjustSettings(w -> {
			w.setSeed("77000");
			w.setWorldType(w.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst().orElseThrow());
		}).create()) {
			this.game = g;
			flat();
		}
	}

	// ---- helpers ----

	private static String unpacked(String name) {
		Path file = Path.of(name).toAbsolutePath();

		try (InputStream in = BigMapClientTest.class.getResourceAsStream("/" + name)) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		return file.toString();
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void open(String file) {
		command("throughput open " + file);
		command("execute in throughput:surface_0 run teleport @a 0 " + (Surfaces.PART_Y + 35) + " 0");
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 2400);
		command("gamemode creative @a");
	}

	private void go(double x, int up, double z) {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f 135 35", Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z)));
		this.context.waitTicks(10);
		this.game.getConnection().waitForChunksRender();
	}

	private void shot(String name) {
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.context.waitTick();
		this.context.takeScreenshot(TestScreenshotOptions.of("bigmap-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private <T> T map(Function<BigMap, T> of) {
		return this.context.computeOnClient(mc -> of.apply((BigMap) mc.gui.screen()));
	}

	private boolean open() {
		return this.context.computeOnClient(mc -> mc.gui.screen() instanceof BigMap);
	}

	private void press() {
		this.context.getInput().pressKey(BigMap.KEY);
		this.context.waitFor(mc -> mc.gui.screen() instanceof BigMap, 40);
	}

	private void settle() {
		this.context.waitTicks(5);
		this.context.waitFor(mc -> mc.gui.screen() instanceof BigMap m && m.settled(), 2400);
		this.context.waitTicks(2);
	}

	private double[] view() {
		return map(BigMap::view);
	}

	private void view(double x, double z, double per) {
		this.context.runOnClient(mc -> ((BigMap) mc.gui.screen()).view(x, z, per));
		settle();
	}

	/** Puts the pointer on the middle of a tile. */
	private void pointAt(int x, int z) {
		double[] at = this.context.computeOnClient(mc -> {
			double[] v = ((BigMap) mc.gui.screen()).view();
			return new double[] {mc.getWindow().getWidth() / 2.0 + (x + 0.5 - v[0]) * v[2], mc.getWindow().getHeight() / 2.0 + (z + 0.5 - v[1]) * v[2]};
		});
		this.context.getInput().setCursorPos(at[0], at[1]);
		this.context.waitTicks(15);
	}

	private Vec3 player() {
		return this.context.computeOnClient(mc -> mc.player.position());
	}

	// ---- in the yard ----

	private void move() {
		press();
		settle();
		double[] v = view();
		check(Math.abs(v[0] - 7) < 0.6 && Math.abs(v[1] - 4) < 0.6, "it opens where one stands, not at " + Arrays.toString(v));
		check(map(m -> m.colour(7, 4)) != 0, "the land there is on it");
		check(this.context.computeOnClient(mc -> SmallMap.shown()) == 0, "no small map over the big one");
		shot("yard");

		// The wheel keeps what the pointer is on.
		this.context.getInput().setCursorPos(900, 300);
		this.context.waitTicks(2);
		double[] before = below(900, 300);
		this.context.getInput().scroll(1);
		this.context.waitTicks(2);
		check(view()[2] > v[2], "the wheel goes closer");
		double[] after = below(900, 300);
		check(Math.hypot(before[0] - after[0], before[1] - after[1]) < 0.01, "and stays on the same tile: " + Arrays.toString(before) + ", " + Arrays.toString(after));
		this.context.getInput().scroll(-1);
		this.context.waitTicks(2);

		// The hand takes the land along.
		v = view();
		this.context.getInput().holdMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTick();
		this.context.getInput().setCursorPos(700, 400);
		this.context.waitTicks(2);
		this.context.getInput().releaseMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(2);
		double[] d = view();
		check(Math.abs(d[0] - v[0] - 200 / v[2]) < 1.5 && Math.abs(d[1] - v[1] + 100 / v[2]) < 1.5, "dragged from " + Arrays.toString(v) + " to " + Arrays.toString(d));

		// The keys move the map and not the player.
		Vec3 stood = player();
		this.context.getInput().holdKeyFor(o -> o.keyRight, 10);
		this.context.waitTicks(2);
		double right = view()[0];
		check(right > d[0] + 1, "the walking keys move it");
		this.context.waitTicks(5);
		check(view()[0] == right, "and it stands when they are let go");
		check(player().distanceTo(stood) < 0.01, "the player stays where they are");

		this.context.getInput().pressKey(o -> o.keyJump);
		this.context.waitTicks(2);
		v = view();
		check(Math.abs(v[0] - 7) < 0.6 && Math.abs(v[1] - 4) < 0.6, "the jump key leads back to oneself");

		// From far away what is built is still there.
		for (double per : new double[] {1, 1 / 4.0, 1 / 32.0}) {
			view(7, 4, per);
			shot("yard-far-" + (int) (1 / per));
		}

		view(7, 4, 8);
	}

	/** The tile below a place of the window. */
	private double[] below(double x, double y) {
		return this.context.computeOnClient(mc -> {
			double[] v = ((BigMap) mc.gui.screen()).view();
			return new double[] {v[0] + (x - mc.getWindow().getWidth() / 2.0) / v[2], v[1] + (y - mc.getWindow().getHeight() / 2.0) / v[2]};
		});
	}

	private void point() {
		record Found(int x, int z, int id, String name) {
		}

		Found machine = this.context.computeOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			SimClient.Statics s = sim.chunk(0, 0, 0);

			for (int i = 0; i < s.coverage().length; i++) {
				if (s.coverage()[i] != 0) {
					Protos.EntityProto p = sim.entity(s.entities()[s.coverage()[i] - 1].proto());

					if (p.entityClass() == Layout.CLASS_CRAFTER) {
						return new Found(i % Layout.CHUNK, i / Layout.CHUNK, s.entities()[s.coverage()[i] - 1].id(), Names.of(Names.Kind.ENTITY, p.name()).getString());
					}
				}
			}

			throw new AssertionError("no machine in the yard");
		});
		pointAt(machine.x, machine.z);
		this.context.waitFor(mc -> ((BigMap) mc.gui.screen()).told().size() > 1, 100);
		List<String> told = map(BigMap::told);
		Throughput.LOG.info("BIGMAP says of a machine: {}", told);
		check(told.getFirst().equals(machine.name), "it is called " + machine.name + ", not " + told);
		shot("machine");
		int there = map(m -> m.colour(machine.x, machine.z));
		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.mine(machine.id)));
		this.context.waitTicks(40);
		check(map(m -> m.colour(machine.x, machine.z)) != there, "what is taken away goes from the map while one looks");
		check(!map(BigMap::told).contains(machine.name), "and nothing is said of it any more");
	}

	/** A field of ore in the flat world: this tile, and all that hangs together with it, counted here on its own. */
	private void ore() {
		record Ore(int x, int z, String name, long here, long all, boolean whole) {
		}

		Ore ore = this.context.computeOnClient(mc -> {
			SimClient sim = ThroughputClient.sim();
			Seen seen = sim.seen(0);
			Map<Long, SimClient.Statics> lands = new HashMap<>();
			long[] first = {Long.MAX_VALUE, 0};
			seen.forEach((cx, cz) -> lands.put((long) cx << 32 | cz & 0xFFFFFFFFL, sim.bare(0, cx, cz)));

			for (Map.Entry<Long, SimClient.Statics> e : lands.entrySet()) {
				for (int i = 0; i < e.getValue().ore().length; i++) {
					if (e.getValue().ore()[i] != 0 && !sim.protos().resources.get(e.getValue().ore()[i] - 1).infinite() && e.getKey() < first[0]) {
						first[0] = e.getKey();
						first[1] = i;
					}
				}
			}

			if (first[0] == Long.MAX_VALUE) {
				return null;
			}

			int x0 = (int) (first[0] >> 32) * Layout.CHUNK + (int) first[1] % Layout.CHUNK;
			int z0 = (int) first[0] * Layout.CHUNK + (int) first[1] / Layout.CHUNK;
			int kind = lands.get(first[0]).ore()[(int) first[1]];
			// All of its kind, then what can be reached from there in steps of two tiles or less.
			Map<Long, Integer> of = new HashMap<>();
			lands.forEach((k, s) -> {
				for (int i = 0; i < s.ore().length; i++) {
					if (s.ore()[i] == kind) {
						of.put((long) ((int) (k >> 32) * Layout.CHUNK + i % Layout.CHUNK) << 32 | (int) (long) k * Layout.CHUNK + i / Layout.CHUNK & 0xFFFFFFFFL, s.left()[i]);
					}
				}
			});
			List<Long> todo = new ArrayList<>(List.of((long) x0 << 32 | z0 & 0xFFFFFFFFL));
			long here = of.remove(todo.getFirst());
			long sum = here;
			boolean whole = true;

			while (!todo.isEmpty()) {
				long at = todo.removeLast();

				for (int d = 0; d < 25; d++) {
					int x = (int) (at >> 32) + d % 5 - 2;
					int z = (int) at + d / 5 - 2;
					Integer n = of.remove((long) x << 32 | z & 0xFFFFFFFFL);
					whole &= seen.has(Math.floorDiv(x, Layout.CHUNK), Math.floorDiv(z, Layout.CHUNK));

					if (n != null) {
						sum += n;
						todo.add((long) x << 32 | z & 0xFFFFFFFFL);
					}
				}
			}

			return new Ore(x0, z0, Names.of(Names.Kind.ENTITY, sim.protos().resources.get(kind - 1).name()).getString(), here, sum, whole);
		});
		check(ore != null, "a flat world has ore near its beginning");
		view(ore.x, ore.z, 8);
		pointAt(ore.x, ore.z);
		this.context.waitFor(mc -> ((BigMap) mc.gui.screen()).told().stream().anyMatch(l -> l.startsWith("Whole field") && !l.endsWith("...")), 200);
		List<String> told = map(BigMap::told);
		Throughput.LOG.info("BIGMAP says of ore: {}; counted here {}", told, ore);
		check(told.contains(ore.name) && told.contains(String.format(Locale.ROOT, "Here: %,d", ore.here)), "the kind and what this tile holds: " + told + ", not " + ore);
		String all = told.stream().filter(l -> l.startsWith("Whole field")).findFirst().orElseThrow();
		check(all.contains("at least") != ore.whole, "it says when a field goes on where nobody has looked: " + all);
		check(ore.all >= 100_000 || all.endsWith(String.format(Locale.ROOT, " %,d", ore.all)), "and all of it: " + all + ", not " + ore.all);
		shot("ore");
	}

	/** At a place in the interface's units. */
	private void click(double[] at) {
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.context.getInput().setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(2);
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(3);
	}

	/** Every way out, and the game is as before. */
	private void leave() {
		this.context.getInput().pressKey(BigMap.KEY);
		this.context.waitTicks(3);
		check(!open(), "its key closes it");
		boolean held = this.context.computeOnClient(mc -> mc.mouseHandler.isMouseGrabbed());
		press();
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		check(!open(), "Escape closes it");
		press();
		this.context.getInput().pressKey(o -> o.keyInventory);
		this.context.waitTicks(3);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the inventory's key closes it, and opens nothing");
		check(held == this.context.computeOnClient(mc -> mc.mouseHandler.isMouseGrabbed()), "the mouse is the game's again");

		// A click on the small map opens the big one.
		this.context.waitFor(mc -> SmallMap.shown() > 0, 40);
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(2);
		double[] small = this.context.computeOnClient(mc -> new double[] {mc.getWindow().getWidth() - 20.0 * mc.getWindow().getGuiScale(), 20.0 * mc.getWindow().getGuiScale()});
		this.context.getInput().setCursorPos(small[0], small[1]);
		this.context.waitTicks(2);
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitFor(mc -> mc.gui.screen() instanceof BigMap, 40);

		List<String> worlds = map(BigMap::worldNames);
		Throughput.LOG.info("BIGMAP worlds: {}", worlds);
		check(worlds.size() == 2 && map(BigMap::world) == 0, "the world one is in and the one before are in the list: " + worlds + " " + map(BigMap::world));
		double[] here = view();
		click(map(m -> m.worldAt(1)));
		check(map(BigMap::world) == 1, "a click leads to the other");
		settle();
		shot("other-world");
		click(this.context.computeOnClient(mc -> new double[] {mc.getWindow().getGuiScaledWidth() - 12.0, 12.0}));
		check(map(BigMap::world) == 0 && Arrays.equals(here, view()), "and the button at the top back to oneself: " + Arrays.toString(view()) + ", not " + Arrays.toString(here));
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
	}

	// ---- elsewhere ----

	private void flat() {
		command("throughput start " + unpacked("land.tps"));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 2400);
		command("gamemode creative @a");
		this.context.waitTicks(100);
		press();
		settle();
		shot("flat");
		check(map(BigMap::worldNames).equals(List.of("Overworld")), "one world, once in the list: " + map(BigMap::worldNames));
		ore();
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
	}

	private void real() {
		go(0, 35, 0);
		press();
		// Nothing of it was read before.
		long start = System.nanoTime();
		settle();
		Throughput.LOG.info("BIGMAP all of the first world read in {} s, {} pieces", (System.nanoTime() - start) / 1e9, this.context.computeOnClient(mc -> BigMap.pieces()));

		for (double per : new double[] {1 / 8.0, 1 / 4.0, 1 / 2.0, 1, 2, 4, 8, 16}) {
			view(0, 0, per);
			this.context.waitTicks(20);
			Throughput.LOG.info("BIGMAP at {} pixels a tile a frame's drawing takes {} ms, {} pieces", per, this.context.computeOnClient(mc -> BigMap.drawing()),
					this.context.computeOnClient(mc -> BigMap.pieces()));
			shot("real-" + (per < 1 ? "far-" + (int) (1 / per) : "close-" + (int) per));
		}

		List<String> worlds = map(BigMap::worldNames);
		Throughput.LOG.info("BIGMAP {} worlds", worlds.size());

		for (int i = 0; i < Math.min(8, worlds.size()); i++) {
			int n = i;
			click(map(m -> m.worldAt(n)));
			check(map(BigMap::world) == i, "a click leads to that world");
			double[] v = view();
			view(v[0], v[1], 1 / 2.0);
			shot("real-world-" + i);
		}

		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
	}

	private void ordinary() {
		command("gamemode creative @a");
		this.context.waitTicks(20);
		this.game.getConnection().waitForChunksRender();
		press();
		this.context.waitTicks(200);
		int[] here = this.context.computeOnClient(mc -> new int[] {Scale.tile(mc.player.getBlockX()), Scale.tile(mc.player.getBlockZ())});
		check(map(m -> m.colour(here[0], here[1])) != 0, "a world of the game's own has a big map too");
		check(map(BigMap::told).isEmpty(), "and nothing is said where there is no factory");
		shot("ordinary");
		this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		check(!open(), "Escape closes it there");
	}
}
