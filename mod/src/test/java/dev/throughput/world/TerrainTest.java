package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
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
import java.util.function.IntBinaryOperator;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.junit.jupiter.api.Test;

class TerrainTest {
	private static final int GRASS = 0;
	private static final int DIRT = 1;
	private static final int WATER = 2;
	private static final int DEEP = 3;
	private static final int LAVA = 4;
	private static final int NONE = Layout.TILE_NONE;
	private static final Ground[] TABLE;

	// Before anything that names a block.
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
		TABLE = new Ground[] {of("grass-1", Layout.GROUND_TURF), of("dirt-4", Layout.GROUND_SOIL), of("water", Layout.GROUND_WATER),
				of("deepwater", Layout.GROUND_WATER), of("lava", Layout.GROUND_LAVA)};
	}

	private static Ground of(String name, int ground) {
		return Ground.of(new Protos.TileProto(name, ground, Laid.art(name)));
	}

	/** A world given by what lies on each tile. */
	private record Map2(IntBinaryOperator tile, Planet planet) {
		ChunkData data(int cx, int cz) {
			short[] tiles = new short[1024];

			for (int i = 0; i < 1024; i++) {
				tiles[i] = (short) this.tile.applyAsInt(cx * 32 + i % 32, cz * 32 + i / 32);
			}

			return ChunkData.bare(cx, cz, tiles);
		}

		Relief relief(int cx, int cz) {
			ChunkData[] around = new ChunkData[9];

			for (int i = 0; i < 9; i++) {
				around[i] = data(cx + i % 3 - 1, cz + i / 3 - 1);
			}

			return new Relief(around, TABLE, this.planet);
		}

		Terrain terrain(int cx, int cz) {
			return new Terrain(this.planet, relief(cx, cz), new Tiles(data(cx, cz), null));
		}
	}

	/** Lakes with deep middles, two kinds of ground, and to the east and in one hole nothing known. */
	private static final Map2 MIXED = new Map2((x, z) -> {
		if (x > 40 + 6 * Math.sin(z / 5.0) || Math.hypot(x + 20, z + 20) < 9) {
			return NONE;
		}

		double h = Math.sin(x / 13.0) + Math.cos(z / 17.0) + 0.6 * Math.sin((x + z) / 5.0);
		return h < -0.9 ? DEEP : h < -0.3 ? WATER : h < 0.8 ? GRASS : DIRT;
	}, Planet.GREEN);

	private static final int LOW = -64 * 2;
	private static final int HIGH = 64 * 2;

	private static List<BlockState> column(Terrain t, int x, int z) {
		t.look(x, z);
		List<BlockState> out = new ArrayList<>();

		for (int y = Terrain.SOIL_Y; y < Surfaces.GROUND_Y + 40; y++) {
			out.add(t.at(y));
		}

		return out;
	}

	@Test
	void chunksComeOutTheSameInAnyOrder() {
		List<int[]> order = new ArrayList<>();

		for (int cz = -2; cz < 2; cz++) {
			for (int cx = -2; cx < 2; cx++) {
				order.add(new int[] {cx, cz});
			}
		}

		Map<Long, List<BlockState>> first = new HashMap<>();

		for (int round = 0; round < 3; round++) {
			Collections.shuffle(order, new Random(round));

			for (int[] c : order) {
				Terrain t = MIXED.terrain(c[0], c[1]);

				for (int z = 0; z < Scale.CHUNK; z++) {
					for (int x = 0; x < Scale.CHUNK; x++) {
						int bx = c[0] * Scale.CHUNK + x;
						int bz = c[1] * Scale.CHUNK + z;
						List<BlockState> was = first.putIfAbsent((long) bx << 32 | bz & 0xFFFFFFFFL, column(t, bx, bz));
						assertTrue(was == null || was.equals(column(t, bx, bz)), "column " + bx + " " + bz);
					}
				}
			}
		}
	}

	/** Chunks side by side must agree about the tiles both of them look at, or a seam would show between them. */
	@Test
	void neighboursAgreeAboutTheirBorder() {
		for (int cz = -2; cz < 2; cz++) {
			for (int cx = -2; cx < 2; cx++) {
				Relief a = MIXED.relief(cx, cz);

				for (Relief b : List.of(MIXED.relief(cx + 1, cz), MIXED.relief(cx, cz + 1), MIXED.relief(cx + 1, cz + 1))) {
					int seen = 0;

					for (int z = cz * 32 - 2; z < cz * 32 + 34; z++) {
						for (int x = cx * 32 - 2; x < cx * 32 + 34; x++) {
							if (!b.keeps(x, z)) {
								continue;
							}

							seen++;
							String at = "tile " + x + " " + z;
							assertSame(a.kind(x, z), b.kind(x, z), at);
							assertEquals(a.unknown(x, z), b.unknown(x, z), at);
							assertEquals(a.shore(x, z), b.shore(x, z), at);
							assertEquals(a.height(x, z), b.height(x, z), at);
						}
					}

					assertTrue(seen >= 16);
				}
			}
		}
	}

	/** Water stays where it is only if every block beside and below it is ground or more water. */
	@Test
	void waterLiesStill() {
		int wet = 0;

		for (Map2 world : List.of(MIXED, new Map2((x, z) -> x < -20 ? NONE : Math.hypot(x, z) < 15 ? LAVA : DIRT, Planet.VOLCANIC),
				new Map2((x, z) -> x < 0 ? NONE : DEEP, Planet.STORMY))) {
			for (int cz = -2; cz < 2; cz++) {
				for (int cx = -2; cx < 2; cx++) {
					Terrain t = world.terrain(cx, cz);

					for (int i = 0; i < Scale.CHUNK * Scale.CHUNK; i++) {
						int x = cx * Scale.CHUNK + i % Scale.CHUNK;
						int z = cz * Scale.CHUNK + i / Scale.CHUNK;
						t.look(x, z);

						for (int y = Terrain.SOIL_Y; y <= Surfaces.GROUND_Y; y++) {
							BlockState s = t.at(y);
							assertFalse(s.isAir(), "a hole at " + x + " " + y + " " + z);
							assertTrue(s.getFluidState().isEmpty() || s.getFluidState().isSource(), "running water at " + x + " " + y + " " + z);
							wet += s.getFluidState().isEmpty() ? 0 : 1;
						}

						assertTrue(t.at(Terrain.SOIL_Y).getFluidState().isEmpty(), "a lake without a bed");
						assertTrue(t.at(Surfaces.GROUND_Y + 1).getFluidState().isEmpty(), "water above its level");
					}
				}
			}
		}

		assertTrue(wet > 10_000);
	}

	/** What can be built on is flat and firm; what the core calls water is water. */
	@Test
	void tilesStayWhatTheyAre() {
		int[] depths = new int[2];

		for (int cz = -2; cz < 2; cz++) {
			for (int cx = -2; cx < 2; cx++) {
				Terrain t = MIXED.terrain(cx, cz);

				for (int i = 0; i < 1024; i++) {
					int x = cx * 32 + i % 32;
					int z = cz * 32 + i / 32;
					int tile = MIXED.tile.applyAsInt(x, z);
					int wet = 0;

					for (int j = 0; j < 4 && tile != NONE; j++) {
						t.look(Scale.block(x) + j % 2, Scale.block(z) + j / 2);

						if (tile == GRASS || tile == DIRT) {
							assertEquals(Surfaces.GROUND_Y, t.solid);
							assertSame(null, t.fluid);
						} else if (t.fluid != null) {
							wet++;
							depths[tile - WATER] = Math.max(depths[tile - WATER], Surfaces.GROUND_Y - t.solid);
							assertTrue(t.solid < Surfaces.GROUND_Y && t.solid >= Surfaces.GROUND_Y - Relief.DEEPEST);
						}
					}

					assertTrue(tile != WATER && tile != DEEP || wet >= 2, "a tile of water must stay mostly water");
				}
			}
		}

		assertTrue(depths[0] >= 2, "shallow water has some depth");
		assertTrue(depths[1] >= 8, "deep water is deep: " + depths[1]);
	}

	@Test
	void lakesDeepenAwayFromTheShore() {
		Map2 sea = new Map2((x, z) -> x < 0 ? GRASS : x < 4 ? WATER : DEEP, Planet.GREEN);
		Terrain t = sea.terrain(0, 0);
		double[] mean = new double[24];

		for (int x = 0; x < mean.length; x++) {
			for (int z = 0; z < Scale.CHUNK; z++) {
				t.look(x, z);
				mean[x] += (double) (Surfaces.GROUND_Y - t.solid) / Scale.CHUNK;
			}
		}

		assertTrue(mean[0] <= 1.1, "one can wade in: " + mean[0]);

		for (int x = 2; x < mean.length; x++) {
			assertTrue(mean[x] >= mean[x - 1] - 0.5, "going out it only gets deeper: " + mean[x - 1] + " then " + mean[x]);
		}

		assertTrue(mean[23] > 10);
	}

	/** Seen from above, no square of a tile and no straight line between two kinds of ground. */
	@Test
	void bordersWander() {
		Terrain t = new Map2((x, z) -> x < 8 ? GRASS : DIRT, Planet.GREEN).terrain(0, 0);
		int over = 0;
		int straight = 0;

		for (int z = 0; z < Scale.CHUNK; z++) {
			t.look(15, z);
			over += t.top.is(Blocks.GRASS_BLOCK) ? 0 : 1;
			t.look(16, z);
			straight += t.top.is(Blocks.GRASS_BLOCK) ? 0 : 1;
			t.look(2, z);
			assertTrue(t.top.is(Blocks.GRASS_BLOCK), "well inside, a kind is itself");
		}

		assertTrue(over > 8 && straight < Scale.CHUNK - 8, over + " and " + straight);
	}

	@Test
	void everyKindOfTileIsMadeOfSomething() {
		for (int ground = Layout.GROUND_SOIL; ground <= Layout.GROUND_LAVA; ground++) {
			boolean wet = ground == Layout.GROUND_WATER || ground == Layout.GROUND_LAVA;
			List<String> names = new ArrayList<>(Ground.names());
			names.addAll(List.of("", "something-new", "red-concrete", "frozen-foundation", "stone-path"));

			for (String name : names) {
				boolean laid = Ground.laid(new Protos.TileProto(name, ground, Laid.art(name)));
				Ground named = Ground.named(name);

				// Those are blocks of ours, which only the game itself can make.
				if (!wet && (laid || (named == null || named.wet()) && ground >= Layout.GROUND_ROCK)) {
					continue;
				}

				Ground g = of(name, ground);
				assertNotNull(g, name);
				assertEquals(wet, g.wet(), name + " must be water exactly where the core says so");

				for (BlockState s : g.top()) {
					assertTrue(!s.isAir() && (wet || s.isSolid()), name);
				}

				assertEquals(ground == Layout.GROUND_LAVA, g.fluid().is(Blocks.LAVA), name);
			}
		}

		assertSame(Ground.NONE, of("empty-space", Layout.GROUND_SPACE));

		for (String laid : List.of("concrete", "landfill", "stone-path", "ice-platform", "artificial-yumako-soil", "foundation")) {
			assertTrue(Ground.laid(new Protos.TileProto(laid, Layout.GROUND_PAVED, Laid.art(laid))), laid);
		}

		assertTrue(of("fulgoran-paving", Layout.GROUND_PATH).natural());
	}

	@Test
	void everyPlanetHasItsOwnGround() {
		for (Planet p : Planet.values()) {
			for (Ground g : p.wild) {
				assertNotNull(g, p.name());
				assertTrue(g.natural() && !g.wet(), p.name());
			}
		}

		assertSame(Planet.SPACE, Planet.of("platform-3"));
		assertSame(Planet.GREEN, Planet.of("some-other-surface"));
		assertNotEquals(Planet.GREEN, Planet.of("vulcanus"));
	}
}
