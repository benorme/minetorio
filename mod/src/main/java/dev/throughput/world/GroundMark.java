package dev.throughput.world;

import com.mojang.serialization.Codec;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.minecraft.world.level.ChunkPos;

/**
 * What the ground of one of the game's chunks was laid from, kept with the
 * chunk: the rules, then each tile's id, row by row. Without it a hole somebody
 * dug could not be told from ground that has changed.
 */
@SuppressWarnings("UnstableApiUsage")
record GroundMark(int[] of) {
	/** Tiles along one of the game's chunks. */
	static final int TILES = Scale.GAME_CHUNK / Scale.BLOCKS_PER_TILE;

	static final AttachmentType<GroundMark> TYPE = AttachmentRegistry.create(Throughput.id("laid"),
			b -> b.persistent(Codec.INT_STREAM.xmap(s -> new GroundMark(s.toArray()), l -> IntStream.of(l.of))));

	static GroundMark from(int stamp, ChunkData data, ChunkPos pos) {
		int[] of = new int[1 + TILES * TILES];
		int x0 = Scale.tile(pos.getMinBlockX());
		int z0 = Scale.tile(pos.getMinBlockZ());
		of[0] = stamp;

		for (int i = 0; i < TILES * TILES; i++) {
			of[i + 1] = data.tile(x0 + i % TILES, z0 + i / TILES);
		}

		return new GroundMark(of);
	}

	/** Whether this can be compared tile by tile with ground laid by these rules. */
	boolean by(int stamp) {
		return this.of.length == 1 + TILES * TILES && this.of[0] == stamp;
	}

	int tile(int i) {
		return this.of[i + 1];
	}

	/** Loads the class, for the registry. */
	static void register() {
	}
}
