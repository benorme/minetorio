package dev.throughput.world;

import com.mojang.serialization.MapCodec;
import dev.throughput.Throughput;
import dev.throughput.nat.Land;
import dev.throughput.nat.NativeWorld;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.tags.BiomeTags;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.Biomes;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.feature.Feature;

/**
 * Lays the fields of ore into land that Minecraft is just making, a chunk at a time and in
 * that chunk alone: the ground of a field is made level, since machines stand so, and goes
 * back gently to the land around it. Trees and grass come after it, and grow where no ore is and no gravel.
 */
public record FieldFeature() implements Feature {
	public static final MapCodec<FieldFeature> CODEC = MapCodec.unit(FieldFeature::new);

	/** Tiles across one of the game's chunks. */
	private static final int CHUNK = Scale.GAME_CHUNK / Scale.BLOCKS_PER_TILE;
	/** Tiles round a chunk from which ore has an effect in it. */
	private static final int ROUND = Sites.FLAT + Sites.HILL / Scale.BLOCKS_PER_TILE + 1;
	private static final int SIDE = CHUNK + 2 * ROUND;
	private static final float DIAGONAL = 1.41421f;
	/** Tiles round a well of oil on which nothing grows, for the most part: a pumpjack has room there, up to its top under the crowns of the trees around, and a well is seen from above in a forest too. */
	private static final float BARREN = 5;
	/** How thick what lies on the rock is. */
	private static final int SOIL = 3;

	@Override
	public MapCodec<FieldFeature> codec() {
		return CODEC;
	}

	@Override
	public boolean place(WorldGenLevel level, ChunkGenerator generator, RandomSource random, BlockPos origin) {
		if (!WorldKind.fields() || !NativeWorld.loaded()) {
			return false;
		}

		ChunkPos at = ChunkPos.containing(origin);
		Sites sites = Sites.of(level.getLevel());
		List<Lies> near = new ArrayList<>(0);

		for (Sites.Site s : sites.within(at.getMinBlockX(), at.getMinBlockZ(), at.getMaxBlockX(), at.getMaxBlockZ())) {
			Lies l = new Lies(s, new int[SIDE * SIDE], new float[SIDE * SIDE]);
			int x = Scale.tile(at.getMinBlockX()) - ROUND - s.x0();
			int z = Scale.tile(at.getMinBlockZ()) - ROUND - s.z0();

			for (Land.Well w : sites.land.patch(s.patch(), x, z, x + SIDE, z + SIDE, l.amounts)) {
				l.amounts[(w.z() - z) * SIDE + w.x() - x] = w.percent();
			}

			if (distances(l.amounts, l.off)) {
				near.add(l);
			}
		}

		if (!near.isEmpty()) {
			lay(level, level.getChunk(at.x(), at.z()), near);
		}

		return !near.isEmpty();
	}

	/** What one field has on the tiles in and round a chunk, and how far each is from any of it. */
	private record Lies(Sites.Site site, int[] amounts, float[] off) {
	}

	/** How many tiles each is from the nearest with ore; false if there is none. */
	private static boolean distances(int[] amounts, float[] off) {
		boolean any = false;

		for (int i = 0; i < amounts.length; i++) {
			off[i] = amounts[i] > 0 ? 0 : 2 * SIDE;
			any |= amounts[i] > 0;
		}

		if (!any) {
			return false;
		}

		// Down and up again, each tile from those before it: near enough to round.
		for (int way = 1; way >= -1; way -= 2) {
			for (int k = 0; k < off.length; k++) {
				int i = way > 0 ? k : off.length - 1 - k;
				int x = i % SIDE;
				boolean back = way > 0 ? x > 0 : x < SIDE - 1;
				boolean on = way > 0 ? x < SIDE - 1 : x > 0;
				float d = back ? Math.min(off[i], off[i - way] + 1) : off[i];

				if (k >= SIDE) {
					int above = i - way * SIDE;
					d = Math.min(d, off[above] + 1);
					d = back ? Math.min(d, off[above - way] + DIAGONAL) : d;
					d = on ? Math.min(d, off[above + way] + DIAGONAL) : d;
				}

				off[i] = d;
			}
		}

		return true;
	}

	/** The same for a block of the chunk, from the middles of the tiles round it. */
	private static float between(float[] off, int bx, int bz) {
		float x = ROUND + (bx + 0.5f) / Scale.BLOCKS_PER_TILE - 0.5f;
		float z = ROUND + (bz + 0.5f) / Scale.BLOCKS_PER_TILE - 0.5f;
		int i = (int) z * SIDE + (int) x;
		float fx = x - (int) x;
		float fz = z - (int) z;
		return (off[i] * (1 - fx) + off[i + 1] * fx) * (1 - fz) + (off[i + SIDE] * (1 - fx) + off[i + SIDE + 1] * fx) * fz;
	}

	private static void lay(WorldGenLevel level, ChunkAccess chunk, List<Lies> near) {
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int i = 0; i < Scale.GAME_CHUNK * Scale.GAME_CHUNK; i++) {
			int bx = i % Scale.GAME_CHUNK;
			int bz = i / Scale.GAME_CHUNK;
			int x = chunk.getPos().getMinBlockX() + bx;
			int z = chunk.getPos().getMinBlockZ() + bz;
			int tile = (ROUND + bz / Scale.BLOCKS_PER_TILE) * SIDE + ROUND + bx / Scale.BLOCKS_PER_TILE;
			Lies lies = near.getFirst();
			float out = between(lies.off, bx, bz);

			// The nearest has its way, and where two meet the richer.
			for (int k = 1; k < near.size(); k++) {
				Lies l = near.get(k);
				float d = between(l.off, bx, bz);

				if (l.amounts[tile] != lies.amounts[tile] ? l.amounts[tile] > lies.amounts[tile] : d < out) {
					lies = l;
					out = d;
				}
			}

			out -= Sites.FLAT;

			if (Scale.blocks(out) >= Sites.HILL) {
				continue;
			}

			// The land as it was made: what its neighbours have let hang over into this chunk since is not of it.
			int is = chunk.getHeight(Heightmap.Types.OCEAN_FLOOR_WG, bx, bz);
			boolean wet = chunk.getHeight(Heightmap.Types.WORLD_SURFACE_WG, bx, bz) > is;
			int rise = out <= 0 ? 0 : rise((float) Scale.blocks(out), x, z);
			int to = Math.max(lies.site.y() - rise, Math.min(lies.site.y() + rise, is));

			// Rivers and lakes stay, and a field ends at the bank; a pool in the middle of one is filled in.
			if (out > 0 && (to == is || wet) || wet && level.getBiome(pos.set(x, lies.site.y(), z)).is(BiomeTags.IS_RIVER)) {
				continue;
			}

			BlockState top = bring(level, chunk, pos.set(x, 0, z), is, to, wet);
			int amount = lies.amounts[tile];

			if (lies.site.patch().ore() == Land.Ore.OIL && out + Sites.FLAT < BARREN + 0.6f * swell(x, z) && top.is(BlockTags.SUPPORTS_VEGETATION)) {
				top = Blocks.GRAVEL.defaultBlockState();
				level.setBlock(pos.set(x, to, z), top, Block.UPDATE_CLIENTS);
			}

			if (amount > 0 && !banks(level, chunk, pos, x, z, lies.site.y())) {
				// The same for all blocks of the tile.
				double thrown = (Wild.hash(Scale.tile(x), Scale.tile(z), 57) >>> 4 & 0xFFFF) / 65536.0;
				level.setBlock(pos.set(x, to, z), Throughput.FIELDS.get(lies.site.patch().ore()).defaultBlockState().setValue(FieldBlock.BASE, FieldBlock.Base.of(top))
						.setValue(FieldBlock.RICH, FieldBlock.rich(amount, thrown)), Block.UPDATE_CLIENTS);
			}
		}
	}

	/** Whether a river takes a part of a tile: ore is on all four of its blocks or on none. */
	private static boolean banks(WorldGenLevel level, ChunkAccess chunk, BlockPos.MutableBlockPos pos, int x, int z, int y) {
		for (int k = 0; k < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; k++) {
			int bx = Scale.block(Scale.tile(x)) + k % Scale.BLOCKS_PER_TILE;
			int bz = Scale.block(Scale.tile(z)) + k / Scale.BLOCKS_PER_TILE;

			if (chunk.getHeight(Heightmap.Types.WORLD_SURFACE_WG, bx & 15, bz & 15) > chunk.getHeight(Heightmap.Types.OCEAN_FLOOR_WG, bx & 15, bz & 15)
					&& level.getBiome(pos.set(bx, y, bz)).is(BiomeTags.IS_RIVER)) {
				return true;
			}
		}

		return false;
	}

	/** Brings the ground of a column from one height to another, with what lay on top on top again, and says what that is. */
	private static BlockState bring(WorldGenLevel level, ChunkAccess chunk, BlockPos.MutableBlockPos pos, int is, int to, boolean wet) {
		BlockState top = chunk.getBlockState(pos.setY(is));
		BlockState soil = chunk.getBlockState(pos.setY(is - 1));
		// The bed of a lake, or a pool that has been let in since.
		boolean bare = wet || !solid(top);

		if (bare) {
			Holder<Biome> land = level.getBiome(pos.setY(to));
			top = (land.is(Biomes.DESERT) || land.is(BiomeTags.IS_BEACH) ? Blocks.SAND : Blocks.GRASS_BLOCK).defaultBlockState();
		}

		if (bare || !solid(soil)) {
			soil = top.is(Blocks.GRASS_BLOCK) ? Blocks.DIRT.defaultBlockState() : top;
		}

		for (int y = chunk.getHeight(Heightmap.Types.WORLD_SURFACE, pos.getX() & 15, pos.getZ() & 15); y > to; y--) {
			if (!chunk.getBlockState(pos.setY(y)).isAir()) {
				level.setBlock(pos, Blocks.AIR.defaultBlockState(), Block.UPDATE_CLIENTS);
			}
		}

		if (is != to || bare) {
			for (int y = Math.min(is, to - SOIL); y < to; y++) {
				level.setBlock(pos.setY(y), y < to - SOIL ? Blocks.STONE.defaultBlockState() : soil, Block.UPDATE_CLIENTS);
			}

			level.setBlock(pos.setY(to), top, Block.UPDATE_CLIENTS);
		}

		return top;
	}

	private static boolean solid(BlockState s) {
		return s.canOcclude() && s.getFluidState().isEmpty();
	}

	/** How much the land may differ from the height of a field so many blocks off its level ground. */
	private static int rise(float off, int x, int z) {
		float gentle = Math.min(off, Sites.GENTLE) / 2 + Math.max(0, off - Sites.GENTLE) * 1.3f;
		return Math.max(0, (int) (gentle + 2 * swell(x, z) * Math.min(1, off / 8)));
	}

	/** Slow waves, from -1 to 1, so that a slope is not a ramp. */
	private static float swell(int x, int z) {
		int cell = 7;
		int x0 = Math.floorDiv(x, cell);
		int z0 = Math.floorDiv(z, cell);
		float fx = ease((float) Math.floorMod(x, cell) / cell);
		float fz = ease((float) Math.floorMod(z, cell) / cell);
		return (corner(x0, z0) * (1 - fx) + corner(x0 + 1, z0) * fx) * (1 - fz) + (corner(x0, z0 + 1) * (1 - fx) + corner(x0 + 1, z0 + 1) * fx) * fz;
	}

	private static float ease(float t) {
		return t * t * (3 - 2 * t);
	}

	private static float corner(int x, int z) {
		return (Wild.hash(x, z, 58) >>> 4 & 0xFFF) / 2047.5f - 1;
	}
}
