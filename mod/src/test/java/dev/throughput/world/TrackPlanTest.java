package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Which way track takes to where one points. Tiles are given from the end it starts at, which heads north unless told otherwise. */
class TrackPlanTest {
	private static final int T = Layout.FX;
	private static final TrackPlan.End START = new TrackPlan.End(T, 0, 0);

	private static TrackPlan plan(TrackPlan.End from, double x, double z, TrackPlan.Room room) {
		TrackPlan p = new TrackPlan(List.of(from), from.x() + x * T, from.z() + z * T, TrackPlan.MOST, room);
		assertTrue(p.look(200_000));
		return p;
	}

	private static double off(TrackPlan.End from, List<TrackPlan.Piece> way, double x, double z) {
		return way.getLast().to().from(from.x() + x * T, from.z() + z * T) / T;
	}

	@Test
	void threePiecesCanFollowEveryEnd() {
		for (int dir = 0; dir < 16; dir++) {
			TrackPlan.End e = new TrackPlan.End(3 * T, 5 * T, dir);
			Set<Integer> turns = new HashSet<>();

			for (TrackPlan.Piece p : TrackPlan.after(e)) {
				assertEquals(e, p.from());
				turns.add(p.to().dir() - dir + 24 & 15);
				// Back again it is the same piece.
				assertTrue(TrackPlan.after(p.to().back()).stream().anyMatch(b -> b.kind() == p.kind() && b.x() == p.x() && b.z() == p.z() && b.dir() == p.dir() && b.to().equals(e.back())),
						dir + " " + p);
			}

			assertEquals(Set.of(7, 8, 9), turns, "from " + dir);
		}
	}

	@Test
	void straightAheadItGoesStraight() {
		for (int far = 2; far <= 22; far += 2) {
			List<TrackPlan.Piece> way = plan(START, 0.3, -far, p -> true).best();
			assertEquals(far / 2, way.size());
			assertTrue(way.stream().allMatch(p -> p.kind() == Layout.RAIL_STRAIGHT));
		}

		// No further than is laid at once.
		assertEquals(TrackPlan.MOST, plan(START, 0, -60, p -> true).best().stream().mapToInt(TrackPlan.Piece::length).sum());
	}

	/** Between two ends of straight track, and a hair to the side: the ends of bends are as near, and none is taken. */
	@Test
	void aLittleToTheSideItStillGoesStraight() {
		for (double far = 3; far <= 21; far += 0.5) {
			for (double side : new double[] {-0.4, -0.05, 0, 0.02, 0.4}) {
				List<TrackPlan.Piece> way = plan(START, side, -far, p -> true).best();
				assertTrue(way.stream().allMatch(p -> p.kind() == Layout.RAIL_STRAIGHT), far + " ahead, " + side + " aside: " + way);
				assertTrue(off(START, way, 0, -far) <= 1, far + ": " + way);
			}
		}
	}

	@Test
	void nothingIsLaidForAPointAtItsOwnEnd() {
		assertTrue(plan(START, 0.2, -0.3, p -> true).best().isEmpty());
	}

	@Test
	void itBendsToTheSideOneGoes() {
		for (int side : new int[] {-1, 1}) {
			List<TrackPlan.Piece> way = plan(START, 12 * side, -16, p -> true).best();
			assertTrue(off(START, way, 12 * side, -16) <= 1, way.toString());
			assertEquals(side < 0 ? 15 : 1, way.stream().filter(p -> p.kind() == Layout.RAIL_CURVE_A).findFirst().orElseThrow().to().dir());
			assertJoined(way);
		}
	}

	@Test
	void itIsTheSameTurnedByAQuarter() {
		TrackPlan.End east = new TrackPlan.End(0, T, 4);
		List<TrackPlan.Piece> north = plan(START, 8, -14, p -> true).best();
		List<TrackPlan.Piece> turned = plan(east, 14, 8, p -> true).best();
		assertEquals(north.size(), turned.size());
		assertEquals(north.stream().mapToInt(TrackPlan.Piece::length).sum(), turned.stream().mapToInt(TrackPlan.Piece::length).sum());
	}

	/** A wall across the way that ends a little to one side: past its end, and never into it. */
	@Test
	void itGoesRoundWhatIsInTheWay() {
		TrackPlan.Room room = p -> !(Math.min(p.from().z(), p.to().z()) < -12 * T && Math.max(p.from().z(), p.to().z()) > -14 * T && Math.min(p.from().x(), p.to().x()) < 3 * T);
		List<TrackPlan.Piece> way = plan(START, 0, -28, room).best();
		assertTrue(way.stream().allMatch(room::at));
		assertTrue(way.getLast().to().z() <= -14 * T, way.toString());
		assertJoined(way);
	}

	@Test
	void whereNoneFitsItStopsBefore() {
		List<TrackPlan.Piece> way = plan(START, 0, -20, p -> p.to().z() >= -8 * T).best();
		assertEquals(-8 * T, way.getLast().to().z());
	}

	/** Looked at a little at a time it ends the same, and has something to show from the first look on. */
	@Test
	void itCanBeLookedForBitByBit() {
		TrackPlan at = new TrackPlan(List.of(START), 13 * T, -15 * T, TrackPlan.MOST, p -> true);
		boolean shown = false;

		while (!at.look(20)) {
			shown |= !at.best().isEmpty();
		}

		assertTrue(shown || !at.best().isEmpty());
		assertEquals(plan(START, 12, -15, p -> true).best(), at.best());
	}

	/** After the first piece it goes on from the end one walks to. */
	@Test
	void ofTwoEndsTheNearerIsTaken() {
		List<TrackPlan.End> both = TrackPlan.ends(T, T, 0);
		assertEquals(Set.of(new TrackPlan.End(T, 0, 0), new TrackPlan.End(T, 2 * T, 8)), new HashSet<>(both));

		for (int z : new int[] {-9, 11}) {
			TrackPlan p = new TrackPlan(both, T, z * T, TrackPlan.MOST, q -> true);
			p.look(1000);
			assertEquals(z < 0 ? 0 : 8, p.best().getFirst().from().dir());
			assertTrue(p.best().size() >= 4);
		}
	}

	private static void assertJoined(List<TrackPlan.Piece> way) {
		for (int i = 1; i < way.size(); i++) {
			assertEquals(way.get(i - 1).to(), way.get(i).from());
		}
	}

	/** What is planned is what the core builds: every piece stands, with its ends where they were thought to be. */
	@Test
	void theCoreBuildsWhatIsPlanned(@TempDir Path dir) throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
		Path file = dir.resolve("railway.tps");

		try (InputStream in = TrackPlanTest.class.getResourceAsStream("/railway.tps")) {
			Files.copy(in, file);
		}

		String[] names = {"tieway", "tieway-slant", "tieway-ease", "tieway-bend"};
		int built = 0;
		int seq = 0;

		for (int dirs = 0; dirs < 16; dirs += 2) {
			for (int[] to : new int[][] {{0, -14}, {9, -15}, {-9, -15}, {16, -6}, {-16, -6}}) {
				try (NativeWorld w = NativeWorld.load(file)) {
					Protos protos = new Protos(w);
					// Far from what lies there already. Ends of diagonal track lie where both are odd or both even.
					TrackPlan.End from = new TrackPlan.End(401 * T, (dirs & 2) == 0 && (dirs & 4) == 0 ? 400 * T : 401 * T, dirs);

					if ((dirs & 7) == 4) {
						from = new TrackPlan.End(400 * T, 401 * T, dirs);
					}

					double a = TrackPath.heading(dirs);
					double x = to[0] * Math.cos(a) - to[1] * Math.sin(a);
					double z = to[0] * Math.sin(a) + to[1] * Math.cos(a);
					List<TrackPlan.Piece> way = plan(from, x, z, p -> true).best();
					assertFalse(way.isEmpty());

					for (TrackPlan.Piece p : way) {
						int proto = protos.entities.indexOf(protos.entities.stream().filter(e -> e.name().equals(names[p.kind()])).findFirst().orElseThrow());
						assertTrue(w.pushAction(Action.build(0, proto, p.x(), p.z(), p.dir(), 0, 255).encode(0, 0, 1000 + seq++)));
					}

					w.tick();
					Set<Set<TrackPlan.End>> there = new HashSet<>();

					for (int cx = 10; cx < 15; cx++) {
						for (int cz = 10; cz < 15; cz++) {
							for (ChunkData.Rail r : w.queryChunk(0, cx, cz).rails) {
								there.add(Set.of(new TrackPlan.End(r.ax(), r.az(), r.aDir()), new TrackPlan.End(r.bx(), r.bz(), r.bDir())));
							}
						}
					}

					for (TrackPlan.Piece p : way) {
						assertTrue(there.contains(Set.of(p.from().back(), p.to())), "from " + from + " to " + to[0] + " " + to[1] + ": " + p + " not in " + there);
						built++;
					}
				}
			}
		}

		assertTrue(built > 150, built + " pieces");
	}
}
