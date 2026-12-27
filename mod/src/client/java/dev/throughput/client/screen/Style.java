package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import net.minecraft.client.gui.GuiGraphicsExtractor;

/** The look of every panel: dark plate, worn edges, amber lamps. All drawn, no textures. */
public final class Style {
	public static final int TEXT = 0xFFC9C5BA;
	public static final int DIM = 0xFF85827A;
	public static final int AMBER = 0xFFE0A030;
	public static final int RED = 0xFFC03028;
	public static final int GREEN = 0xFF6F9A3C;
	private static final int EDGE = 0xFF0C0C0D;
	private static final int PLATE = 0xFF2A2B2B;
	private static final int LIT = 0xFF4A4A47;
	private static final int SHADE = 0xFF1A1B1B;
	private static final int WELL = 0xFF343634;
	private static final int BOLT = 0xFF5C5850;

	private Style() {
	}

	/** A raised plate with clipped corners. */
	public static void plate(GuiGraphicsExtractor g, int x, int y, int w, int h) {
		g.fill(x + 1, y, x + w - 1, y + h, EDGE);
		g.fill(x, y + 1, x + w, y + h - 1, EDGE);
		g.fill(x + 1, y + 1, x + w - 1, y + h - 1, PLATE);
		g.fill(x + 1, y + 1, x + w - 1, y + 2, LIT);
		g.fill(x + 1, y + h - 2, x + w - 1, y + h - 1, SHADE);
	}

	/** A plate with a bolt in each corner. */
	static void panel(GuiGraphicsExtractor g, int x, int y, int w, int h) {
		plate(g, x, y, w, h);

		for (int i = 0; i < 4; i++) {
			int bx = (i & 1) == 0 ? x + 3 : x + w - 5;
			int by = i < 2 ? y + 3 : y + h - 5;
			g.fill(bx, by, bx + 2, by + 2, BOLT);
			g.fill(bx + 1, by + 1, bx + 2, by + 2, EDGE);
		}
	}

	/** A sunken area. */
	static void well(GuiGraphicsExtractor g, int x, int y, int w, int h) {
		g.fill(x, y, x + w, y + h, SHADE);
		g.fill(x + 1, y + 1, x + w, y + h, LIT);
		g.fill(x + 1, y + 1, x + w - 1, y + h - 1, WELL);
	}

	/** The well behind a 16-pixel item at {@code x, y}. */
	static void slot(GuiGraphicsExtractor g, int x, int y) {
		well(g, x - 1, y - 1, 18, 18);
	}

	static void bar(GuiGraphicsExtractor g, int x, int y, int w, int h, float full, int color) {
		well(g, x, y, w, h);
		int n = Math.round((w - 2) * Math.clamp(full, 0, 1));
		g.fill(x + 1, y + 1, x + 1 + n, y + h - 1, color);

		// Notches, like a gauge.
		for (int i = x + 10; i < x + w - 1; i += 10) {
			g.fill(i, y + 1, i + 1, y + h - 1, 0x60000000);
		}
	}

	public static void lamp(GuiGraphicsExtractor g, int x, int y, int color) {
		g.fill(x, y, x + 6, y + 6, EDGE);
		g.fill(x + 1, y + 1, x + 5, y + 5, color);
		g.fill(x + 1, y + 1, x + 2, y + 2, 0x80FFFFFF);
	}

	public static int stateColor(EntityDetail d) {
		return switch (d.status()) {
		case Layout.STATUS_NONE -> DIM;
		case Layout.STATUS_WORKING -> GREEN;
		case Layout.STATUS_NO_POWER, Layout.STATUS_NO_FUEL -> RED;
		default -> AMBER;
		};
	}
}
