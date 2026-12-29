package dev.throughput.nat;

/**
 * Building straight over what stands there: a better belt over a lesser one, a steel chest over a wooden one, or the same thing turned
 * another way. The core decides, in {@code over.rs}; this says the same beforehand, for the outline.
 */
public final class Over {
	private Over() {
	}

	/** Whether {@code e} may be built over {@code o}, which stands where it would come. */
	public static boolean takes(Protos.EntityProto old, ChunkData.Entity o, Protos.EntityProto p, ChunkData.Entity e) {
		if (p.group() == 0 || p.group() != old.group()) {
			return false;
		}

		int turn = e.dir() - o.dir() & 15;
		boolean splits = splits(p);

		if (belt(p) && belt(old) && splits != splits(old)) {
			// A splitter over one or two belts, or a belt over either half of it.
			return turn == 0;
		}

		if (e.x() != o.x() || e.z() != o.z() || p.w() != old.w() || p.h() != old.h()) {
			return false;
		}

		boolean another = !same(o, e);
		boolean under = goesUnder(p);

		if (under && goesUnder(old)) {
			return another && turn == 0;
		} else if (under || goesUnder(old)) {
			// One that parts the lanes takes any way round.
			return (turn & (parts(p) || parts(old) ? 3 : 7)) == 0;
		}

		return another || (p.turnsOver() >> (turn >> 2) & 1) != 0;
	}

	/** The same thing once more, which can only be turned. */
	public static boolean same(ChunkData.Entity o, ChunkData.Entity e) {
		return o.proto() == e.proto() && o.quality() == e.quality();
	}

	/** Whether a thing is two tiles wide where the belts it may take the place of are one. */
	public static boolean splits(Protos.EntityProto p) {
		return belt(p) && p.variant() == Layout.BELT_SPLITTER;
	}

	private static boolean goesUnder(Protos.EntityProto p) {
		return belt(p) && p.variant() == Layout.BELT_UNDERGROUND;
	}

	private static boolean parts(Protos.EntityProto p) {
		return belt(p) && p.variant() == Layout.BELT_LANE_SPLITTER;
	}

	private static boolean belt(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_BELT;
	}
}
