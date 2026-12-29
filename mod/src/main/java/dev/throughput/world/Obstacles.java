package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.VegetationBlock;
import net.minecraft.world.level.block.state.BlockState;

/**
 * What stands on the ground and is not the sim's: a wall, a chest, a tree somebody
 * planted. The sim is told tile by tile where there is any in the lowest blocks, so
 * that nothing is built into it, by robots neither. What hangs higher keeps out only
 * what reaches so high, and that is seen to when a player builds.
 */
public final class Obstacles {
	/** Blocks above the ground of which the sim is told: one tile's height, which most machines fill. */
	static final int LEVELS = Scale.BLOCKS_PER_TILE;

	/** What is no higher than this can be walked over without noticing. */
	private static final double THIN = 0.125;

	private Obstacles() {
	}

	/** Whether a block keeps machines out. Grass, water, torches and carpets do not: they give way. */
	static boolean stands(BlockState s) {
		return !s.isAir() && !ours(s) && !s.canBeReplaced() && s.getCollisionShape(EmptyBlockGetter.INSTANCE, BlockPos.ZERO).max(Direction.Axis.Y) > THIN;
	}

	/** Whether one points through a block at the ground behind when building: grass and flowers, which are gone afterwards. */
	public static boolean through(BlockState s) {
		return !ours(s) && s.getFluidState().isEmpty() && (s.canBeReplaced() || s.getBlock() instanceof VegetationBlock && !stands(s));
	}

	/** Whether a block is there for the sim. */
	static boolean ours(BlockState s) {
		return s.is(Throughput.PART) || s.is(Throughput.ORE);
	}

	/** Tells whether the surface asked about has something on a tile itself. */
	public interface Own {
		boolean on(int tx, int tz);
	}

	/** What the sim should know of a tile of a surface whose machines stand on {@code y}. */
	public static boolean on(BlockGetter level, int y, int tx, int tz, Own own) {
		return any(level, y, tx, tz, 1, 1, LEVELS, own);
	}

	/** Whether there is room for a machine, up to its top. The same on both sides, so that its outline tells. */
	public static boolean clear(BlockGetter level, int y, ChunkData.Entity e, Protos.EntityProto p, Own own) {
		return !any(level, y, e.minX(p), e.minZ(p), e.width(p), e.depth(p), Math.max(LEVELS, (int) Math.ceil(Volume.of(p).top())), own);
	}

	/** Anything over a rectangle of tiles, up to some height. A machine that is not this surface's own is another sheet's. */
	private static boolean any(BlockGetter level, int y, int x0, int z0, int w, int d, int high, Own own) {
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int i = 0; i < w * d; i++) {
			int tx = x0 + i % w;
			int tz = z0 + i / w;

			for (int j = 0; j < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; j++) {
				pos.set(Scale.block(tx) + j % Scale.BLOCKS_PER_TILE, y, Scale.block(tz) + j / Scale.BLOCKS_PER_TILE);

				for (int up = 0; up < high; up++) {
					BlockState s = level.getBlockState(pos.setY(y + up));

					if (stands(s) || s.is(Throughput.PART) && !own.on(tx, tz)) {
						return true;
					}
				}
			}
		}

		return false;
	}
}
