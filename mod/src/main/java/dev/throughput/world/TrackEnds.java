package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * Where laying goes on from when one points at track that lies there. At the last piece of a line that is its free end,
 * wherever on the piece one points and from wherever one looks; so is the ground right behind that end. At a piece further
 * back a line branches off from the joint that is nearer, and to which side is seen from where one points then, as with a
 * first piece. In tiles.
 */
public final class TrackEnds {
	/** How far from the middle of the track its sleepers reach. */
	private static final double WIDE = 1;
	/** How far before a free end the ground still belongs to it. */
	private static final double AHEAD = 1.25;
	/** What lies this little behind the end of a piece is still on it. */
	private static final double ROUND = 0.1;
	private static final double STEP = 0.2;

	/** What was found: the ends to go on from, none if one does not point at track; or that it is older track, which nothing new joins. */
	public record Found(List<TrackPlan.End> ends, boolean older) {
		public static final Found NOTHING = new Found(List.of(), false);

		/** Whether one points at track, so that the click is meant for it. */
		public boolean any() {
			return this.older || !this.ends.isEmpty();
		}
	}

	/** The track round a place. */
	public interface Near {
		List<ChunkData.Rail> at(double x, double z);
	}

	private TrackEnds() {
	}

	/**
	 * One's look comes down to the height of the sleepers at {@code highX}, {@code highZ} and to the ground at {@code groundX},
	 * {@code groundZ}, further off. On that way it meets the track: from above, from the side or from ahead.
	 */
	public static Found find(Near near, double highX, double highZ, double groundX, double groundZ) {
		List<ChunkData.Rail> rails = near.at((highX + groundX) / 2, (highZ + groundZ) / 2).stream().filter(r -> by(r, highX, highZ, groundX, groundZ)).toList();
		int steps = 1 + (int) (Math.hypot(groundX - highX, groundZ - highZ) / STEP);
		ChunkData.Rail on = null;
		double x = highX;
		double z = highZ;

		for (int i = 0; i <= steps && on == null && !rails.isEmpty(); i++) {
			x = highX + (groundX - highX) * i / steps;
			z = highZ + (groundZ - highZ) * i / steps;
			on = on(rails, x, z);
		}

		if (on == null) {
			TrackPlan.End e = before(near, groundX, groundZ);
			return e == null ? Found.NOTHING : new Found(List.of(e), false);
		} else if (!TrackGrid.on(on)) {
			return new Found(List.of(), true);
		}

		List<TrackPlan.End> ends = low(on);
		List<TrackPlan.End> free = ends.stream().filter(e -> free(near, e)).toList();

		if (!free.isEmpty()) {
			return new Found(free, false);
		}

		TrackPlan.End joint = null;

		for (TrackPlan.End e : ends) {
			joint = joint == null || off(e, x, z) < off(joint, x, z) ? e : joint;
		}

		return joint == null ? Found.NOTHING : new Found(List.of(joint, joint.back()), false);
	}

	/** Whether a piece may lie on the way between two places: a bend stays within the box of its ends. */
	private static boolean by(ChunkData.Rail r, double x0, double z0, double x1, double z1) {
		return Math.min(r.ax(), r.bx()) <= (Math.max(x0, x1) + WIDE) * Layout.FX && Math.max(r.ax(), r.bx()) >= (Math.min(x0, x1) - WIDE) * Layout.FX
				&& Math.min(r.az(), r.bz()) <= (Math.max(z0, z1) + WIDE) * Layout.FX && Math.max(r.az(), r.bz()) >= (Math.min(z0, z1) - WIDE) * Layout.FX;
	}

	/** The piece under a place: of several the one whose middle is nearest. */
	private static ChunkData.@Nullable Rail on(List<ChunkData.Rail> rails, double x, double z) {
		ChunkData.Rail best = null;
		double least = WIDE;

		for (ChunkData.Rail r : rails) {
			// What is raised passes over it.
			if (r.aHigh() && r.bHigh() || ahead(new TrackPlan.End(r.ax(), r.az(), r.aDir()), x, z) > ROUND || ahead(new TrackPlan.End(r.bx(), r.bz(), r.bDir()), x, z) > ROUND) {
				continue;
			}

			TrackPath path = new TrackPath(r);

			for (double d = 0; d <= path.length(); d += STEP) {
				TrackPath.At p = path.at(d);
				double far = Math.hypot(p.x() - x, p.z() - z);

				if (far < least) {
					best = r;
					least = far;
				}
			}
		}

		return best;
	}

	/** The free end right behind which a place on the ground lies. */
	private static TrackPlan.@Nullable End before(Near near, double x, double z) {
		TrackPlan.End best = null;

		for (ChunkData.Rail r : near.at(x, z)) {
			for (TrackPlan.End e : TrackGrid.on(r) ? low(r) : List.<TrackPlan.End>of()) {
				double ahead = ahead(e, x, z);
				double off = off(e, x, z);

				if (ahead >= 0 && ahead <= AHEAD && Math.sqrt(Math.max(0, off * off - ahead * ahead)) <= WIDE && (best == null || off < off(best, x, z)) && free(near, e)) {
					best = e;
				}
			}
		}

		return best;
	}

	/** Its ends that lie on the ground. */
	private static List<TrackPlan.End> low(ChunkData.Rail r) {
		TrackPlan.End a = new TrackPlan.End(r.ax(), r.az(), r.aDir());
		TrackPlan.End b = new TrackPlan.End(r.bx(), r.bz(), r.bDir());
		return r.aHigh() ? r.bHigh() ? List.of() : List.of(b) : r.bHigh() ? List.of(a) : List.of(a, b);
	}

	/** Whether nothing goes on from an end yet. */
	private static boolean free(Near near, TrackPlan.End e) {
		return near.at(e.x() / (double) Layout.FX, e.z() / (double) Layout.FX).stream().noneMatch(o -> joins(e, o));
	}

	/** Whether a piece goes on from an end. */
	public static boolean joins(TrackPlan.End e, ChunkData.Rail o) {
		TrackPlan.End b = e.back();
		return o.ax() == b.x() && o.az() == b.z() && o.aDir() == b.dir() || o.bx() == b.x() && o.bz() == b.z() && o.bDir() == b.dir();
	}

	private static double off(TrackPlan.End e, double x, double z) {
		return e.from(x * Layout.FX, z * Layout.FX) / Layout.FX;
	}

	/** How far a place lies beyond an end, the way out of it. */
	private static double ahead(TrackPlan.End e, double x, double z) {
		double way = TrackPath.heading(e.dir());
		return (x - e.x() / (double) Layout.FX) * Math.sin(way) - (z - e.z() / (double) Layout.FX) * Math.cos(way);
	}
}
