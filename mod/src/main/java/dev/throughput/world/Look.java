package dev.throughput.world;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.material.MapColor;

/**
 * Rough material of a machine, for whoever only sees blocks: maps, and distant
 * terrain, which takes its colour from {@link #sprite}.
 */
public enum Look implements StringRepresentable {
	RUBBER(0x23222C, MapColor.COLOR_BLACK, "black_concrete"),
	SLATE(0x434D60, MapColor.COLOR_GRAY, "gray_concrete"),
	STEEL(0x73808F, MapColor.STONE, "stone"),
	CHALK(0xC2BFB3, MapColor.COLOR_LIGHT_GRAY, "light_gray_concrete"),
	LIMESTONE(0xCABFA3, MapColor.SAND, "sandstone_top"),
	BRICK(0xAD6347, MapColor.TERRACOTTA_ORANGE, "terracotta"),
	WOOD(0x8F6743, MapColor.WOOD, "oak_planks"),
	BRASS(0xC9983F, MapColor.TERRACOTTA_YELLOW, "yellow_terracotta"),
	EMBER(0xE26B39, MapColor.COLOR_ORANGE, "orange_concrete"),
	TEAL(0x42A59D, MapColor.COLOR_CYAN, "cyan_concrete"),
	PLUM(0x985A98, MapColor.TERRACOTTA_PURPLE, "purple_terracotta"),
	CELL(0x2B3963, MapColor.TERRACOTTA_BLUE, "blue_terracotta");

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
		Look best = STEEL;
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
