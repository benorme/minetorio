package dev.throughput.world;

import dev.throughput.nat.Layout;

/**
 * How big the sim's tiles are in the game's blocks: the only place that knows.
 * The core counts in tiles and never hears of blocks; everything that stands in
 * the world goes through here, up as well as along.
 */
public final class Scale {
	/** 1, 2 or 4: tiles must fit whole into the game's chunks, and blocks whole into a model's units. */
	public static final int BLOCKS_PER_TILE = 2;
	/** Blocks to the core's unit of 1/256 tile. */
	public static final double FX = (double) BLOCKS_PER_TILE / Layout.FX;
	/** Blocks across a sim chunk. */
	public static final int CHUNK = Layout.CHUNK * BLOCKS_PER_TILE;
	/** Blocks across one of the game's chunks. */
	public static final int GAME_CHUNK = 16;
	/** The game's chunks across a sim chunk. */
	public static final int GAME_CHUNKS = CHUNK / GAME_CHUNK;

	private Scale() {
	}

	/** The tile a block belongs to, along x or z. */
	public static int tile(int block) {
		return Math.floorDiv(block, BLOCKS_PER_TILE);
	}

	/** The first block of a tile, along x or z. */
	public static int block(int tile) {
		return tile * BLOCKS_PER_TILE;
	}

	/** The sim chunk a block is in, along x or z. */
	public static int chunk(int block) {
		return Math.floorDiv(block, CHUNK);
	}

	/** The game's chunk a tile is in, along x or z. */
	public static int gameChunk(int tile) {
		return Math.floorDiv(block(tile), GAME_CHUNK);
	}

	/** A length or place in tiles, in blocks. */
	public static double blocks(double tiles) {
		return tiles * BLOCKS_PER_TILE;
	}

	/** A length or place in blocks, in tiles. */
	public static double tiles(double blocks) {
		return blocks / BLOCKS_PER_TILE;
	}
}
