package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.Mth;
import net.minecraft.world.level.BlockGetter;

/**
 * Where a fish is: under the surface its block stands on, half as big as it is drawn,
 * and turned its own way. {@code x, z} is its middle and {@code up} the height of its
 * underside, in blocks from the block the mesh is made with.
 */
record Swimmer(float x, float up, float z, float cos, float sin, int quarters) {
	static final float SIZE = 0.5f;
	/** Its underside where there is room: the middle of it is then a block and a half below the surface. */
	static final float DEEP = -1.8f;
	/** How far off the bed it keeps. */
	private static final float OFF_BED = 0.05f;
	/** Blocks of water to look for: with so many there is room. */
	private static final int ROOM = 2;
	/** Blocks from its middle to its nose. */
	private static final float HALF = 0.5f;

	/** Of a fish over the tile {@code tx, tz}, whose lowest block is {@code pos}. */
	static Swimmer of(BlockGetter level, BlockPos pos, ChunkData.Entity e, Protos.EntityProto p, int tx, int tz) {
		float x = (float) Scale.blocks(e.minX(p) - tx + e.width(p) / 2.0);
		float z = (float) Scale.blocks(e.minZ(p) - tz + e.depth(p) / 2.0);
		int water = ROOM + 1;

		// The banks do not count, only the water it is in.
		for (int i = 0; i < 4; i++) {
			int n = water(level, pos.offset(Mth.floor(x + (i % 2 == 0 ? -HALF : HALF - 0.01f)), 0, Mth.floor(z + (i / 2 == 0 ? -HALF : HALF - 0.01f))));
			water = n > 0 ? Math.min(water, n) : water;
		}

		// Neighbours have ids in a row, so a step must be far from any even part of a turn.
		double turn = e.id() * 0.61803398875 % 1 * Math.TAU;
		return new Swimmer(x, water > ROOM ? 0 : Math.max(DEEP, OFF_BED - water), z, (float) Math.cos(turn), (float) Math.sin(turn), (int) Math.round(turn / Math.TAU * 4) & 3);
	}

	/** Blocks of water below a place, as far as it matters. */
	private static int water(BlockGetter level, BlockPos pos) {
		int n = 0;

		while (n < ROOM && !level.getFluidState(pos.below(n + 1)).isEmpty()) {
			n++;
		}

		return n;
	}

	BakedTpModel.BakedQuad place(BakedTpModel.BakedQuad q) {
		float[] pos = new float[12];

		for (int i = 0; i < 12; i += 3) {
			float dx = (q.pos()[i] - this.x) * SIZE;
			float dz = (q.pos()[i + 2] - this.z) * SIZE;
			pos[i] = this.x + dx * this.cos - dz * this.sin;
			pos[i + 1] = this.up + q.pos()[i + 1] * SIZE;
			pos[i + 2] = this.z + dx * this.sin + dz * this.cos;
		}

		Direction face = q.face();

		for (int i = 0; i < this.quarters && face.getAxis().isHorizontal(); i++) {
			face = face.getClockWise();
		}

		return new BakedTpModel.BakedQuad(pos, q.uv(), face, q.glow(), q.color(), q.strip(), q.light(), q.glass(), q.full());
	}
}
