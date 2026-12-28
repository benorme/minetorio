package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.List;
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

	/** Whoever stands on foot against a rock must not have their eyes in it, wherever it lies and whichever way it is turned. */
	@Test
	void nobodyLooksAtARockFromInside() {
		int rocks = 0;
		List<String> all = new ArrayList<>(ModelInfo.families().get("rocks"));
		all.addAll(ModelInfo.families().get("remains"));

		for (String name : all) {
			ModelInfo m = ModelInfo.of(name);
			Protos.EntityProto p = new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
			Volume v = Volume.filled(p);
			int w = Scale.block(p.w());
			int h = Scale.block(p.h());
			int inside = 0;
			int stood = 0;
			rocks++;

			for (int i = 0; i < 300; i++) {
				ChunkData.Entity e = new ChunkData.Entity(1, 0, i * 977 - 200_000, i * 1361 - 300_000, 0, 0, 0);
				ModelInfo.Rock rock = m.rocks()[m.wild().look(e.x(), e.z(), 0)];
				float size = m.wild().scale(e.x(), e.z());
				double turn = 2 * Math.PI * m.wild().turn(e.x(), e.z()) / m.wild().turns();
				double[][] up = new double[w + 2][h + 2];
				double top = 0;

				for (int x = 0; x < w; x++) {
					for (int z = 0; z < h; z++) {
						long column = v.column(e, p, Scale.block(e.minX(p)) + x, Scale.block(e.minZ(p)) + z);
						int n = Volume.height(column);
						assertTrue(n > 0, "every block of it answers to the rock: " + name);
						up[x + 1][z + 1] = n - 1 + Volume.quarters(column, n - 1) / 4.0;
						top = Math.max(top, up[x + 1][z + 1]);
					}
				}

				// A quarter of a block is the finest there is.
				assertTrue(top >= v.top(e) / 2 - 0.125 && top <= v.top(e) + 0.25, name + " is " + top + " high, not " + v.top(e));

				for (double x = -0.7; x < w + 0.7; x += 0.1) {
					for (double z = -0.7; z < h + 0.7; z += 0.1) {
						double floor = 0;

						for (int k = 0; k < 4; k++) {
							floor = Math.max(floor, up[(int) Math.clamp(x + (k & 1) * 0.6 - 0.3 + 1, 0, w + 1)][(int) Math.clamp(z + (k >> 1) * 0.6 - 0.3 + 1, 0, h + 1)]);
						}

						// Too high to step onto from the ground.
						if (floor > 0.6) {
							continue;
						}

						double dx = (x - w / 2.0 - m.wild().stray(e.x(), e.z(), e.minX(p), p.w(), true) * Scale.BLOCKS_PER_TILE) / size;
						double dz = (z - h / 2.0 - m.wild().stray(e.x(), e.z(), e.minZ(p), p.h(), false) * Scale.BLOCKS_PER_TILE) / size;
						double at = rock.at((float) (dx * Math.cos(turn) + dz * Math.sin(turn)), (float) (dz * Math.cos(turn) - dx * Math.sin(turn))) * size / 16;
						stood++;
						inside += at > floor + 1.62 ? 1 : 0;
					}
				}
			}

			// A block covered by less than a third is left out, and the side of a shell is steeper than a rock's: there it is seldom, not never.
			assertTrue(inside * 1000L < stood * (ModelInfo.families().get("rocks").contains(name) ? 1L : 2L), name + ": eyes inside at " + inside + " of " + stood + " places");
		}

		assertTrue(rocks >= 25, "some went missing");
	}

	/** One walks up to a trunk and not to its tile: what is solid is the block it stands in, and at most the ones it reaches well into. */
	@Test
	void aTreeIsSolidWhereItStands() {
		int trees = 0;

		for (String name : ModelInfo.families().get("trees")) {
			ModelInfo m = ModelInfo.of(name);
			Protos.EntityProto p = new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
			Volume v = Volume.filled(p);

			// Low enough to walk through, all of it.
			if (m.boxes().isEmpty()) {
				continue;
			}

			trees++;
			int full = 0;
			int n = 2000;

			for (int i = 0; i < n; i++) {
				ChunkData.Entity e = new ChunkData.Entity(1, 0, i * 977 - 200_000, i * 1361 - 300_000, 0, 0, 0);
				double x = Scale.blocks(e.minX(p) + p.w() / 2.0 + m.wild().stray(e.x(), e.z(), e.minX(p), p.w(), true));
				double z = Scale.blocks(e.minZ(p) + p.h() / 2.0 + m.wild().stray(e.x(), e.z(), e.minZ(p), p.h(), false));
				long under = v.column(e, p, (int) Math.floor(x), (int) Math.floor(z));
				assertTrue(under > 1, name + " can be walked through at its middle");

				for (int bx = Scale.block(e.minX(p)); bx < Scale.block(e.minX(p) + p.w()); bx++) {
					for (int bz = Scale.block(e.minZ(p)); bz < Scale.block(e.minZ(p) + p.h()); bz++) {
						full += v.column(e, p, bx, bz) > 1 ? 1 : 0;
					}
				}
			}

			// Only one of them lies, on 16 blocks. The thickest that stands is a little wider than a block.
			assertTrue(full >= n && full < n * (name.equals("dead-dry-hairy-tree") ? 5 : 2.5), name + " fills " + full / (double) n + " blocks");
		}

		assertTrue(trees > 10, trees + " trees");
	}

	/**
	 * Turned every way and rounded to blocks, rocks still lie about the places the core gives them. They are put where their
	 * footprint fits the tiles. Few in a real world are, but there a mistake goes to one side, elsewhere it would even out.
	 */
	@Test
	void rocksLieWhereTheCoreHasThem() {
		for (String name : ModelInfo.families().get("rocks")) {
			ModelInfo m = ModelInfo.of(name);

			// Thinner than a block where four of them meet, it can only fill one.
			if (m.w() == 1) {
				continue;
			}

			Protos.EntityProto p = new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
			Volume v = Volume.filled(p);
			double offX = 0;
			double offZ = 0;
			int n = 4000;

			for (int i = 0; i < n; i++) {
				ChunkData.Entity e = new ChunkData.Entity(1, 0, (i * 7 - 9000) * 256 + p.w() % 2 * 128, (i * 11 - 20_000) * 256 + p.h() % 2 * 128, 0, 0, 0);
				int x0 = Scale.block(e.minX(p));
				int z0 = Scale.block(e.minZ(p));
				double sumX = 0;
				double sumZ = 0;
				int full = 0;

				for (int x = x0; x < x0 + Scale.block(p.w()); x++) {
					for (int z = z0; z < z0 + Scale.block(p.h()); z++) {
						if (v.column(e, p, x, z) != 1) {
							sumX += x + 0.5;
							sumZ += z + 0.5;
							full++;
						}
					}
				}

				offX += sumX / full - Scale.blocks(e.x() / 256.0);
				offZ += sumZ / full - Scale.blocks(e.z() / 256.0);
			}

			assertEquals(0, offX / n, 0.12, name + " to the east");
			assertEquals(0, offZ / n, 0.12, name + " to the south");
		}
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
