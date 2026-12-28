package dev.throughput.client.screen;

import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

/** The look of the game's own inventory: its grey plate, sunken slots and the tabs of its creative menu. */
final class Grey {
	/** Writing on the plate, as in every chest. */
	static final int TEXT = 0xFF404040;
	static final int DIM = 0xFF6B6B6B;
	static final int RED = 0xFFA02020;
	private static final int PLATE = 0xFFC6C6C6;
	private static final int LIGHT = 0xFFFFFFFF;
	private static final int SHADE = 0xFF555555;
	private static final int DEEP = 0xFF373737;
	private static final int SLOT = 0xFF8B8B8B;
	static final int TAB_WIDTH = 26;
	static final int TAB_HEIGHT = 32;
	private static final Identifier SCROLLER = Identifier.withDefaultNamespace("widget/scroller");
	private static final Identifier SCROLLER_BACK = Identifier.withDefaultNamespace("widget/scroller_background");

	private Grey() {
	}

	static void panel(GuiGraphicsExtractor g, int x, int y, int w, int h) {
		int r = x + w;
		int b = y + h;
		g.fill(x + 2, y, r - 3, b, 0xFF000000);
		g.fill(x, y + 2, r, b - 3, 0xFF000000);
		g.fill(x + 1, y + 1, r - 2, b - 2, 0xFF000000);
		g.fill(x + 2, y + 2, r - 1, b - 1, 0xFF000000);
		g.fill(x + 3, y + 3, r - 1, b - 1, SHADE);
		g.fill(x + 1, y + 1, r - 3, b - 3, LIGHT);
		g.fill(x + 3, y + 3, r - 3, b - 3, PLATE);
		g.fill(x + 3, y + 3, x + 4, y + 4, LIGHT);
		g.fill(r - 4, b - 4, r - 3, b - 3, SHADE);
	}

	/** A sunken place with anything in it. */
	static void well(GuiGraphicsExtractor g, int x, int y, int w, int h, int inside) {
		g.fill(x, y, x + w - 1, y + h - 1, DEEP);
		g.fill(x + 1, y + 1, x + w, y + h, LIGHT);
		g.fill(x + 1, y + 1, x + w - 1, y + h - 1, inside);
	}

	static void slot(GuiGraphicsExtractor g, int x, int y) {
		well(g, x, y, 18, 18, SLOT);
	}

	static void bar(GuiGraphicsExtractor g, int x, int y, int w, int h, double full, int color) {
		well(g, x, y, w, h, DEEP);
		int n = (int) Math.round((w - 2) * Math.clamp(full, 0, 1));

		if (n > 0) {
			g.fill(x + 1, y + 1, x + 1 + n, y + h - 1, color);
			g.fill(x + 1, y + 1, x + 1 + n, y + 2, 0x40FFFFFF);
		}
	}

	/** One of the row above the plate, which begins 28 lower. */
	static void tab(GuiGraphicsExtractor g, int x, int y, int place, boolean open, ItemStack icon) {
		String name = "container/creative_inventory/tab_top_" + (open ? "selected_" : "unselected_") + Math.min(place + 1, 6);
		g.blitSprite(GuiPipeline.TEXTURED, Identifier.withDefaultNamespace(name), x, y, TAB_WIDTH, TAB_HEIGHT);
		g.item(icon, x + 5, y + 9);
	}

	static void scroller(GuiGraphicsExtractor g, int x, int y, int h, int fit, int count, int from) {
		g.blitSprite(GuiPipeline.TEXTURED, SCROLLER_BACK, x, y, 6, h);
		int size = Math.max(12, h * fit / count);
		g.blitSprite(GuiPipeline.TEXTURED, SCROLLER, x, y + (h - size) * from / Math.max(1, count - fit), 6, size);
	}
}
