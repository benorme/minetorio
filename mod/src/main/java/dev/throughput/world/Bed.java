package dev.throughput.world;

import net.minecraft.world.level.block.state.BlockState;

/**
 * The beds of lakes that somebody fills or digs out again. How deep water is depends on where the
 * shore is, so ground made in a lake slopes off under the water like any other, and the bed beside
 * it is laid again. What a column was laid with is not kept: it is as deep as the water in it, and if
 * it is not just what that depth would have been laid with, somebody has built or dug there and
 * it stays as it is.
 */
final class Bed {
	/** The blocks at one place, by height. */
	interface Column {
		BlockState get(int y);

		void set(int y, BlockState now);
	}

	private Bed() {
	}

	/** Blocks of water from the level of the ground down. */
	private static int depth(Column c) {
		int depth = 0;

		while (depth <= Relief.DEEPEST && !c.get(Surfaces.GROUND_Y - depth).getFluidState().isEmpty()) {
			depth++;
		}

		return depth;
	}

	/** Gives a column of a tile that is and stays water the depth it has now. Returns how many blocks that changed. */
	static int settle(Terrain t, int x, int z, Column c) {
		t.look(x, z);
		int now = t.depth;
		int was = depth(c);

		if (now < 0 || was == now || was > Relief.DEEPEST) {
			return 0;
		}

		Ground lake = t.kind(x, z);
		t.pool(lake, x, z, was);

		for (int y = Terrain.SOIL_Y; y <= Surfaces.GROUND_Y; y++) {
			if (c.get(y) != t.at(y)) {
				return 0;
			}
		}

		int changed = 0;
		t.pool(lake, x, z, now);

		for (int y = Terrain.SOIL_Y; y <= Surfaces.GROUND_Y; y++) {
			if (c.get(y) != t.at(y)) {
				c.set(y, t.at(y));
				changed++;
			}
		}

		return changed;
	}

	/**
	 * What somebody put into the water of a tile that is to be ground now, from {@link Terrain#SOIL_Y}
	 * up a bit for each block. {@code lake} is what the tile was. Leaves {@code t} at another column.
	 */
	static int built(Terrain t, Ground lake, int x, int z, Column c) {
		int bits = 0;
		int was = depth(c);
		t.pool(lake, x, z, Math.min(was, Relief.DEEPEST));

		for (int y = Terrain.SOIL_Y; y <= Surfaces.GROUND_Y; y++) {
			BlockState is = c.get(y);

			if (is != t.at(y) && !is.isAir() && is.getFluidState().isEmpty() && !is.canBeReplaced()) {
				bits |= 1 << y - Terrain.SOIL_Y;
			}
		}

		return bits;
	}
}
