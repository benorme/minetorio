package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Stream;
import net.minecraft.core.Holder;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.minecraft.world.level.chunk.PalettedContainer;
import net.minecraft.world.level.chunk.PalettedContainerRO;
import org.jspecify.annotations.Nullable;

/**
 * Which natural block is where, for the whole of a surface: the single
 * definition, used to lay new chunks and to put right old ones.
 *
 * <p>From the ground down, a chunk is one section of soil and lakes and then
 * nothing but sections of a single block, which cost next to nothing to keep,
 * send or light.
 */
public final class Terrain {
	/** Raise it when laid chunks must be laid again. */
	static final int VERSION = 1;
	/** Everything below is a single block to a section; lakes and soil end above. */
	static final int SOIL_Y = Surfaces.GROUND_Y - 16;
	private static final int BEDROCK_SECTIONS = 1;
	private static final BlockState AIR = Blocks.AIR.defaultBlockState();
	private static final BlockState BEDROCK = Blocks.BEDROCK.defaultBlockState();
	private static final BlockState SEAGRASS = Blocks.SEAGRASS.defaultBlockState();

	/** All that natural ground follows from, for one world. */
	public static final class Rules {
		private final Ground[] table;
		private final Planet[] planets;
		/** All that natural ground is made of here. */
		private final Set<Block> natural = new HashSet<>();
		/** Differs between worlds whose tile ids mean different things. */
		final int stamp;

		public Rules(Protos protos) {
			this.table = Ground.table(protos);
			this.planets = protos.surfaces.stream().map(s -> Planet.of(s.name())).toArray(Planet[]::new);
			int h = VERSION;

			for (Protos.TileProto t : protos.tiles) {
				h = (h * 31 + t.name().hashCode()) * 31 + t.ground();
			}

			this.stamp = h;

			for (Ground g : this.table) {
				if (g != null && g.natural() && g.form() != Ground.Form.NONE) {
					Stream.concat(Stream.of(g.top()), Stream.of(g.under())).filter(Objects::nonNull).forEach(s -> this.natural.add(s.getBlock()));
				}
			}

			for (Planet p : this.planets) {
				Stream.of(p.shore, p.bed, p.deepBed).filter(Objects::nonNull).flatMap(Stream::of).forEach(s -> this.natural.add(s.getBlock()));
				Stream.of(p.wild).filter(Objects::nonNull).flatMap(g -> Stream.of(g.top())).forEach(s -> this.natural.add(s.getBlock()));
			}
		}

		/** Whether a block in the ground is somebody's own, and is not to vanish when a floor takes its place. */
		boolean foreign(BlockState s) {
			return !s.isAir() && s.getFluidState().isEmpty() && !s.canBeReplaced() && !Obstacles.ours(s) && !this.natural.contains(s.getBlock());
		}

		public Planet planet(int surface) {
			return surface < this.planets.length ? this.planets[surface] : Planet.GREEN;
		}

		/** What a tile is made of, or null if it is none. */
		@Nullable Ground ground(int tile) {
			return tile >= 0 && tile < this.table.length ? this.table[tile] : null;
		}

		public Relief relief(ChunkData[] around, int surface) {
			return new Relief(around, this.table, planet(surface));
		}
	}

	private final Planet planet;
	private final Relief relief;
	private final Tiles tiles;

	// The column last looked at.
	/** The highest block that is not water or air; below {@link #SOIL_Y} if there is none. */
	int solid;
	BlockState top;
	/** Soil below the top, and how many blocks of it. */
	BlockState under;
	int soil;
	/** What fills it from above {@link #solid} up to the level of the ground, or null. */
	@Nullable BlockState fluid;
	/** Grows on top, or in the lowest block of water; or null. */
	@Nullable BlockState plant;
	/** Blocks of water if the tile is a lake's, 0 where the shore takes a block of it; -1 for all other ground. */
	int depth;

	Terrain(Planet planet, Relief relief, Tiles tiles) {
		this.planet = planet;
		this.relief = relief;
		this.tiles = tiles;
	}

	/** What the tile of a block is made of. */
	Ground kind(int x, int z) {
		return this.relief.kind(Scale.tile(x), Scale.tile(z));
	}

	/** The column of a lake where the water is so deep; 0 is the shore. */
	void pool(Ground lake, int x, int z, int depth) {
		int share = share(x, z, Noise.at(x, z, 1));
		this.depth = depth;
		this.solid = Surfaces.GROUND_Y - depth;
		this.fluid = depth == 0 ? null : lake.fluid();
		this.top = (depth <= 2 ? this.planet.shore : depth <= 7 ? this.planet.bed : this.planet.deepBed)[share];
		this.under = this.top;
		this.soil = depth == 0 ? 2 : 1;
		this.plant = depth >= 2 && lake.region() == Region.SEA && Noise.at(x, z, 3) < 0.35f * (Noise.patch(x, z, 9, 4) - 0.6f) ? SEAGRASS : null;
	}

	/** Works out one column of blocks. */
	void look(int x, int z) {
		int tx = Scale.tile(x);
		int tz = Scale.tile(z);
		Ground own = this.relief.kind(tx, tz);
		this.fluid = null;
		this.plant = null;
		this.soil = 0;
		this.depth = -1;

		if (own.form() == Ground.Form.NONE) {
			this.solid = -1;
			return;
		}

		if (!own.natural()) {
			this.solid = Surfaces.GROUND_Y;
			this.top = own.laid();
			// A platform is one block thick, with nothing beneath.
			this.under = this.planet == Planet.SPACE ? AIR : own.under();
			this.soil = this.planet == Planet.SPACE ? 0 : 3;
			return;
		}

		float grain = Noise.at(x, z, 1);
		boolean unknown = this.relief.unknown(tx, tz);

		if (own.wet()) {
			if (this.relief.taken(x, z)) {
				pool(own, x, z, 0);
				return;
			}

			float deep = -this.relief.level(x, z);

			// Past the edge the land itself decides where the water ends.
			if (!unknown || deep > 0.5f) {
				float rough = 1 + (Noise.smooth(x, z, 6, 2) - 0.5f) * 0.5f;
				pool(own, x, z, Math.clamp(Math.round(deep * rough), 1, own == Ground.LAVA ? 3 : Relief.DEEPEST));
				return;
			}
		}

		// Borders between kinds of ground wander, and break up over a block or two.
		float wx = (Noise.smooth(x, z, 5, 5) - 0.5f) * 3.6f + (grain - 0.5f) * 1.6f;
		float wz = (Noise.smooth(x, z, 5, 6) - 0.5f) * 3.6f + (Noise.at(x, z, 7) - 0.5f) * 1.6f;
		Ground kind = this.relief.kind(Scale.tile(Math.round(x + wx)), Scale.tile(Math.round(z + wz)));

		if (!kind.natural() || kind.form() != Ground.Form.DRY) {
			kind = own.wet() ? this.planet.wild[0] : own;
		}

		this.solid = Surfaces.GROUND_Y + (unknown ? Math.max(0, Math.round(this.relief.level(x, z))) : 0);
		this.under = kind.under();
		this.soil = 2 + (int) (Noise.at(x, z, 8) * 2);
		float beach = this.relief.shore(tx, tz) - 1;

		if (this.solid <= Surfaces.GROUND_Y + 1 && beach < 2 && beach < 2.4f * (Noise.smooth(x, z, 13, 9) - 0.25f) + (grain - 0.5f) * 0.6f) {
			this.top = this.planet.shore[share(x, z, grain)];
			this.under = this.top;
			return;
		}

		this.top = kind.top()[share(x, z, grain)];
		Ground.Growth growth = kind.growth();

		if (growth != null) {
			float chance = Noise.at(x, z, 10) * 1000;

			// In tufts: twice as thick in one place, bare in another.
			if (chance < growth.density() * 2 && chance < growth.density() * 2 * Noise.patch(x, z, 11, 16)) {
				BlockState p = growth.plants()[(int) (Noise.at(x, z, 17) * Ground.SHARES)];
				this.plant = holds(this.top, p) ? p : null;
			}
		}
	}

	/**
	 * Which share of a mix a block gets. Shares follow each other like heights on a
	 * map, so what is first or last in a mix lies in patches and what is in between
	 * in bands about them; on a windy planet they are drawn out into drifts. Edges
	 * are ragged, so that from afar one passes into the next.
	 */
	private int share(int x, int z, float grain) {
		float along = (x * 0.8f + z * 0.6f) / this.planet.wind;
		float v = Noise.patch(along, z * 0.8f - x * 0.6f, 8, 18) + (grain - 0.5f) * 0.36f;
		return Math.clamp((int) (v * Ground.SHARES), 0, Ground.SHARES - 1);
	}

	/** Whether a plant would stay on this ground if anything next to it changed. */
	private static boolean holds(BlockState ground, BlockState plant) {
		return ground.is(BlockTags.SUPPORTS_VEGETATION) || ground.is(BlockTags.SUPPORTS_DRY_VEGETATION)
				&& (plant.is(Blocks.DEAD_BUSH) || plant.is(Blocks.SHORT_DRY_GRASS) || plant.is(Blocks.TALL_DRY_GRASS));
	}

	/** The block of the last column at a height at or above {@link #SOIL_Y}, plants and machines left out. */
	BlockState at(int y) {
		if (y > this.solid) {
			return this.fluid != null && y <= Surfaces.GROUND_Y ? this.plant != null && y == this.solid + 1 ? this.plant : this.fluid : AIR;
		}

		return y == this.solid ? this.top : y >= this.solid - this.soil ? this.under : this.planet.rock;
	}

	// ---- whole chunks ----

	/**
	 * Builds the sections of one of the game's chunks from nothing, ground and what
	 * stands on it, and puts them in place of the chunk's own. Heights and light are
	 * left to the caller.
	 */
	void lay(ChunkAccess chunk) {
		LevelChunkSection[] sections = chunk.getSections();
		PalettedContainer<BlockState> like = sections[0].getStates();
		@SuppressWarnings("unchecked")
		PalettedContainer<BlockState>[] made = new PalettedContainer[sections.length];
		int soilAt = chunk.getSectionIndex(SOIL_Y);
		boolean space = this.planet == Planet.SPACE;

		if (!space) {
			for (int i = 0; i < soilAt; i++) {
				made[i] = like.recreate(i < BEDROCK_SECTIONS ? BEDROCK : this.planet.rock, 0);
			}

			made[soilAt] = like.recreate(this.planet.rock, BITS);
		}

		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		BlockState[] stack = new BlockState[Volume.LEVELS];

		for (int z = 0; z < Scale.GAME_CHUNK; z++) {
			for (int x = 0; x < Scale.GAME_CHUNK; x++) {
				look(x0 + x, z0 + z);
				int n = this.tiles.stack(x0 + x, z0 + z, stack);

				if (this.solid >= 0) {
					for (int y = this.solid - this.soil; y <= Math.max(this.solid, Surfaces.GROUND_Y); y++) {
						put(made, like, x, y, z, at(y));
					}

					// Hills are rock down to where the plain would be.
					for (int y = Surfaces.GROUND_Y; y < this.solid - this.soil; y++) {
						put(made, like, x, y, z, this.planet.rock);
					}

					if (this.plant != null && this.fluid == null && n == 0 && this.tiles.fertile(x0 + x, z0 + z)) {
						put(made, like, x, this.solid + 1, z, this.plant);
					}
				}

				for (int up = 0; up < n; up++) {
					if (!stack[up].isAir()) {
						put(made, like, x, Surfaces.PART_Y + up, z, stack[up]);
					}
				}
			}
		}

		for (int i = 0; i < sections.length; i++) {
			sections[i] = new LevelChunkSection(made[i] == null ? like.recreate(AIR, 0) : made[i], sections[i].getBiomes());
		}
	}

	/** Bits to a block in a section that is going to hold several kinds; the least the game uses. */
	private static final int BITS = 4;

	/** Our worlds begin at 0, so a section's number is its height. */
	private static void put(PalettedContainer<BlockState>[] made, PalettedContainer<BlockState> like, int x, int y, int z, BlockState state) {
		PalettedContainer<BlockState> into = made[y >> 4];

		if (into == null) {
			into = made[y >> 4] = like.recreate(AIR, BITS);
		}

		into.setUnchecked(x, y & 15, z, state);
	}

	// ---- biomes ----

	/** The holder of each region. */
	interface Biomes {
		Holder<Biome> of(Region region);
	}

	/**
	 * Gives every section its biomes. Only where there is ground to colour do they
	 * follow the tiles; the rest of the height is one biome to a section, so that
	 * the sky does not change with every step.
	 */
	static void biomes(ChunkAccess chunk, Planet planet, @Nullable Relief relief, Biomes biomes) {
		Holder<Biome> home = biomes.of(planet.home);
		int first = chunk.getSectionIndex(SOIL_Y);
		int tx = Scale.tile(chunk.getPos().getMinBlockX());
		int tz = Scale.tile(chunk.getPos().getMinBlockZ());
		int n = Scale.GAME_CHUNK / Scale.BLOCKS_PER_TILE;

		for (int i = 0; i < chunk.getSectionsCount(); i++) {
			boolean ground = relief != null && planet != Planet.SPACE && (i == first || i == first + 1);
			chunk.getSection(i).fillBiome(new Fill(ground ? relief : null, home, tx, tz, n, biomes), 0, 0, 0);
		}
	}

	private record Fill(@Nullable Relief relief, Holder<Biome> home, int tx, int tz, int n, Biomes biomes) implements net.minecraft.world.level.biome.BiomeResolver {
		@Override
		public Holder<Biome> getBiome(int x, int y, int z) {
			return this.home;
		}

		private Holder<Biome> at(int x, int z) {
			Region r = this.relief.kind(this.tx + x, this.tz + z).region();
			return r == null ? this.home : this.biomes.of(r);
		}

		@Override
		public PalettedContainer<Holder<Biome>> fillSection(PalettedContainerRO<Holder<Biome>> old, int minX, int minY, int minZ) {
			if (this.relief == null) {
				return old.recreate(this.home, 0);
			}

			PalettedContainer<Holder<Biome>> out = old.recreate(at(0, 0), 0);
			int b = Scale.BLOCKS_PER_TILE;

			for (int z = 0; z < this.n; z++) {
				for (int x = 0; x < this.n; x++) {
					Holder<Biome> h = at(x, z);

					if (h != out.get(x * b, 0, z * b)) {
						out.fillUnchecked(x * b, 0, z * b, x * b + b - 1, 15, z * b + b - 1, h);
					}
				}
			}

			return out;
		}
	}
}
