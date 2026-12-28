package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.InactivityFpsLimit;
import org.jspecify.annotations.Nullable;

/**
 * Photographs the railways of a real factory given with {@code -Ptracks=}: a wagon in a curve, on a diagonal,
 * on a ramp and on raised track, the place with the most turnouts, and curves side by side from ever further off.
 * It looks for wagons all over the map, waits by one until it is as wanted, and stops the world for the picture.
 */
public final class TrackTour implements FabricClientGameTest {
	private static final int VIEW = 3;
	/** How far out track is looked for, and how much is looked at in one go, in sim chunks. */
	private static final int REACH = 60;
	private static final int NEAR = 7;
	private static final double EYES = 1.62;

	private static final Map<String, Predicate<SectionFrame.Carriage>> WANTED = new LinkedHashMap<>();

	static {
		WANTED.put("curve", c -> c.height() == 0 && Math.min(Math.abs(c.front()), Math.abs(c.back())) > 1300);
		WANTED.put("diagonal", c -> c.height() == 0 && Math.abs((c.orientation() & 16383) - 8192) < 20 && c.front() == 0 && c.back() == 0);
		WANTED.put("ramp", c -> Math.abs(c.tilt()) > 2300);
		WANTED.put("raised", c -> c.height() == 255 && c.tilt() == 0);
	}

	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.tracks");

		if (factory == null) {
			return;
		}

		this.context = context;
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(20);

			if (!mc.gui.hud.isHidden()) {
				mc.gui.hud.toggle();
			}

			mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
		});

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			g.getServer().runCommand("gamemode spectator @a");
			g.getServer().runCommand("throughput open " + factory);
			g.getServer().runCommand("time set noon");
			g.getServer().runCommand("weather clear");
			context.waitTicks(20);
			Rails rails = g.getServer().computeOnServer(s -> Rails.of(SimHost.active()));
			Throughput.LOG.info("TRACK {} pieces", rails.all.size());

			if (!System.getProperty("throughput.test.which", "").equals("trains")) {
				turnouts(rails);
				yard(rails);
				end(rails);
			}

			trains(rails);
		}
	}

	// ---- places ----

	private static long key(int x, int z) {
		return (long) x << 32 | z & 0xFFFFFFFFL;
	}

	private record Rails(Map<Integer, ChunkData.Rail> all, Set<Long> chunks) {
		static Rails of(SimHost host) {
			Rails out = new Rails(new HashMap<>(), new HashSet<>());

			for (int cz = -REACH; cz <= REACH; cz++) {
				for (int cx = -REACH; cx <= REACH; cx++) {
					for (ChunkData.Rail r : host.chunk(0, cx, cz).data().rails) {
						out.all.put(r.entity(), r);
						out.chunks.add(key(cx, cz));
					}
				}
			}

			return out;
		}
	}

	/** Where most pieces leave a joint together, and one such joint from close by, from both sides. */
	private void turnouts(Rails rails) {
		Map<Long, Integer> leaving = new HashMap<>();

		for (ChunkData.Rail r : rails.all.values()) {
			leaving.merge(key(r.ax(), r.az()) * 31 + r.aDir() * 2 + (r.aHigh() ? 1 : 0), 1, Integer::sum);
			leaving.merge(key(r.bx(), r.bz()) * 31 + r.bDir() * 2 + (r.bHigh() ? 1 : 0), 1, Integer::sum);
		}

		Map<Long, Integer> squares = new HashMap<>();
		Map<Long, double[]> one = new HashMap<>();

		for (ChunkData.Rail r : rails.all.values()) {
			for (int end = 0; end < 2; end++) {
				int x = end == 0 ? r.ax() : r.bx();
				int z = end == 0 ? r.az() : r.bz();
				int dir = end == 0 ? r.aDir() : r.bDir();
				boolean high = end == 0 ? r.aHigh() : r.bHigh();

				if (!high && leaving.get(key(x, z) * 31 + dir * 2) > 1) {
					long square = key(Math.floorDiv(x, 24 * Layout.FX), Math.floorDiv(z, 24 * Layout.FX));
					squares.merge(square, 1, Integer::sum);

					if (((r.aDir() ^ r.bDir()) & 7) == 0) {
						double turn = dir * Math.PI / 8;
						one.put(square, new double[] {x / 256.0, z / 256.0, -Math.sin(turn), Math.cos(turn)});
					}
				}
			}
		}

		long best = squares.entrySet().stream().filter(e -> one.containsKey(e.getKey()))
				.max(Map.Entry.<Long, Integer>comparingByValue().thenComparing(Map.Entry.comparingByKey())).orElseThrow().getKey();
		double[] at = one.get(best);
		double x = ((int) (best >> 32) + 0.5) * 24;
		double z = ((int) best + 0.5) * 24;
		Throughput.LOG.info("TRACK {} turnouts about {} {}, one at {} {}", squares.get(best) / 2, x, z, at[0], at[1]);
		look(x + 12, 16, z + 20, x, 0, z, 120);
		shot("throat");
		look(x, 30, z + 1, x, 0, z, 20);
		shot("throat-from-above");
		// Into the turnout, a few tiles along from the joint.
		double mx = at[0] + at[2] * 2;
		double mz = at[1] + at[3] * 2;
		look(mx - at[2] * 5 + at[3] * 1.5, 2.2, mz - at[3] * 5 - at[2] * 1.5, mx, 0.2, mz, 20);
		shot("turnout");
		look(mx - at[3] * 1.6 - at[2] * 0.5, 1.1, mz + at[2] * 1.6 - at[3] * 0.5, mx, 0.3, mz, 20);
		shot("turnout-rail-tops");
		// Nothing moves but the camera, by a hundredth of a block: what fights for a plane changes in patches.
		for (int far : new int[] {8, 30, 70, 140}) {
			look(x + far * 0.45, far * 0.35, z + far * 0.85, x, 0, z, 120);
			this.game.getServer().runCommand("tick freeze");

			for (int i = 0; i < 4; i++) {
				look(x + far * 0.45 + i * 0.005, far * 0.35, z + far * 0.85, x + i * 0.005, 0, z, 10);
				shot("still-" + far * Scale.BLOCKS_PER_TILE + "-" + i);
			}

			this.game.getServer().runCommand("tick unfreeze");
		}
	}

	/** Curves of one kind and turn beside each other, from near to far: here two pieces have most in common. */
	private void yard(Rails rails) {
		Map<Long, Integer> squares = new HashMap<>();
		Map<String, ChunkData.Rail> placed = new HashMap<>();
		rails.all.values().forEach(r -> placed.put(r.ax() + " " + r.az() + " " + r.aDir() + " " + r.bDir() + " " + r.aHigh(), r));

		for (ChunkData.Rail r : rails.all.values()) {
			if (((r.aDir() ^ r.bDir()) & 7) != 0 && !r.aHigh()) {
				for (int[] by : new int[][] {{4, 0}, {0, 4}, {2, 0}, {0, 2}}) {
					if (placed.containsKey(r.ax() + by[0] * Layout.FX + " " + (r.az() + by[1] * Layout.FX) + " " + r.aDir() + " " + r.bDir() + " false")) {
						squares.merge(key(Math.floorDiv(r.ax(), 16 * Layout.FX), Math.floorDiv(r.az(), 16 * Layout.FX)), 1, Integer::sum);
					}
				}
			}
		}

		if (squares.isEmpty()) {
			Throughput.LOG.info("TRACK no curves side by side");
			return;
		}

		long best = squares.entrySet().stream().max(Map.Entry.<Long, Integer>comparingByValue().thenComparing(Map.Entry.comparingByKey())).orElseThrow().getKey();
		double x = ((int) (best >> 32) + 0.5) * 16;
		double z = ((int) best + 0.5) * 16;
		Throughput.LOG.info("TRACK {} curves side by side about {} {}", squares.get(best), x, z);

		for (int far : new int[] {10, 40, 90}) {
			look(x + far * 0.5, far * 0.45, z + far * 0.85, x, 0, z, 120);
			shot("yard-from-" + far * Scale.BLOCKS_PER_TILE + "-blocks");
			// A hair to the side: what fights for a plane shows other parts of it now.
			look(x + far * 0.5 + 0.05, far * 0.45, z + far * 0.85, x, 0, z, 20);
			shot("yard-from-" + far * Scale.BLOCKS_PER_TILE + "-blocks-again");
		}
	}

	/** Where track stops, facing west if there is such a place: from beyond it, close by. */
	private void end(Rails rails) {
		Map<Long, Integer> met = new HashMap<>();
		rails.all.values().forEach(r -> {
			met.merge(key(r.ax(), r.az()), 1, Integer::sum);
			met.merge(key(r.bx(), r.bz()), 1, Integer::sum);
		});
		double[] found = null;

		for (ChunkData.Rail r : rails.all.values()) {
			for (int end = 0; end < 2; end++) {
				int dir = end == 0 ? r.aDir() : r.bDir();
				int x = end == 0 ? r.ax() : r.bx();
				int z = end == 0 ? r.az() : r.bz();

				if ((dir & 3) == 0 && !r.aHigh() && !r.bHigh() && met.get(key(x, z)) == 1 && (found == null || dir == 12)) {
					found = new double[] {x / 256.0, z / 256.0, dir};
				}
			}
		}

		if (found != null) {
			double turn = found[2] * Math.PI / 8;
			double fx = Math.sin(turn);
			double fz = -Math.cos(turn);
			Throughput.LOG.info("TRACK ends at {} {} facing {}", found[0], found[1], found[2]);
			look(found[0] + fx * 2.2 - fz * 1.2, 1.2, found[1] + fz * 2.2 + fx * 1.2, found[0], 0.2, found[1], 120);
			shot("free-end");
		}
	}

	// ---- trains ----

	private record Found(double x, double z, boolean stands) {
	}

	private void trains(Rails rails) {
		Set<String> left = new LinkedHashSet<>(WANTED.keySet());

		for (int round = 0; round < 2 && !left.isEmpty(); round++) {
			Map<String, List<Found>> found = found(rails);

			for (String name : List.copyOf(left)) {
				List<Found> all = found.getOrDefault(name, List.of());
				Throughput.LOG.info("TRACK {}: {} wagons, {} of them standing", name, all.size(), all.stream().filter(Found::stands).count());

				for (Found f : all.stream().sorted(Comparator.comparing((Found f) -> !f.stands)).limit(3).toList()) {
					if (train(name, f)) {
						left.remove(name);
						break;
					}
				}
			}
		}

		// Trains over the bridges are rare: stand by a ramp until one comes.
		for (ChunkData.Rail r : rails.all.values().stream().filter(r -> r.aHigh() != r.bHigh()).sorted(Comparator.comparingInt(ChunkData.Rail::entity)).toList()) {
			for (String name : List.of("ramp", "raised")) {
				if (left.contains(name) && train(name, new Found((r.ax() + r.bx()) / 512.0, (r.az() + r.bz()) / 512.0, false))) {
					left.remove(name);
				}
			}
		}

		left.forEach(name -> Throughput.LOG.info("TRACK {}: none came by", name));
	}

	/** Wagons as wanted, wherever they are on the map now. */
	private Map<String, List<Found>> found(Rails rails) {
		Map<String, List<Found>> found = new HashMap<>();
		int step = NEAR * 2 + 1;

		for (int cz = -REACH + NEAR; cz <= REACH; cz += step) {
			for (int cx = -REACH + NEAR; cx <= REACH; cx += step) {
				int mx = cx;
				int mz = cz;

				if (rails.chunks.stream().noneMatch(k -> Math.abs((int) (k >> 32) - mx) <= NEAR && Math.abs((int) (long) k - mz) <= NEAR)) {
					continue;
				}

				this.game.getServer().runOnServer(s -> SimHost.active().setView(VIEW, 0, mx, mz, NEAR, NEAR));
				this.context.waitTicks(3);
				List<SectionFrame.Carriage> here = this.game.getServer().computeOnServer(s -> {
					SectionFrame f = new SectionFrame();
					SimHost.active().copySections(VIEW, f);
					return carriages(List.of(f.sections));
				});

				for (SectionFrame.Carriage c : here) {
					WANTED.forEach((name, is) -> {
						if (is.test(c)) {
							found.computeIfAbsent(name, k -> new ArrayList<>()).add(new Found(c.x() / 256.0, c.z() / 256.0, c.speed() == 0));
						}
					});
				}
			}
		}

		return found;
	}

	private static List<SectionFrame.Carriage> carriages(Iterable<? extends SectionFrame.Section> sections) {
		List<SectionFrame.Carriage> out = new ArrayList<>();
		sections.forEach(s -> {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				out.add(s.carriage(i));
			}
		});
		return out;
	}

	/** The one nearest to a place that is as wanted, of what the client is shown now. */
	private SectionFrame.@Nullable Carriage near(String name, double x, double z) {
		return this.context.computeOnClient(mc -> {
			List<SectionFrame.Carriage> all = new ArrayList<>();
			ThroughputClient.sim().frame().sections().forEach(s -> {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
					all.add(s.carriage(i));
				}
			});
			return all.stream().filter(WANTED.get(name)).filter(c -> Math.hypot(c.x() / 256.0 - x, c.z() / 256.0 - z) < 90)
					.min(Comparator.comparingDouble(c -> Math.hypot(c.x() / 256.0 - x, c.z() / 256.0 - z))).orElse(null);
		});
	}

	private boolean train(String name, Found f) {
		// Long enough for the light of all that is near: with the world stopped nothing looks at it again.
		look(f.x + 8, 12, f.z + 14, f.x, 0, f.z, 200);
		SectionFrame.Carriage c = null;

		for (int i = 0; i < 900 && c == null; i++) {
			this.context.waitTicks(1);
			c = near(name, f.x, f.z);
		}

		if (c == null) {
			return false;
		}

		this.game.getServer().runCommand("tick freeze");
		this.context.waitTicks(5);
		c = near(name, f.x, f.z);

		if (c == null) {
			this.game.getServer().runCommand("tick unfreeze");
			return false;
		}

		Throughput.LOG.info("TRACK {}: {}", name, c);
		double x = c.x() / 256.0;
		double z = c.z() / 256.0;
		double y = c.height() * 3 / 255.0;
		double turn = c.orientation() / 65536.0 * 2 * Math.PI;
		double fx = Math.sin(turn);
		double fz = -Math.cos(turn);
		// The side the curve bends away from shows the wheels.
		double side = c.front() > 0 ? -1 : 1;
		double sx = -fz * side;
		double sz = fx * side;
		look(x + sx * 9 + fx * 7, y + 6, z + sz * 9 + fz * 7, x, y + 0.5, z, 40);
		shot(name);
		look(x + sx * 3.4 + fx * 1.2, y + 0.9, z + sz * 3.4 + fz * 1.2, x + fx * 1.6, y + 0.4, z + fz * 1.6, 20);
		shot(name + "-wheels");
		look(x + fx * 5.5 + sx * 2.2, y + 1.3, z + fz * 5.5 + sz * 2.2, x + fx * 3.2, y + 0.5, z + fz * 3.2, 20);
		shot(name + "-coupling");
		look(x + 0.01, y + 16, z + 0.3, x, y, z, 20);
		shot(name + "-from-above");
		this.game.getServer().runCommand("tick unfreeze");
		return true;
	}

	/** Heights in tiles above the ground. */
	private void look(double x, double y, double z, double atX, double atY, double atZ, int ticks) {
		double eyes = Surfaces.PART_Y - EYES;
		this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in %s run teleport @a %.3f %.3f %.3f facing %.3f %.3f %.3f", Surfaces.dimension(0).identifier(),
				Scale.blocks(x), eyes + Scale.blocks(y), Scale.blocks(z), Scale.blocks(atX), Surfaces.PART_Y + Scale.blocks(atY), Scale.blocks(atZ)));
		this.context.waitTicks(ticks);

		try {
			this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 600);
		} catch (AssertionError e) {
			Throughput.LOG.info("TRACK gave up waiting for the terrain");
		}
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("track-" + name).withSize(1920, 1080).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}
}
