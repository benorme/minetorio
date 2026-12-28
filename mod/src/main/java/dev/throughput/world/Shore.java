package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import net.minecraft.core.BlockPos;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.material.FluidState;

/**
 * Minecraft's own water as a pump of the sim finds it. The sim knows no tiles in an
 * ordinary world, so it is told of the one the pump draws from before it is built.
 */
public final class Shore {
	/** Name of the tile the sim is told of. */
	static final String WATER = "water";
	/** Blocks that the water may lie below the ground the pump stands on: a river's bank is often one higher. */
	private static final int BELOW = 2;

	private Shore() {
	}

	/** Whether this kind draws from the ground. */
	public static boolean draws(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_PUMP && p.variant() == Layout.PUMP_GROUND;
	}

	/** The tile before a pump, which it draws from. */
	static int intakeX(ChunkData.Entity e) {
		return (e.x() >> 8) + (e.dir() == 4 ? 1 : e.dir() == 12 ? -1 : 0);
	}

	static int intakeZ(ChunkData.Entity e) {
		return (e.z() >> 8) + (e.dir() == 8 ? 1 : e.dir() == 0 ? -1 : 0);
	}

	/** Whether a pump standing on this height finds water before it. The same on both sides, so that its outline tells. */
	public static boolean wet(BlockGetter level, int y, ChunkData.Entity e) {
		return wet(level, y, intakeX(e), intakeZ(e));
	}

	/** Water from edge to edge of a tile, at rest, and nothing solid above it. */
	static boolean wet(BlockGetter level, int y, int tx, int tz) {
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int i = 0; i < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; i++) {
			pos.set(Scale.block(tx) + i % Scale.BLOCKS_PER_TILE, 0, Scale.block(tz) + i / Scale.BLOCKS_PER_TILE);
			boolean found = false;

			for (int down = 1; down <= 1 + BELOW && !found; down++) {
				FluidState f = level.getFluidState(pos.setY(y - down));
				found = f.is(FluidTags.WATER) && f.isSource();

				if (!found && Obstacles.stands(level.getBlockState(pos))) {
					return false;
				}
			}

			if (!found) {
				return false;
			}
		}

		return true;
	}
}
