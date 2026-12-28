package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import net.minecraft.core.Direction;
import org.junit.jupiter.api.Test;

class VolumeTest {
	private static ModelBox box(String json, int pixels) {
		return ModelBox.read(JsonParser.parseString(json).getAsJsonObject(),
				ModelBox.unit(JsonParser.parseString("{\"pixels_per_block\":" + pixels + "}").getAsJsonObject()));
	}

	/** Quarters of a tile filled from the ground up over the middle of a tile, whatever the scale. */
	private static int quarters(Volume v, double x) {
		long column = v.at((int) Scale.blocks(x), 0);
		int n = 0;

		for (int up = 0; up < Volume.LEVELS; up++) {
			n += Volume.quarters(column, up);
		}

		return n;
	}

	@Test
	void finerModelsFillTheSameBlocks() {
		Volume v = new Volume(2, 1);
		v.add(box("{\"from\":[0,0,0],\"to\":[32,48,32]}", 32));

		for (int x = 0; x < Scale.BLOCKS_PER_TILE; x++) {
			assertEquals(6 * Scale.BLOCKS_PER_TILE, quarters(v, x / (double) Scale.BLOCKS_PER_TILE), "a tile and a half up");
		}

		assertEquals(0, quarters(v, 1));
		assertEquals(Scale.blocks(1.5), v.top());
	}

	/** The highest a machine may stand still fits in a column. */
	@Test
	void theTopLevelIsKept() {
		Volume v = new Volume(1, 1);
		v.add(box("{\"from\":[0,0,0],\"to\":[16,400,16]}", 16));
		assertEquals(Volume.LEVELS, Volume.height(v.at(0, 0)));
		assertEquals(4, Volume.quarters(v.at(0, 0), Volume.LEVELS - 1));
		assertEquals(4 * Volume.LEVELS, quarters(v, 0));
	}

	/** A post three tiles tall laid on its side, west to east. */
	@Test
	void aTurnedBoxFillsWhereItLies() {
		Volume v = new Volume(3, 1);
		v.add(box("{\"from\":[0,0,0],\"to\":[16,48,16],\"rotation\":{\"axis\":[0,0,1],\"angle\":-90,\"origin\":[0,0,0]}}", 16).fitted(1, 0, 0));
		assertEquals(0, quarters(v, 0), "below the ground");
		v.add(box("{\"from\":[0,0,0],\"to\":[16,48,16],\"rotation\":{\"axis\":[0,0,1],\"angle\":-90,\"origin\":[8,8,8]}}", 16));

		for (int x = 0; x < 3; x++) {
			assertEquals(4 * Scale.BLOCKS_PER_TILE, quarters(v, x), "tile " + x);
		}
	}

	/** A brace at 45 degrees must not fill the corner above it. */
	@Test
	void aBraceLeavesTheAirAboveItFree() {
		Volume v = new Volume(3, 1);
		v.add(box("{\"from\":[0,0,4],\"to\":[4,66,12],\"rotation\":{\"axis\":[0,0,1],\"angle\":-45,\"origin\":[0,0,8]}}", 16));
		assertEquals(0, Volume.quarters(v.at(0, 0), 2 * Scale.BLOCKS_PER_TILE), "nothing two tiles above its foot");
		assertEquals(0, Volume.quarters(v.at(Scale.block(2), 0), 0), "nothing under its top");
		assertTrue(Volume.height(v.at(Scale.block(2), 0)) > Scale.BLOCKS_PER_TILE);
	}

	/** The art says how wide and high the square is that one bumps into; the footprint must have room for it wherever the rock lies. */
	@Test
	void aRockIsSolidWhereItLies() {
		int rocks = 0;

		for (String name : ModelInfo.families().get("rocks")) {
			ModelInfo m = ModelInfo.of(name);
			Protos.EntityProto p = new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
			Volume v = Volume.filled(p);
			rocks++;

			for (int i = 0; i < 500; i++) {
				ChunkData.Entity e = new ChunkData.Entity(1, 0, i * 977 - 200_000, i * 1361 - 300_000, 0, 0, 0);
				int[] square = m.solid()[m.wild().look(e.x(), e.z(), 0)];
				double wide = square[0] * m.wild().scale(e.x(), e.z()) / 16;
				double high = square[1] * m.wild().scale(e.x(), e.z()) / 16;
				int x0 = Scale.block(e.minX(p));
				int z0 = Scale.block(e.minZ(p));
				int full = 0;

				for (int b = 0; b < Scale.block(p.w()) * Scale.block(p.h()); b++) {
					long column = v.column(e, p, x0 + b % Scale.block(p.w()), z0 + b / Scale.block(p.w()));
					assertTrue(Volume.quarters(column, 0) > 0, "every block of it answers to the rock: " + name);

					if (column != 1) {
						full++;
						assertEquals(high, Volume.height(column) - 1 + Volume.quarters(column, Volume.height(column) - 1) / 4.0, 0.13, name);
					}
				}

				int side = (int) Math.round(Math.sqrt(full));
				assertTrue(Math.abs(side - wide) < 1.01 && full > 0 && full >= (side - 1) * side, name + " is " + full + " blocks for a square of " + wide);
				assertEquals(high, v.top(e), 0.13, name);
			}
		}

		assertEquals(17, rocks);
	}

	@Test
	void tilesAndBlocksAgreeOnBothSidesOfTheOrigin() {
		for (int tile = -70; tile <= 70; tile++) {
			for (int i = 0; i < Scale.BLOCKS_PER_TILE; i++) {
				assertEquals(tile, Scale.tile(Scale.block(tile) + i));
				assertEquals(tile >> 5, Scale.chunk(Scale.block(tile) + i));
				assertEquals(Scale.block(tile) + i >> 4, Scale.gameChunk(tile));
			}
		}
	}

	@Test
	void turnedFacesTakeTheNearestDirection() {
		assertEquals(Direction.UP, ModelBox.nearest(0.5f, 0.6f, 0));
		assertEquals(Direction.NORTH, ModelBox.nearest(0.7f, 0, -0.7f));
		assertEquals(Direction.WEST, ModelBox.nearest(-0.9f, 0.1f, 0.2f));
	}
}
