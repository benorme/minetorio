package dev.throughput.world;

import java.util.Locale;
import net.minecraft.resources.Identifier;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.material.MapColor;

/**
 * Colour of a machine for whoever only sees blocks: maps, and distant terrain,
 * which takes it from {@link #sprite}. The tones are the means our models show
 * from above, gathered into twenty groups; darkest first.
 */
public enum Look implements StringRepresentable {
	L00(0x252427),
	L01(0x2D2C2E),
	L02(0x373434),
	L03(0x443B32),
	L04(0x3B3B3C),
	L05(0x44403F),
	L06(0x603B2D),
	L07(0x504F2D),
	L08(0x54413D),
	L09(0x494846),
	L10(0x624534),
	L11(0x3C5754),
	L12(0x60513F),
	L13(0x7E4430),
	L14(0x56544F),
	L15(0x67574B),
	L16(0x795D3C),
	L17(0x605F58),
	L18(0x714571),
	L19(0x72736C);

	private final int tone;
	public final MapColor map;
	/** A plain square of the tone. */
	public final Identifier sprite;

	Look(int tone) {
		this.tone = tone;
		this.map = mapColor(tone);
		this.sprite = Identifier.fromNamespaceAndPath("throughput_far", String.format(Locale.ROOT, "block/look_%02d", ordinal()));
	}

	/** Red, green and blue. */
	public int tone() {
		return this.tone;
	}

	private static int distance(int a, int b) {
		int dr = (a >> 16 & 255) - (b >> 16 & 255);
		int dg = (a >> 8 & 255) - (b >> 8 & 255);
		int db = (a & 255) - (b & 255);
		return 2 * dr * dr + 4 * dg * dg + 3 * db * db;
	}

	private static MapColor mapColor(int tone) {
		MapColor best = MapColor.STONE;

		// Zero is "nothing here"; ids end where byId starts returning that.
		for (int id = 1; id < 64; id++) {
			MapColor c = MapColor.byId(id);

			if (c != MapColor.NONE && distance(c.col, tone) < distance(best.col, tone)) {
				best = c;
			}
		}

		return best;
	}

	static Look nearest(int rgb) {
		Look best = values()[0];

		for (Look l : values()) {
			best = distance(l.tone, rgb) < distance(best.tone, rgb) ? l : best;
		}

		return best;
	}

	/** For things without a model. */
	static Look plain() {
		return nearest(0x4F514F);
	}

	@Override
	public String getSerializedName() {
		return name().toLowerCase(Locale.ROOT);
	}
}
