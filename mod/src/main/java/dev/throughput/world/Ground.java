package dev.throughput.world;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/**
 * What one kind of tile is made of. Natural ground is Minecraft's own blocks,
 * several to a kind; what people have laid stays a block of ours, which is a
 * picture of its own.
 *
 * @param top     how the blocks of a natural kind are shared out: which of them lie side by side follows this order
 * @param under   what lies a few blocks deep beneath the surface
 * @param growth  what grows on it, or null
 * @param made    for laid ground, a {@code GROUND_*} code; -1 for natural
 */
public record Ground(Form form, BlockState[] top, BlockState under, Region region, @Nullable Growth growth, int made) {
	/** Shares in a mix. A power of two. */
	static final int SHARES = 32;

	public enum Form {
		/** Nothing at all, as between platforms. */
		NONE, DRY, SHALLOW, DEEP;

		public boolean wet() {
			return this == SHALLOW || this == DEEP;
		}
	}

	/** Plants and how much of the ground they take, in 1/1000. */
	record Growth(BlockState[] plants, int density) {
	}

	boolean natural() {
		return this.made < 0;
	}

	boolean wet() {
		return this.form.wet();
	}

	/** Of a wet kind: what fills it. */
	BlockState fluid() {
		return this.top[0];
	}

	// ---- mixes ----

	/** Blocks and their shares by turns, brought to {@link #SHARES} places. */
	static BlockState[] mix(Object... parts) {
		int sum = 0;

		for (int i = 1; i < parts.length; i += 2) {
			sum += (Integer) parts[i];
		}

		BlockState[] out = new BlockState[SHARES];
		int done = 0;
		int at = 0;

		for (int i = 0; i < parts.length; i += 2) {
			done += (Integer) parts[i + 1];
			int end = Math.max(at + 1, Math.round(done * SHARES / (float) sum));

			for (; at < Math.min(end, SHARES); at++) {
				out[at] = state(parts[i]);
			}
		}

		return out;
	}

	private static BlockState state(Object block) {
		return block instanceof BlockState s ? s : ((Block) block).defaultBlockState();
	}

	private static Growth growth(int density, Object... plants) {
		return new Growth(mix(plants), density);
	}

	private static Ground dry(Region region, @Nullable Growth growth, Block under, Object... top) {
		return new Ground(Form.DRY, mix(top), under.defaultBlockState(), region, growth, -1);
	}

	private static Ground wet(Form form, Region region, Block fluid) {
		return new Ground(form, mix(fluid, 1), Blocks.SAND.defaultBlockState(), region, null, -1);
	}

	private static Ground made(int code, Region region, Block under) {
		return new Ground(Form.DRY, mix(Blocks.STONE, 1), under.defaultBlockState(), region, null, code);
	}

	// ---- kinds ----

	/** Waxed, or it would go on weathering. */
	private static final Block WEATHERED = Blocks.CUT_COPPER.waxed().weathered();
	private static final Block OXIDIZED = Blocks.CUT_COPPER.waxed().oxidized();

	private static final Growth MEADOW = growth(170, Blocks.SHORT_GRASS, 24, Blocks.FERN, 2, Blocks.BUSH, 1, Blocks.DANDELION, 1, Blocks.AZURE_BLUET, 1,
			Blocks.CORNFLOWER, 1, Blocks.OXEYE_DAISY, 1, Blocks.POPPY, 1);
	private static final Growth PASTURE = growth(90, Blocks.SHORT_GRASS, 27, Blocks.BUSH, 2, Blocks.SHORT_DRY_GRASS, 2, Blocks.OXEYE_DAISY, 1);
	private static final Growth STEPPE = growth(28, Blocks.SHORT_DRY_GRASS, 18, Blocks.TALL_DRY_GRASS, 6, Blocks.BUSH, 4, Blocks.DEAD_BUSH, 4);
	private static final Growth DESERT = growth(9, Blocks.DEAD_BUSH, 14, Blocks.SHORT_DRY_GRASS, 14, Blocks.TALL_DRY_GRASS, 4);
	private static final Growth FEN = growth(120, Blocks.FERN, 14, Blocks.SHORT_GRASS, 8, Blocks.MOSS_CARPET, 6, Blocks.BROWN_MUSHROOM, 2, Blocks.BLUE_ORCHID, 2);
	private static final Growth SPORES = growth(50, Blocks.BROWN_MUSHROOM, 5, Blocks.RED_MUSHROOM, 2, Blocks.FERN, 6, Blocks.PALE_MOSS_CARPET, 6);

	static final Ground NONE = new Ground(Form.NONE, mix(Blocks.AIR, 1), Blocks.AIR.defaultBlockState(), Region.SPACE, null, -1);

	private static final Ground GRASS = dry(Region.GRASSLAND, MEADOW, Blocks.DIRT, Blocks.GRASS_BLOCK, 1);
	private static final Ground EARTH = dry(Region.STEPPE, STEPPE, Blocks.DIRT, Blocks.COARSE_DIRT, 20, Blocks.ROOTED_DIRT, 6, Blocks.PACKED_MUD, 6);
	private static final Ground SAND = dry(Region.DESERT, DESERT, Blocks.SANDSTONE, Blocks.SAND, 1);
	static final Ground SHALLOWS = wet(Form.SHALLOW, Region.SEA, Blocks.WATER);
	static final Ground DEEPS = wet(Form.DEEP, Region.SEA, Blocks.WATER);
	static final Ground LAVA = wet(Form.SHALLOW, Region.EMBERS, Blocks.LAVA);
	static final Ground OIL_SHALLOWS = wet(Form.SHALLOW, Region.OIL_SEA, Blocks.WATER);
	static final Ground OIL_DEEPS = wet(Form.DEEP, Region.OIL_SEA, Blocks.WATER);
	static final Ground FEN_WATER = wet(Form.SHALLOW, Region.FEN_WATER, Blocks.WATER);
	static final Ground FEN_LAKE = wet(Form.DEEP, Region.FEN_WATER, Blocks.WATER);
	static final Ground ICE_SEA = wet(Form.DEEP, Region.ICE_SEA, Blocks.WATER);
	static final Ground ICE_SHALLOWS = wet(Form.SHALLOW, Region.ICE_SEA, Blocks.WATER);

	/**
	 * By the first part of a tile's name; of several that fit, the longest counts.
	 * What is not here goes by the kind of ground the core calls it.
	 */
	private static final Map<String, Ground> BY_NAME = Map.ofEntries(
			// The green planet: meadow, steppe, two deserts, and fresh water.
			Map.entry("grass-1", GRASS),
			Map.entry("grass-2", dry(Region.GRASSLAND, MEADOW, Blocks.DIRT, Blocks.GRASS_BLOCK, 28, Blocks.COARSE_DIRT, 4)),
			Map.entry("grass-3", dry(Region.GRASSLAND, PASTURE, Blocks.DIRT, Blocks.PODZOL, 4, Blocks.GRASS_BLOCK, 26, Blocks.MOSS_BLOCK, 2)),
			Map.entry("grass-4", dry(Region.STEPPE, PASTURE, Blocks.DIRT, Blocks.GRASS_BLOCK, 22, Blocks.COARSE_DIRT, 8, Blocks.ROOTED_DIRT, 2)),
			Map.entry("dirt-", EARTH),
			Map.entry("dirt-1", dry(Region.STEPPE, STEPPE, Blocks.DIRT, Blocks.PACKED_MUD, 18, Blocks.COARSE_DIRT, 10, Blocks.ROOTED_DIRT, 4)),
			Map.entry("dirt-2", dry(Region.STEPPE, STEPPE, Blocks.DIRT, Blocks.PACKED_MUD, 14, Blocks.COARSE_DIRT, 14, Blocks.ROOTED_DIRT, 4)),
			Map.entry("dirt-6", dry(Region.STEPPE, STEPPE, Blocks.DIRT, Blocks.COARSE_DIRT, 22, Blocks.PODZOL, 6, Blocks.ROOTED_DIRT, 4)),
			Map.entry("dirt-7", dry(Region.STEPPE, STEPPE, Blocks.DIRT, Blocks.COARSE_DIRT, 18, Blocks.PODZOL, 10, Blocks.GRASS_BLOCK, 4)),
			Map.entry("dry-dirt", dry(Region.STEPPE, DESERT, Blocks.DIRT, Blocks.PACKED_MUD, 20, Blocks.DRIPSTONE_BLOCK, 5, Blocks.COARSE_DIRT, 7)),
			Map.entry("sand-", SAND),
			Map.entry("sand-2", dry(Region.DESERT, DESERT, Blocks.SANDSTONE, Blocks.SAND, 28, Blocks.SMOOTH_SANDSTONE, 4)),
			Map.entry("sand-3", dry(Region.DESERT, STEPPE, Blocks.SANDSTONE, Blocks.SAND, 26, Blocks.PACKED_MUD, 3, Blocks.COARSE_DIRT, 3)),
			Map.entry("red-desert-", dry(Region.DESERT, DESERT, Blocks.RED_SANDSTONE, Blocks.RED_SAND, 1)),
			Map.entry("red-desert-0", dry(Region.STEPPE, STEPPE, Blocks.TERRACOTTA, Blocks.COARSE_DIRT, 14, Blocks.RED_SAND, 12, Blocks.TERRACOTTA, 6)),
			Map.entry("red-desert-1", dry(Region.DESERT, STEPPE, Blocks.TERRACOTTA, Blocks.RED_SAND, 20, Blocks.TERRACOTTA, 8, Blocks.COARSE_DIRT, 4)),
			Map.entry("red-desert-2", dry(Region.DESERT, DESERT, Blocks.RED_SANDSTONE, Blocks.RED_SAND, 25, Blocks.TERRACOTTA, 7)),
			Map.entry("red-desert-3", dry(Region.DESERT, DESERT, Blocks.RED_SANDSTONE, Blocks.RED_SAND, 27, Blocks.SMOOTH_RED_SANDSTONE, 5)),
			Map.entry("nuclear-ground", dry(Region.STEPPE, null, Blocks.BLACKSTONE, Blocks.BLACKSTONE, 12, Blocks.SMOOTH_BASALT, 10, Blocks.COARSE_DIRT, 6, Blocks.TUFF, 4)),
			// Earth and stones shovelled into a lake.
			Map.entry("landfill", dry(Region.STEPPE, null, Blocks.COARSE_DIRT, Blocks.COARSE_DIRT, 15, Blocks.GRAVEL, 9, Blocks.PACKED_MUD, 5, Blocks.ANDESITE, 3)),
			Map.entry("water", SHALLOWS),
			Map.entry("deepwater", DEEPS),

			// The volcanic planet: black rock and ash, glowing where it is thin.
			Map.entry("volcanic-", dry(Region.ASH, null, Blocks.SMOOTH_BASALT, Blocks.SMOOTH_BASALT, 1)),
			Map.entry("volcanic-soil-dark", dry(Region.ASH, null, Blocks.SMOOTH_BASALT, Blocks.SOUL_SOIL, 12, Blocks.COBBLED_DEEPSLATE, 9, Blocks.SMOOTH_BASALT, 11)),
			Map.entry("volcanic-soil-light", dry(Region.ASH, null, Blocks.TUFF, Blocks.TUFF, 16, Blocks.SOUL_SOIL, 8, Blocks.GRAVEL, 8)),
			Map.entry("volcanic-smooth-stone", dry(Region.ASH, null, Blocks.SMOOTH_BASALT, Blocks.SMOOTH_BASALT, 26, Blocks.BASALT, 6)),
			Map.entry("volcanic-smooth-stone-warm", dry(Region.EMBERS, null, Blocks.SMOOTH_BASALT, Blocks.SMOOTH_BASALT, 25, Blocks.BLACKSTONE, 7)),
			Map.entry("volcanic-folds", dry(Region.ASH, null, Blocks.BASALT, Blocks.BASALT, 20, Blocks.SMOOTH_BASALT, 12)),
			Map.entry("volcanic-folds-flat", dry(Region.ASH, null, Blocks.BASALT, Blocks.DEEPSLATE, 16, Blocks.BASALT, 16)),
			Map.entry("volcanic-folds-warm", dry(Region.EMBERS, null, Blocks.BASALT, Blocks.BASALT, 16, Blocks.BLACKSTONE, 12, Blocks.SMOOTH_BASALT, 4)),
			Map.entry("volcanic-ash-dark", dry(Region.ASH, null, Blocks.TUFF, Blocks.COBBLED_DEEPSLATE, 14, Blocks.GRAVEL, 6, Blocks.TUFF, 12)),
			Map.entry("volcanic-ash-light", dry(Region.ASH, null, Blocks.TUFF, Blocks.ANDESITE, 12, Blocks.TUFF, 14, Blocks.GRAVEL, 6)),
			Map.entry("volcanic-ash-flats", dry(Region.ASH, null, Blocks.TUFF, Blocks.TUFF, 26, Blocks.ANDESITE, 6)),
			Map.entry("volcanic-ash-cracks", dry(Region.ASH, null, Blocks.TUFF, Blocks.TUFF, 16, Blocks.COBBLED_DEEPSLATE, 10, Blocks.BLACKSTONE, 6)),
			Map.entry("volcanic-ash-soil", dry(Region.ASH, null, Blocks.TUFF, Blocks.SOUL_SOIL, 14, Blocks.TUFF, 18)),
			Map.entry("volcanic-cracks", dry(Region.ASH, null, Blocks.BLACKSTONE, Blocks.BLACKSTONE, 14, Blocks.COBBLED_DEEPSLATE, 10, Blocks.SMOOTH_BASALT, 8)),
			Map.entry("volcanic-cracks-warm", dry(Region.EMBERS, null, Blocks.BLACKSTONE, Blocks.BLACKSTONE, 22, Blocks.NETHERRACK, 3, Blocks.SMOOTH_BASALT, 7)),
			Map.entry("volcanic-cracks-hot", dry(Region.EMBERS, null, Blocks.BLACKSTONE, Blocks.BLACKSTONE, 20, Blocks.NETHERRACK, 5, Blocks.MAGMA_BLOCK, 4, Blocks.NETHERRACK, 3)),
			Map.entry("volcanic-jagged-ground", dry(Region.ASH, null, Blocks.DEEPSLATE, Blocks.COBBLED_DEEPSLATE, 18, Blocks.DEEPSLATE, 14)),
			Map.entry("volcanic-pumice-stones", dry(Region.ASH, null, Blocks.TUFF, Blocks.GRAVEL, 10, Blocks.ANDESITE, 12, Blocks.CALCITE, 4, Blocks.TUFF, 6)),
			Map.entry("lava", LAVA),

			// The planet of storms: a dry tableland of ruins in a sea of oil. Pale sand comes first in every
			// mix, so that its patches run on from one kind into the next and only grow or shrink.
			Map.entry("fulgoran-dust", dry(Region.RUINS, null, Blocks.DRIPSTONE_BLOCK, Blocks.SAND, 5, Blocks.PACKED_MUD, 13, Blocks.DRIPSTONE_BLOCK, 14)),
			Map.entry("fulgoran-dunes", dry(Region.RUINS, null, Blocks.SANDSTONE, Blocks.SAND, 19, Blocks.PACKED_MUD, 13)),
			Map.entry("fulgoran-sand", dry(Region.RUINS, null, Blocks.SANDSTONE, Blocks.SAND, 12, Blocks.PACKED_MUD, 14, Blocks.DRIPSTONE_BLOCK, 6)),
			Map.entry("fulgoran-rock", dry(Region.RUINS, null, Blocks.GRANITE, Blocks.SAND, 1, Blocks.PACKED_MUD, 5, Blocks.DRIPSTONE_BLOCK, 14, Blocks.GRANITE, 12)),
			Map.entry("fulgoran-paving", dry(Region.RUINS, null, Blocks.DEEPSLATE, Blocks.DEEPSLATE_TILES, 18, Blocks.CRACKED_DEEPSLATE_TILES, 8, Blocks.PACKED_MUD, 6)),
			Map.entry("fulgoran-walls", dry(Region.RUINS, null, Blocks.DEEPSLATE, Blocks.DEEPSLATE_BRICKS, 16, Blocks.CRACKED_DEEPSLATE_BRICKS, 12, Blocks.TUFF_BRICKS, 4)),
			Map.entry("fulgoran-conduit", dry(Region.RUINS, null, Blocks.DEEPSLATE, Blocks.POLISHED_DEEPSLATE, 16, WEATHERED, 8, Blocks.DEEPSLATE_TILES, 8)),
			Map.entry("fulgoran-machinery", dry(Region.RUINS, null, Blocks.DEEPSLATE, WEATHERED, 10, OXIDIZED, 8,
					Blocks.POLISHED_DEEPSLATE, 14)),
			Map.entry("oil-ocean-shallow", OIL_SHALLOWS),
			Map.entry("oil-ocean-deep", OIL_DEEPS),

			// The planet of spores: fen, moss and rot.
			Map.entry("lowland-", dry(Region.FEN, FEN, Blocks.MUD, Blocks.MUD, 12, Blocks.MOSS_BLOCK, 14, Blocks.PODZOL, 6)),
			Map.entry("lowland-red-", dry(Region.FEN, SPORES, Blocks.MUD, Blocks.PODZOL, 12, Blocks.CRIMSON_NYLIUM, 8, Blocks.MUDDY_MANGROVE_ROOTS, 12)),
			Map.entry("lowland-dead-skin", dry(Region.FEN, SPORES, Blocks.MUD, Blocks.PACKED_MUD, 12, Blocks.MUDDY_MANGROVE_ROOTS, 10, Blocks.PALE_MOSS_BLOCK, 10)),
			Map.entry("lowland-cream-", dry(Region.FEN, SPORES, Blocks.MUD, Blocks.PALE_MOSS_BLOCK, 18, Blocks.MUD, 8, Blocks.CLAY, 6)),
			Map.entry("lowland-pale-green", dry(Region.FEN, FEN, Blocks.MUD, Blocks.MOSS_BLOCK, 22, Blocks.PALE_MOSS_BLOCK, 10)),
			Map.entry("midland-", dry(Region.FEN, FEN, Blocks.DIRT, Blocks.PODZOL, 12, Blocks.MOSS_BLOCK, 12, Blocks.MYCELIUM, 8)),
			Map.entry("midland-turquoise-", dry(Region.FEN, FEN, Blocks.DIRT, Blocks.WARPED_NYLIUM, 14, Blocks.PODZOL, 10, Blocks.MOSS_BLOCK, 8)),
			Map.entry("midland-yellow-", dry(Region.FEN, SPORES, Blocks.DIRT, Blocks.MYCELIUM, 10, Blocks.ROOTED_DIRT, 12, Blocks.PODZOL, 10)),
			Map.entry("highland-", dry(Region.FEN, null, Blocks.STONE, Blocks.ANDESITE, 12, Blocks.TUFF, 12, Blocks.MOSS_BLOCK, 8)),
			Map.entry("highland-yellow-", dry(Region.FEN, null, Blocks.STONE, Blocks.DRIPSTONE_BLOCK, 14, Blocks.ANDESITE, 12, Blocks.MOSS_BLOCK, 6)),
			Map.entry("pit-rock", dry(Region.FEN, null, Blocks.STONE, Blocks.TUFF, 16, Blocks.COBBLED_DEEPSLATE, 16)),
			Map.entry("natural-yumako-soil", dry(Region.FEN, FEN, Blocks.DIRT, Blocks.MOSS_BLOCK, 14, Blocks.ROOTED_DIRT, 18)),
			Map.entry("natural-jellynut-soil", dry(Region.FEN, FEN, Blocks.DIRT, Blocks.MYCELIUM, 14, Blocks.PODZOL, 18)),
			Map.entry("artificial-", dry(Region.FEN, null, Blocks.DIRT, Blocks.ROOTED_DIRT, 18, Blocks.COARSE_DIRT, 14)),
			Map.entry("overgrowth-", dry(Region.FEN, FEN, Blocks.DIRT, Blocks.MOSS_BLOCK, 16, Blocks.ROOTED_DIRT, 16)),
			Map.entry("wetland-", FEN_WATER),
			Map.entry("gleba-deep-lake", FEN_LAKE),

			// The frozen planet: ice and dust on a sea that never freezes.
			Map.entry("snow-", dry(Region.ICE, null, Blocks.PACKED_ICE, Blocks.SNOW_BLOCK, 1)),
			Map.entry("snow-patchy", dry(Region.ICE, null, Blocks.PACKED_ICE, Blocks.SNOW_BLOCK, 20, Blocks.TUFF, 6, Blocks.ANDESITE, 6)),
			Map.entry("dust-", dry(Region.ICE, null, Blocks.TUFF, Blocks.TUFF, 14, Blocks.ANDESITE, 12, Blocks.SNOW_BLOCK, 6)),
			Map.entry("ice-", dry(Region.ICE, null, Blocks.PACKED_ICE, Blocks.PACKED_ICE, 24, Blocks.SNOW_BLOCK, 6, Blocks.BLUE_ICE, 2)),
			Map.entry("ice-smooth", dry(Region.ICE, null, Blocks.PACKED_ICE, Blocks.PACKED_ICE, 22, Blocks.BLUE_ICE, 10)),
			Map.entry("ice-platform", dry(Region.ICE, null, Blocks.PACKED_ICE, Blocks.SNOW_BLOCK, 16, Blocks.PACKED_ICE, 16)),
			Map.entry("ammoniacal-ocean", ICE_SEA),
			Map.entry("brash-ice", ICE_SHALLOWS));

	/** GroundMark by people, so a block of ours whatever else its name looks like. */
	private static final List<String> MADE = List.of("concrete", "stone-path", "foundation", "lab-", "tutorial-grid");

	/** The keys of {@link #BY_NAME}. */
	static Set<String> names() {
		return BY_NAME.keySet();
	}

	/** The natural kind a tile's name asks for, or null. */
	static @Nullable Ground named(String tile) {
		String best = null;

		for (String key : BY_NAME.keySet()) {
			if (tile.startsWith(key) && (best == null || key.length() > best.length())) {
				best = key;
			}
		}

		return best == null ? null : BY_NAME.get(best);
	}

	static Ground of(Protos.TileProto tile) {
		int code = tile.ground();

		if (code == Layout.GROUND_SPACE) {
			return NONE;
		}

		boolean wet = code == Layout.GROUND_WATER || code == Layout.GROUND_LAVA;

		if (!wet && MADE.stream().anyMatch(tile.name()::contains)) {
			return made(code, Region.GRASSLAND, Blocks.DIRT);
		}

		Ground g = named(tile.name());

		// The core decides what is water: a name must never turn a lake into land, nor land into a lake.
		if (g != null && g.wet() == wet && (code == Layout.GROUND_LAVA) == (g == LAVA)) {
			return g;
		}

		return switch (code) {
		case Layout.GROUND_WATER -> tile.name().contains("deep") ? DEEPS : SHALLOWS;
		case Layout.GROUND_LAVA -> LAVA;
		case Layout.GROUND_TURF -> GRASS;
		case Layout.GROUND_SAND -> SAND;
		case Layout.GROUND_SOIL -> EARTH;
		default -> made(code, Region.GRASSLAND, Blocks.DIRT);
		};
	}

	/** By tile id. */
	public static Ground[] table(Protos protos) {
		List<Ground> out = new ArrayList<>();
		protos.tiles.forEach(t -> out.add(of(t)));
		return out.toArray(Ground[]::new);
	}
}
