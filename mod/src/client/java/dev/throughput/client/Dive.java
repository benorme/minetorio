package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import org.jspecify.annotations.Nullable;

/**
 * The other end of what goes on under the ground: a belt's or a pipe's. As the core joins them ({@code pairs_as_exit} and
 * {@code exit_of} for belts, {@code facing} for pipes), so that what is shown before one builds is what comes of it.
 */
final class Dive {
	/** What stands on a tile, or null. */
	@FunctionalInterface
	interface Ground {
		ChunkData.@Nullable Entity at(int tx, int tz);
	}

	/** The row of the table an entity is of. */
	@FunctionalInterface
	interface Kinds {
		Protos.@Nullable EntityProto of(int proto);
	}

	private Dive() {
	}

	static boolean dives(Protos.EntityProto p) {
		return p.around().under() > 0 && p.w() == 1 && p.h() == 1;
	}

	private static boolean belt(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_BELT;
	}

	private static int stepX(int dir) {
		return dir == 4 ? 1 : dir == 12 ? -1 : 0;
	}

	private static int stepZ(int dir) {
		return dir == 8 ? 1 : dir == 0 ? -1 : 0;
	}

	/**
	 * What {@code e} is joined to under the ground, or null. {@code built}: whether it stands there already, and so is an end of a
	 * known kind; what is about to be built becomes the end that is wanted.
	 */
	static ChunkData.@Nullable Entity other(ChunkData.Entity e, Protos.EntityProto p, boolean built, Ground ground, Kinds kinds) {
		if (!dives(p) || (e.dir() & 3) != 0) {
			return null;
		}

		return belt(p) ? belt(e, p, built, ground) : pipe(e, p, ground, kinds);
	}

	private static ChunkData.@Nullable Entity belt(ChunkData.Entity e, Protos.EntityProto p, boolean built, Ground ground) {
		int under = p.around().under();
		int back = e.dir() + 8 & 15;
		int shape = e.shape() & ~Layout.SHAPE_STOPPED;

		if (!built || shape == Layout.SHAPE_EXIT) {
			ChunkData.Entity from = nearest(e, e, under, back, ground);

			// An entrance leads to the nearest end before it. If that is an exit already, one between the two is no exit.
			if (from != null && entry(from) && (built || !leads(from, e, under, ground))) {
				return from;
			}
		}

		if (!built || shape == Layout.SHAPE_ENTRY) {
			ChunkData.Entity to = nearest(e, e, under, e.dir(), ground);
			return to != null && !entry(to) ? to : null;
		}

		return null;
	}

	private static boolean entry(ChunkData.Entity e) {
		return (e.shape() & ~Layout.SHAPE_STOPPED) == Layout.SHAPE_ENTRY;
	}

	/** Whether an entrance has its exit without {@code made}, which is not built yet. */
	private static boolean leads(ChunkData.Entity from, ChunkData.Entity made, int under, Ground ground) {
		ChunkData.Entity to = nearest(from, made, under, from.dir(), ground);
		return to != null && !entry(to);
	}

	/** The nearest end of the same belt one way that faces the same way. */
	private static ChunkData.@Nullable Entity nearest(ChunkData.Entity of, ChunkData.Entity like, int under, int way, Ground ground) {
		for (int n = 1; n <= under; n++) {
			ChunkData.Entity o = ground.at((of.x() >> 8) + stepX(way) * n, (of.z() >> 8) + stepZ(way) * n);

			if (o != null && o.proto() == like.proto() && o.dir() == like.dir()) {
				return o;
			}
		}

		return null;
	}

	/** Whether it is an end of a pipe under the ground. Unlike a belt's it faces the other end, and not the same way. */
	static boolean pipes(Protos.EntityProto p) {
		return dives(p) && !belt(p);
	}

	/**
	 * The way a pipe's end has to face where {@code e} is to be built to be joined to one that has no other end yet; the way {@code e}
	 * does if that will do, or if there is none.
	 */
	static int toward(ChunkData.Entity e, Protos.EntityProto p, Ground ground, Kinds kinds) {
		for (int turn : TURNS) {
			ChunkData.Entity t = new ChunkData.Entity(e.id(), e.proto(), e.x(), e.z(), e.dir() + turn & 15, e.quality(), e.shape());
			ChunkData.Entity o = pipe(t, p, ground, kinds);

			if (o != null && pipe(o, kinds.of(o.proto()), ground, kinds) == null) {
				return t.dir();
			}
		}

		return e.dir();
	}

	/** As it is, right round, and to either side. */
	private static final int[] TURNS = {0, 8, 4, 12};

	private static ChunkData.@Nullable Entity pipe(ChunkData.Entity e, Protos.EntityProto p, Ground ground, Kinds kinds) {
		int way = p.around().way() + e.dir() & 15;

		for (int n = 1; n <= p.around().under(); n++) {
			ChunkData.Entity o = ground.at((e.x() >> 8) + stepX(way) * n, (e.z() >> 8) + stepZ(way) * n);
			Protos.EntityProto q = o == null ? null : kinds.of(o.proto());

			if (q == null || !dives(q) || belt(q)) {
				continue;
			}

			int its = q.around().way() + o.dir() & 15;

			if (its == (way + 8 & 15)) {
				return n <= q.around().under() ? o : null;
			}

			// Whatever lies behind another that looks the same way is its to join.
			if (its == way) {
				return null;
			}
		}

		return null;
	}
}
