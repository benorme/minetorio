package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonParser;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.TreeSet;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/** What of a machine stops one: as much as one sees, and nothing one gets stuck in. */
class HullTest {
	private static final int FINE = Hull.FINE;

	@BeforeAll
	static void game() {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	/** Boxes in steps, on a footprint in blocks. */
	private static Hull.Grid grid(int w, int d, int[]... boxes) {
		List<ModelBox> all = new ArrayList<>();
		var units = ModelBox.unit(JsonParser.parseString("{\"pixels_per_block\":" + ModelBox.UNITS + "}").getAsJsonObject());

		for (int[] b : boxes) {
			String s = Arrays.toString(b);
			String[] n = s.substring(1, s.length() - 1).split(", ");
			all.add(ModelBox.read(JsonParser.parseString(String.format("{\"from\":[%s,%s,%s],\"to\":[%s,%s,%s]}", (Object[]) n)).getAsJsonObject(), units));
		}

		return new Hull.Grid(w, d, all, (x, up, z) -> up < 4);
	}

	@Test
	void whereABodyFitsOneWalksAndWhereNotItIsFilled() {
		int half = 3 * FINE / 2;
		// Two walls with room for somebody, and two with a hand's breadth.
		Hull.Grid wide = grid(3, 3, new int[] {0, 0, 0, FINE, 3 * FINE, 3 * FINE}, new int[] {2 * FINE, 0, 0, 3 * FINE, 3 * FINE, 3 * FINE}).closed();
		assertFalse(wide.solid(half, 0, half));
		assertTrue(wide.solid(FINE - 1, 0, half) && wide.solid(2 * FINE, 0, half));
		Hull.Grid narrow = grid(3, 3, new int[] {0, 0, 0, half - 1, 3 * FINE, 3 * FINE}, new int[] {half + 1, 0, 0, 3 * FINE, 3 * FINE, 3 * FINE}).closed();
		assertTrue(narrow.solid(half, 0, half));
	}

	@Test
	void oneWalksUnderWhatIsHighEnough() {
		Hull.Grid high = grid(3, 3, new int[] {0, Hull.TALL, 0, 3 * FINE, Hull.TALL + 2, 3 * FINE}).closed();
		assertFalse(high.solid(3 * FINE / 2, 0, 3 * FINE / 2));
		assertFalse(high.solid(3 * FINE / 2, Hull.TALL - 1, 3 * FINE / 2));
		assertTrue(high.solid(3 * FINE / 2, Hull.TALL, 3 * FINE / 2));
		Hull.Grid low = grid(3, 3, new int[] {0, Hull.TALL - 1, 0, 3 * FINE, Hull.TALL + 2, 3 * FINE}).closed();
		assertTrue(low.solid(3 * FINE / 2, 0, 3 * FINE / 2));
	}

	/** A shaft one could drop into from the top and never leave gets one flight of steps, each as high as one jumps, and stays open otherwise. */
	@Test
	void aPitIsRaised() {
		int e = 4 * FINE;
		int[][] walls = {{0, 0, 0, e, 3 * FINE, FINE}, {0, 0, e - FINE, e, 3 * FINE, e}, {0, 0, 0, FINE, 3 * FINE, e}, {e - FINE, 0, 0, e, 3 * FINE, e}};
		Hull.Grid open = grid(4, 4, walls);
		assertFalse(open.solid(e / 2, 0, e / 2));
		assertTrue(open.traps() > 0);
		Hull.Grid closed = open.closed();
		assertEquals(0, closed.traps());
		assertFalse(closed.solid(e / 2, 0, e / 2));
		int steps = 0;

		for (int i = 0; i < 4 * FINE * FINE; i++) {
			steps += closed.solid(FINE + i % (2 * FINE), 0, FINE + i / (2 * FINE)) ? 1 : 0;
		}

		assertTrue(steps > 0 && steps < FINE, steps + " raised");
	}

	/** Every machine there is, in the looks that differ: nobody gets stuck, and turned it is the same machine. */
	@Test
	void nobodyGetsStuckInAMachine() {
		int seen = 0;
		List<String> traps = new ArrayList<>();
		TreeSet<String> names = new TreeSet<>();
		ModelInfo.families().values().forEach(names::addAll);

		for (String name : names) {
			ModelInfo m = ModelInfo.of(name);

			if (m == null || m.boxes().isEmpty()) {
				continue;
			}

			Volume v = Volume.filled(new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0));
			int looks = m.shapeKey().equals("pipe") ? 16 : 1;

			for (int look = 0; look < looks; look++) {
				if (v.hull(look) == null) {
					break;
				}

				Hull.Grid g = v.grid(look).closed();
				List<String> stuck = g.trapped().stream().map(Arrays::toString).toList();

				if (!stuck.isEmpty()) {
					traps.add(name + " " + look + ": " + stuck);
				}

				turned(name, g, v.hull(look), Scale.block(m.w()), Scale.block(m.h()));
				seen++;
			}
		}

		assertEquals(List.of(), traps);
		assertTrue(seen > 150, "only " + seen);
	}

	/** Nobody waits for one: until it is worked out, aside, the blocks count as a whole. */
	@Test
	void itIsWorkedOutAside() throws InterruptedException {
		ModelInfo m = ModelInfo.of("assembling-machine-1");
		Volume v = Volume.filled(new Protos.EntityProto("assembling-machine-1", m.w(), m.h(), 1, 0, 0, 0, 0));
		Hull first = v.ready(0);

		for (int i = 0; i < 1000 && v.ready(0) == null; i++) {
			Thread.sleep(10);
		}

		assertTrue(first == null && v.ready(0) != null);
		assertTrue(v.ready(0) == v.hull(0));
	}

	/** The middle of each block's lowest and highest step, facing each way. */
	private static void turned(String name, Hull.Grid g, Hull h, int w, int d) {
		for (int turns = 0; turns < 4; turns++) {
			int across = (turns & 1) == 0 ? w : d;
			int deep = (turns & 1) == 0 ? d : w;

			for (int z = 0; z < deep; z++) {
				for (int x = 0; x < across; x++) {
					int mx = turns == 0 ? x : turns == 1 ? z : turns == 2 ? w - 1 - x : w - 1 - z;
					int mz = turns == 0 ? z : turns == 1 ? d - 1 - x : turns == 2 ? d - 1 - z : x;

					for (int up = 0; up < h.up(); up++) {
						int solid = 0;

						for (int k = 0; k < FINE * FINE * FINE; k++) {
							solid += g.solid(mx * FINE + k % FINE, up * FINE + k / FINE % FINE, mz * FINE + k / FINE / FINE) ? 1 : 0;
						}

						assertEquals(solid / (double) (FINE * FINE * FINE), volume(h.at(turns, x, up, z)), 1e-6, name + " turned " + turns + " at " + x + " " + up + " " + z);
					}
				}
			}
		}
	}

	private static double volume(VoxelShape s) {
		double all = 0;

		for (AABB b : s.toAabbs()) {
			all += b.getXsize() * b.getYsize() * b.getZsize();
		}

		return all;
	}
}
