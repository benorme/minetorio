package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

/** Where laying goes on from when one points at track, in tiles. */
class TrackEndsTest {
	private static final int T = Layout.FX;
	private static final TrackPlan.End NORTH = new TrackPlan.End(T, 0, 0);

	private static ChunkData.Rail lies(TrackPlan.Piece p, int id) {
		ChunkData.Rail r = p.rail();
		return new ChunkData.Rail(id, r.ax(), r.az(), r.bx(), r.bz(), r.aDir(), r.bDir(), false, false, r.kind());
	}

	/** Pieces one after the other, each the one of its kind that turns so much. */
	private static List<TrackPlan.Piece> line(TrackPlan.End from, int... turns) {
		List<TrackPlan.Piece> out = new ArrayList<>();
		TrackPlan.End at = from;

		for (int turn : turns) {
			TrackPlan.End e = at;
			out.add(TrackPlan.after(e).stream().filter(p -> (p.to().dir() - e.dir() + 24 & 15) - 8 == turn).findFirst().orElseThrow());
			at = out.getLast().to();
		}

		return out;
	}

	private static TrackEnds.Found find(List<TrackPlan.Piece> line, double x, double z, double groundX, double groundZ) {
		List<ChunkData.Rail> rails = new ArrayList<>();
		line.forEach(p -> rails.add(lies(p, rails.size() + 1)));
		// As far as the game looks round a place.
		return TrackEnds.find((nx, nz) -> rails.stream().filter(r -> Math.min(r.ax(), r.bx()) <= (nx + 4) * T && Math.max(r.ax(), r.bx()) >= (nx - 4) * T
				&& Math.min(r.az(), r.bz()) <= (nz + 4) * T && Math.max(r.az(), r.bz()) >= (nz - 4) * T).toList(), x, z, groundX, groundZ);
	}

	private static List<TrackPlan.End> ends(List<TrackPlan.Piece> line, double x, double z) {
		return find(line, x, z, x, z).ends();
	}

	/** Straight and bent, in all ways: on the last piece, wherever on it, it is the free end, and just behind it as well. */
	@Test
	void theLastPieceGoesOnFromItsFreeEnd() {
		for (int quarter = 0; quarter < 4; quarter++) {
			for (int[] turns : new int[][] {{0, 0, 0}, {0, 0, 1}, {0, 0, -1}, {0, 1, 1}, {0, -1, -1}, {1, 1, 0}, {-1, -1, 0}, {1, 0, 0}, {-1, 0, 0}, {1, 1, 1}}) {
				List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 8 * T, 4 * quarter), turns);

				if (!line.stream().allMatch(p -> TrackGrid.on(p.rail()))) {
					line = line(new TrackPlan.End(2 * T, T, 4 * quarter), turns);
				}

				assertTrue(line.stream().allMatch(p -> TrackGrid.on(p.rail())), "on the grid: " + line);
				TrackPlan.Piece last = line.getLast();
				TrackPath path = new TrackPath(last.rail());

				for (double along = 0.2; along < path.length(); along += 0.2) {
					for (double side : new double[] {-0.6, 0, 0.6}) {
						TrackPath.At p = path.at(along);
						List<TrackPlan.End> got = ends(line, p.x() + Math.cos(p.angle()) * side, p.z() + Math.sin(p.angle()) * side);

						// Beside the last piece's beginning the one before it may be as near.
						if (along > 0.4) {
							assertEquals(List.of(last.to()), got, quarter + " " + along + " " + side + " of " + line);
						}
					}
				}

				double way = TrackPath.heading(last.to().dir());

				for (double behind : new double[] {0.3, 0.6, 1.2}) {
					assertEquals(List.of(last.to()), ends(line, last.to().x() / (double) T + Math.sin(way) * behind, last.to().z() / (double) T - Math.cos(way) * behind), behind + " behind " + line);
				}

				double beyond = 1.4;
				assertEquals(List.of(), ends(line, last.to().x() / (double) T + Math.sin(way) * beyond, last.to().z() / (double) T - Math.cos(way) * beyond), "further off a piece of its own is laid");
			}
		}
	}

	@Test
	void furtherBackItBranchesOffFromTheNearerJointToEitherSide() {
		List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 8 * T, 0), 0, 0, 0, 0);
		assertEquals(NORTH, line.getLast().to());
		assertEquals(List.of(NORTH), ends(line, 1, 1.9));
		assertEquals(Set.of(new TrackPlan.End(T, 2 * T, 0), new TrackPlan.End(T, 2 * T, 8)), Set.copyOf(ends(line, 1, 2.3)));
		assertEquals(Set.of(new TrackPlan.End(T, 4 * T, 0), new TrackPlan.End(T, 4 * T, 8)), Set.copyOf(ends(line, 1.7, 3.4)));
		assertEquals(Set.of(new TrackPlan.End(T, 4 * T, 0), new TrackPlan.End(T, 4 * T, 8)), Set.copyOf(ends(line, 0.3, 4.6)));
		// The other end of the line is as free as this one.
		assertEquals(List.of(new TrackPlan.End(T, 8 * T, 8)), ends(line, 1, 6.5));
		assertEquals(List.of(), ends(line, 2.4, 4), "beside it");
	}

	/** The outer side of a bend as well, where the game itself has nothing to point at. */
	@Test
	void inTheMiddleOfALineABendBranchesOffFromItsNearerJoint() {
		for (int turn : new int[] {1, -1}) {
			List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 20 * T, 0), 0, turn, turn, turn, turn, 0);

			for (TrackPlan.Piece bend : line.subList(1, 5)) {
				TrackPath path = new TrackPath(bend.rail());

				for (double along = 0.5; along < path.length() - 0.4; along += 0.25) {
					for (double side : new double[] {-0.6, 0, 0.6}) {
						TrackPath.At p = path.at(along);
						double x = p.x() + Math.cos(p.angle()) * side;
						double z = p.z() + Math.sin(p.angle()) * side;
						TrackPlan.End e = bend.from().from(x * T, z * T) < bend.to().from(x * T, z * T) ? bend.from() : bend.to();
						assertEquals(Set.of(e, e.back()), Set.copyOf(ends(line, x, z)), along + " " + side + " of " + bend);
					}
				}
			}
		}
	}

	@Test
	void aPieceByItselfGoesOnFromBothItsEnds() {
		List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 2 * T, 0), 0);
		assertEquals(Set.of(NORTH, new TrackPlan.End(T, 2 * T, 8)), Set.copyOf(ends(line, 1, 1.7)));
	}

	/** Seen flatly, the rails are over an end and the ground behind it is not: then nothing is nearer to it than a tile and a quarter. */
	@Test
	void theGroundBehindAnEndCountsByWhereItIs() {
		List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 4 * T, 0), 0, 0);
		assertEquals(List.of(NORTH), find(line, 1, -0.3, 1, -1.1).ends());
		assertEquals(List.of(), find(line, 1, -0.3, 1, -1.6).ends());
		assertEquals(List.of(NORTH), find(line, 1, 0.2, 1, -0.8).ends(), "the rails are seen first");
	}

	/** At a flat angle one meets the end of a sleeper before one would come to its top. */
	@Test
	void fromTheSideAndFromAheadTheTrackIsMetOnTheWayToTheGround() {
		List<TrackPlan.Piece> line = line(new TrackPlan.End(T, 8 * T, 0), 0, 0, 0, 0);
		assertEquals(List.of(NORTH), find(line, 1, -1.2, 1, 0.4).ends(), "from ahead");
		Set<TrackPlan.End> joint = Set.of(new TrackPlan.End(T, 4 * T, 0), new TrackPlan.End(T, 4 * T, 8));
		assertEquals(joint, Set.copyOf(find(line, 2.3, 4.1, 1, 4.1).ends()), "from the east");
		assertEquals(joint, Set.copyOf(find(line, -0.3, 3.9, 1, 3.9).ends()), "from the west");
		assertEquals(List.of(), find(line, 3.5, 4.1, 2.3, 4.1).ends(), "short of it");
	}

	@Test
	void olderTrackBesideTheGridSaysSo() {
		List<TrackPlan.Piece> line = line(new TrackPlan.End(2 * T, 2 * T, 0), 0);
		TrackEnds.Found f = find(line, 2, 1, 2, 1);
		assertTrue(f.older() && f.ends().isEmpty() && f.any());
		assertEquals(TrackEnds.Found.NOTHING, find(line, 2, -0.5, 2, -0.5));
	}
}
