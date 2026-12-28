package dev.throughput.client.render;

import dev.throughput.world.Scale;
import net.minecraft.util.LightCoordsUtil;

/** Reach of the moving layer; distances are in blocks. Constants until there is a settings screen. */
final class RenderConfig {
	/** Sim chunks around the camera's own in which anything moves: 96 to 128 tiles. */
	static final int NEAR_CHUNKS = 3;
	/** The same for items on belts. */
	static final int ITEM_CHUNKS = 2;
	/** Machines hold still beyond this, 48 tiles; arms, guns and gates do not. */
	static final float SPIN_DISTANCE = 48 * Scale.BLOCKS_PER_TILE;
	/** The surfaces of belts do so beyond this, 64 tiles. */
	static final float BELT_DISTANCE = 64 * Scale.BLOCKS_PER_TILE;
	/** Parts of machines with a smaller radius than this, to a block of distance, are left out: some three pixels across. */
	static final float SMALLEST = 0.002f;
	/** Items on belts are left out beyond this, 80 tiles: a few pixels wide, and most of the work. */
	static final float ITEM_DISTANCE = 80 * Scale.BLOCKS_PER_TILE;
	/** Up to here they are full size. */
	static final float ITEM_FULL = 56 * Scale.BLOCKS_PER_TILE;
	/** Beyond these, 64 and 96 tiles, every other robot is drawn, then every fourth. */
	static final float ROBOTS_HALF = 64 * Scale.BLOCKS_PER_TILE;
	static final float ROBOTS_QUARTER = 96 * Scale.BLOCKS_PER_TILE;
	static final float LABEL_DISTANCE = 64 * Scale.BLOCKS_PER_TILE;
	static final int FULL_BRIGHT = LightCoordsUtil.pack(15, 15);

	private RenderConfig() {
	}
}
