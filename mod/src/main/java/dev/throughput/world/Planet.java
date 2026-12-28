package dev.throughput.world;

import static dev.throughput.world.Ground.mix;

import java.util.Map;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * The character of a surface below, around and beyond what its tiles say: its
 * rock, its shores and lake beds, and the wild land past the edge of what has
 * been explored, where the core knows nothing and nothing can be built.
 */
public enum Planet {
	GREEN(Blocks.STONE, mix(Blocks.SAND, 26, Blocks.GRAVEL, 6), mix(Blocks.SAND, 12, Blocks.CLAY, 6, Blocks.GRAVEL, 14),
			mix(Blocks.GRAVEL, 18, Blocks.CLAY, 6, Blocks.DIRT, 8), Ground.SHALLOWS, Ground.DEEPS, Region.GRASSLAND, 0.15f, 1, 26,
			"grass-1", "grass-2", "grass-3", "grass-4", "grass-2", "dirt-6", "dirt-4", "sand-3"),
	VOLCANIC(Blocks.DEEPSLATE, mix(Blocks.BLACKSTONE, 24, Blocks.SMOOTH_BASALT, 8), mix(Blocks.BLACKSTONE, 1), mix(Blocks.BLACKSTONE, 1),
			Ground.LAVA, Ground.LAVA, Region.ASH, 0.3f, 1, 30,
			"volcanic-folds", "volcanic-smooth-stone", "volcanic-folds", "volcanic-soil-dark", "volcanic-ash-dark", "volcanic-jagged-ground",
			"volcanic-cracks", "volcanic-ash-light"),
	STORMY(Blocks.TUFF, mix(Blocks.DRIPSTONE_BLOCK, 9, Blocks.PACKED_MUD, 11, Blocks.SAND, 4, Blocks.PACKED_MUD, 8), mix(Blocks.MUD, 14, Blocks.PACKED_MUD, 10, Blocks.CLAY, 8),
			mix(Blocks.MUD, 20, Blocks.DEEPSLATE, 12), Ground.OIL_SHALLOWS, Ground.OIL_DEEPS, Region.RUINS, -0.45f, 4, 22,
			"fulgoran-dust", "fulgoran-rock", "fulgoran-dunes", "fulgoran-sand", "fulgoran-dust", "fulgoran-rock", "fulgoran-dunes", "fulgoran-rock"),
	SPORES(Blocks.STONE, mix(Blocks.MUD, 21, Blocks.MUDDY_MANGROVE_ROOTS, 7, Blocks.MOSS_BLOCK, 4), mix(Blocks.MUD, 28, Blocks.CLAY, 4), mix(Blocks.MUD, 20, Blocks.TUFF, 12),
			Ground.FEN_WATER, Ground.FEN_LAKE, Region.FEN, 0.1f, 1, 24,
			"lowland-", "midland-", "lowland-pale-green", "midland-turquoise-", "midland-yellow-", "highland-", "lowland-red-", "highland-yellow-"),
	FROZEN(Blocks.STONE, mix(Blocks.SNOW_BLOCK, 14, Blocks.PACKED_ICE, 18), mix(Blocks.PACKED_ICE, 20, Blocks.TUFF, 12), mix(Blocks.TUFF, 20, Blocks.BLUE_ICE, 12),
			Ground.ICE_SHALLOWS, Ground.ICE_SEA, Region.ICE, -0.3f, 3, 24,
			"snow-", "snow-patchy", "ice-", "snow-", "dust-", "snow-patchy", "ice-smooth", "snow-"),
	/** Nothing but what has been put there. */
	SPACE(Blocks.AIR, mix(Blocks.AIR, 1), mix(Blocks.AIR, 1), mix(Blocks.AIR, 1), Ground.NONE, Ground.NONE, Region.SPACE, 0, 1, 0);

	private static final Map<String, Planet> BY_NAME = Map.of("vulcanus", VOLCANIC, "fulgora", STORMY, "gleba", SPORES, "aquilo", FROZEN);

	final BlockState rock;
	/** On the shore and in water one can stand in. */
	final BlockState[] shore;
	final BlockState[] bed;
	final BlockState[] deepBed;
	/** What fills the wild land's lakes. */
	final Ground shallows;
	final Ground deeps;
	/** Where nothing else is said, and high in the air. */
	final Region home;
	/** From -1, all sea, to 1, all land. */
	final float dryness;
	/** How much longer than wide its patches of ground are. */
	final float wind;
	/** Blocks from the plain to the highest wild hills. */
	final float hills;
	final Ground[] wild;

	Planet(Block rock, BlockState[] shore, BlockState[] bed, BlockState[] deepBed, Ground shallows, Ground deeps, Region home, float dryness, float wind, float hills,
			String... wild) {
		this.rock = rock.defaultBlockState();
		this.shore = shore;
		this.bed = bed;
		this.deepBed = deepBed;
		this.shallows = shallows;
		this.deeps = deeps;
		this.home = home;
		this.dryness = dryness;
		this.wind = wind;
		this.hills = hills;
		this.wild = new Ground[wild.length];

		for (int i = 0; i < wild.length; i++) {
			this.wild[i] = Ground.named(wild[i]);
		}
	}

	/** By the name of a surface. */
	public static Planet of(String surface) {
		return Surfaces.floats(surface) ? SPACE : BY_NAME.getOrDefault(surface, GREEN);
	}
}
