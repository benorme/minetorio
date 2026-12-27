package dev.throughput.world;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.material.MapColor;

/**
 * Rough material of a machine, for whoever only sees blocks: maps, and distant
 * terrain, which takes its colour from {@link #sprite}.
 */
public enum Look implements StringRepresentable {
	SOOT(0x191A1D, MapColor.COLOR_BLACK, "black_concrete"),
	GUNMETAL(0x303436, MapColor.TERRACOTTA_BLACK, "polished_blackstone"),
	IRON(0x4F514F, MapColor.COLOR_GRAY, "cobbled_deepslate"),
	WORN(0x69655A, MapColor.DEEPSLATE, "tuff"),
	RUST(0x7C4529, MapColor.TERRACOTTA_BROWN, "brown_terracotta"),
	OLIVE(0x575D3D, MapColor.TERRACOTTA_GREEN, "green_terracotta"),
	OCHRE(0x876C35, MapColor.WOOD, "spruce_planks"),
	SAGE(0x59675E, MapColor.TERRACOTTA_CYAN, "cyan_terracotta"),
	CONCRETE(0x6C6961, MapColor.STONE, "andesite"),
	BRICK(0x573329, MapColor.TERRACOTTA_RED, "nether_bricks"),
	CHALK(0x9B9788, MapColor.COLOR_LIGHT_GRAY, "light_gray_concrete"),
	TEAL(0x36797A, MapColor.WARPED_STEM, "warped_planks"),
	PLUM(0x7A4B7E, MapColor.CRIMSON_STEM, "crimson_planks"),
	EMBER(0xB84A25, MapColor.TERRACOTTA_ORANGE, "terracotta"),
	CELL(0x27303F, MapColor.TERRACOTTA_BLUE, "blue_terracotta");

	/** The art palette's middle tone for the material. */
	private final int tone;
	public final MapColor map;
	/** A block sprite whose mean colour stands for the material. */
	public final String sprite;

	Look(int tone, MapColor map, String sprite) {
		this.tone = tone;
		this.map = map;
		this.sprite = "block/" + sprite;
	}

	static Look nearest(int rgb) {
		Look best = IRON;
		int least = Integer.MAX_VALUE;

		for (Look l : values()) {
			int dr = (l.tone >> 16 & 255) - (rgb >> 16 & 255);
			int dg = (l.tone >> 8 & 255) - (rgb >> 8 & 255);
			int db = (l.tone & 255) - (rgb & 255);
			int d = 2 * dr * dr + 4 * dg * dg + 3 * db * db;

			if (d < least) {
				least = d;
				best = l;
			}
		}

		return best;
	}

	@Override
	public String getSerializedName() {
		return name().toLowerCase(Locale.ROOT);
	}
}
