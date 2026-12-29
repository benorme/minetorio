package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.junit.jupiter.api.Test;

/** An island made in a lake tile by tile has the same slopes under the water as one that was there from the beginning. */
class BedTest {
	private static final int GRASS = 0;
	private static final int WATER = 1;
	private static final int DEEP = 2;
	private static final Ground[] TABLE;
	private static final int LEVELS = Surfaces.GROUND_Y - Terrain.SOIL_Y + 1;
	private static final BlockState PLANKS;

	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
		TABLE = new Ground[] {of("grass-1", Layout.GROUND_TURF), of("water", Layout.GROUND_WATER), of("deepwater", Layout.GROUND_WATER)};
		PLANKS = Blocks.OAK_PLANKS.defaultBlockState();
	}

	private static Ground of(String name, int ground) {
		return Ground.of(new Protos.TileProto(name, ground, Laid.art(name)));
	}

	/** Two by two sim chunks of lake with a shore in the west, and the blocks in them. */
	private static final class World {
		final Map<Long, Short> made = new HashMap<>();
		final Map<Long, BlockState[]> columns = new HashMap<>();
		private final Map<Long, Relief> reliefs = new HashMap<>();
		private final Map<Long, ChunkData> chunks = new HashMap<>();

		static long key(int x, int z) {
			return (long) x << 32 | z & 0xFFFFFFFFL;
		}

		short tile(int x, int z) {
			return this.made.getOrDefault(key(x, z), (short) (x < 3 ? GRASS : x < 9 ? WATER : DEEP));
		}

		void make(int x, int z, int tile) {
			this.made.put(key(x, z), (short) tile);
			this.reliefs.clear();
			this.chunks.remove(key(x >> 5, z >> 5));
		}

		private ChunkData data(int cx, int cz) {
			return this.chunks.computeIfAbsent(key(cx, cz), k -> {
				short[] tiles = new short[1024];

				for (int i = 0; i < 1024; i++) {
					tiles[i] = tile(cx * 32 + i % 32, cz * 32 + i / 32);
				}

				return ChunkData.bare(cx, cz, tiles);
			});
		}

		Relief relief(int cx, int cz) {
			return this.reliefs.computeIfAbsent(key(cx, cz), k -> {
				ChunkData[] around = new ChunkData[9];

				for (int i = 0; i < 9; i++) {
					around[i] = data(cx + i % 3 - 1, cz + i / 3 - 1);
				}

				return new Relief(around, TABLE, Planet.GREEN);
			});
		}

		Terrain terrain(int x, int z) {
			int cx = Scale.chunk(x);
			int cz = Scale.chunk(z);
			return new Terrain(Planet.GREEN, relief(cx, cz), new Tiles(data(cx, cz), null));
		}

		void lay(int x, int z) {
			Terrain t = terrain(x, z);
			t.look(x, z);
			BlockState[] c = new BlockState[LEVELS];

			for (int i = 0; i < LEVELS; i++) {
				c[i] = t.at(Terrain.SOIL_Y + i);
			}

			this.columns.put(key(x, z), c);
		}

		void layTile(int x, int z) {
			for (int j = 0; j < 4; j++) {
				lay(x * 2 + j % 2, z * 2 + j / 2);
			}
		}

		World layAll() {
			for (int z = 0; z < 128; z++) {
				for (int x = 0; x < 128; x++) {
					lay(x, z);
				}
			}

			return this;
		}

		Bed.Column at(int x, int z) {
			BlockState[] c = this.columns.get(key(x, z));
			return new Bed.Column() {
				@Override
				public BlockState get(int y) {
					return c[y - Terrain.SOIL_Y];
				}

				@Override
				public void set(int y, BlockState now) {
					c[y - Terrain.SOIL_Y] = now;
				}
			};
		}

		boolean wet(int x, int z) {
			return tile(Scale.tile(x), Scale.tile(z)) != GRASS;
		}

		int depth(int x, int z) {
			int d = 0;

			while (!at(x, z).get(Surfaces.GROUND_Y - d).getFluidState().isEmpty()) {
				d++;
			}

			return d;
		}

		/** What {@link WorldSync} does with every chunk near a tile that has changed. */
		int settle() {
			int blocks = 0;

			for (int z = 0; z < 128; z++) {
				for (int x = 0; x < 128; x++) {
					if (wet(x, z)) {
						blocks += Bed.settle(terrain(x, z), x, z, at(x, z));
					}
				}
			}

			return blocks;
		}
	}

	/** Over the border between chunks, with a causeway to the shore. */
	private static List<int[]> island(Random random) {
		List<int[]> out = new ArrayList<>();

		for (int z = 0; z < 64; z++) {
			for (int x = 0; x < 64; x++) {
				if (Math.hypot(x - 32, z - 31) < 7 || z == 31 && x >= 3 && x < 32) {
					out.add(new int[] {x, z});
				}
			}
		}

		Collections.shuffle(out, random);
		return out;
	}

	private static void same(World a, World b, String what) {
		for (int z = 0; z < 128; z++) {
			for (int x = 0; x < 128; x++) {
				for (int y = Terrain.SOIL_Y; a.wet(x, z) && y <= Surfaces.GROUND_Y; y++) {
					assertSame(a.at(x, z).get(y), b.at(x, z).get(y), what + " at " + x + " " + y + " " + z);
				}
			}
		}
	}

	@Test
	void tileByTileIsAsAtOnce() {
		World slow = new World().layAll();
		World before = new World().layAll();
		World atOnce = new World();
		List<int[]> tiles = island(new Random(7));
		tiles.forEach(t -> atOnce.make(t[0], t[1], GRASS));
		atOnce.layAll();
		int blocks = 0;

		for (int i = 0; i < tiles.size(); i++) {
			int[] t = tiles.get(i);
			slow.make(t[0], t[1], GRASS);
			slow.layTile(t[0], t[1]);

			// A few at a time, as it is in the game.
			if (i % 9 == 0) {
				blocks += slow.settle();
			}
		}

		blocks += slow.settle();
		assertTrue(blocks > 2000, "the bed slopes up to the island: " + blocks);
		assertEquals(0, slow.settle(), "and then lies still");
		same(slow, atOnce, "island");

		// Taken away again, the lake is as deep as ever.
		for (int[] t : tiles) {
			slow.make(t[0], t[1], before.tile(t[0], t[1]));
		}

		tiles.forEach(t -> slow.layTile(t[0], t[1]));
		slow.settle();
		same(slow, before, "lake");
	}

	@Test
	void whatSomebodyBuiltInTheLakeStays() {
		World w = new World().layAll();
		// Beside the tile that is to be filled: a pillar up to the surface, a hole in the bed, a block on the bed.
		Bed.Column pillar = w.at(78, 60);
		Bed.Column hole = w.at(79, 60);
		Bed.Column block = w.at(78, 61);

		for (int y = Surfaces.GROUND_Y - w.depth(78, 60) + 1; y <= Surfaces.GROUND_Y; y++) {
			pillar.set(y, PLANKS);
		}

		hole.set(Surfaces.GROUND_Y - w.depth(79, 60), hole.get(Surfaces.GROUND_Y));
		int on = Surfaces.GROUND_Y - w.depth(78, 61) + 1;
		block.set(on, PLANKS);
		int[][] places = {{78, 60}, {79, 60}, {78, 61}};
		List<BlockState[]> was = new ArrayList<>();

		for (int[] at : places) {
			was.add(w.columns.get(World.key(at[0], at[1])).clone());
		}

		int deep = w.depth(79, 61);
		w.make(38, 30, GRASS);
		assertTrue(w.settle() > 0);
		assertTrue(w.depth(79, 61) < deep, "the bed beside them has risen");

		for (int i = 0; i < places.length; i++) {
			assertArrayEquals(was.get(i), w.columns.get(World.key(places[i][0], places[i][1])));
		}

		// And if ground is made over them, they are told from what we laid.
		Terrain t = w.terrain(78, 60);
		assertTrue((Bed.built(t, TABLE[DEEP], 78, 60, pillar) >> Surfaces.GROUND_Y - Terrain.SOIL_Y & 1) != 0);
		assertTrue((Bed.built(t, TABLE[DEEP], 78, 61, block) >> on - Terrain.SOIL_Y & 1) != 0);
		assertEquals(0, Bed.built(w.terrain(90, 90), TABLE[DEEP], 90, 90, w.at(90, 90)));
	}

	/** Chunks whose lakes lie as before are not looked through again, and no other is left out. */
	@Test
	void theShapeTellsWhichChunksToLookAt() {
		World w = new World();
		World then = new World();
		then.make(40, 20, GRASS);
		int same = 0;

		for (int tz = 0; tz < 64; tz += GroundMark.TILES) {
			for (int tx = 0; tx < 64; tx += GroundMark.TILES) {
				boolean differs = false;

				for (int i = 0; i < Scale.GAME_CHUNK * Scale.GAME_CHUNK; i++) {
					int x = Scale.block(tx) + i % Scale.GAME_CHUNK;
					int z = Scale.block(tz) + i / Scale.GAME_CHUNK;
					Terrain a = w.terrain(x, z);
					Terrain b = then.terrain(x, z);
					a.look(x, z);
					b.look(x, z);
					differs |= a.depth != b.depth;
				}

				int a = w.relief(tx >> 5, tz >> 5).shape(tx, tz, GroundMark.TILES);
				int b = then.relief(tx >> 5, tz >> 5).shape(tx, tz, GroundMark.TILES);

				if (differs) {
					assertNotEquals(a, b, "patch " + tx + " " + tz);
				} else if (a == b) {
					same++;
				}
			}
		}

		assertTrue(same > 40, "one tile is felt nearby only: " + same + " patches are as before");
	}
}
