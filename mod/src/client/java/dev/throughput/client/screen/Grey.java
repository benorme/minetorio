package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

/** The look of the game's own inventory: its grey plate, sunken slots, buttons and the tabs of its creative menu. */
public final class Grey {
	/** Writing on the plate, as in every chest. */
	public static final int TEXT = 0xFF404040;
	public static final int DIM = 0xFF6B6B6B;
	static final int RED = 0xFFA02020;
	static final int GREEN = 0xFF2E6F1E;
	static final int AMBER = 0xFF8A5A00;
	/** How far something is. */
	static final int DONE = 0xFF6FA83C;
	static final int BONUS = 0xFF5A7FC0;
	/** Over what one has chosen in a list. */
	static final int CHOSEN = 0x70FFFFFF;
	/** Under what one has not enough for. */
	static final int LACKS = 0xFFA87070;
	/** What a machine is doing: the same three everywhere. */
	static final int GOES = 0xFF4CA83A;
	static final int WAITS = 0xFFE3B32B;
	static final int STOPPED = 0xFFC93A2E;
	private static final int PLATE = 0xFFC6C6C6;
	private static final int LIGHT = 0xFFFFFFFF;
	private static final int SHADE = 0xFF555555;
	private static final int DEEP = 0xFF373737;
	private static final int SLOT = 0xFF8B8B8B;
	static final int TAB_WIDTH = 26;
	static final int TAB_HEIGHT = 32;
	private static final Identifier ARROW = Identifier.withDefaultNamespace("container/furnace/burn_progress");
	private static final Identifier SCROLLER = Identifier.withDefaultNamespace("widget/scroller");
	private static final Identifier SCROLLER_BACK = Identifier.withDefaultNamespace("widget/scroller_background");

	private Grey() {
	}

	public static void panel(GuiGraphicsExtractor g, int x, int y, int w, int h) {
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
		int fine = fine(g);
		int n = (int) Math.round((w - 2) * fine * Math.clamp(full, 0, 1));

		if (n > 0) {
			g.pose().pushMatrix();
			g.pose().translate(x + 1, y + 1);
			g.pose().scale(1f / fine, 1);
			g.fill(0, 0, n, h - 2, color);
			g.fill(0, 0, n, 1, 0x40FFFFFF);
			g.pose().popMatrix();
		}
	}

	/** Pixels of the screen to one of the menu's: what grows slowly goes by these, or one sees the steps. */
	private static int fine(GuiGraphicsExtractor g) {
		return Math.max(1, Math.round(g.pose().m00() * Minecraft.getInstance().getWindow().getGuiScale()));
	}

	/** One of the row above the plate, which begins 28 lower. */
	static void tab(GuiGraphicsExtractor g, int x, int y, int place, boolean open, ItemStack icon) {
		tab(g, x, y, place, open, false);
		g.item(icon, x + 5, y + 9);
	}

	/** Without a picture; {@code below} for the row under the plate, which ends 4 below its top. */
	static void tab(GuiGraphicsExtractor g, int x, int y, int place, boolean open, boolean below) {
		sprite(g, "container/creative_inventory/tab_" + (below ? "bottom_" : "top_") + (open ? "selected_" : "unselected_") + Math.min(place + 1, 6), x, y, TAB_WIDTH,
				TAB_HEIGHT);
	}

	static void scroller(GuiGraphicsExtractor g, int x, int y, int h, int fit, int count, int from) {
		g.blitSprite(GuiPipeline.TEXTURED, SCROLLER_BACK, x, y, 6, h);
		int size = Math.max(12, h * fit / count);
		g.blitSprite(GuiPipeline.TEXTURED, SCROLLER, x, y + (h - size) * from / Math.max(1, count - fit), 6, size);
	}

	/** A round lamp of 7 pixels. */
	public static void dot(GuiGraphicsExtractor g, int x, int y, int color) {
		g.fill(x + 2, y, x + 5, y + 7, DEEP);
		g.fill(x, y + 2, x + 7, y + 5, DEEP);
		g.fill(x + 1, y + 1, x + 6, y + 6, DEEP);
		g.fill(x + 2, y + 1, x + 5, y + 6, color);
		g.fill(x + 1, y + 2, x + 6, y + 5, color);
		g.fill(x + 2, y + 2, x + 3, y + 3, 0xA0FFFFFF);
	}

	private static void sprite(GuiGraphicsExtractor g, String name, int x, int y, int w, int h) {
		g.blitSprite(GuiPipeline.TEXTURED, Identifier.withDefaultNamespace(name), x, y, w, h);
	}

	/** One of the game's buttons; {@code down} for the one of several that is chosen. */
	static void button(GuiGraphicsExtractor g, int x, int y, int w, int h, boolean hot, boolean down) {
		sprite(g, down ? "widget/button_disabled" : hot ? "widget/button_highlighted" : "widget/button", x, y, w, h);
	}

	/** 14 pixels square. */
	static void cross(GuiGraphicsExtractor g, int x, int y, boolean hot) {
		sprite(g, hot ? "widget/cross_button_highlighted" : "widget/cross_button", x, y, 14, 14);
	}

	/** A box of 11 pixels with the game's check mark in it. */
	static void tick(GuiGraphicsExtractor g, int x, int y, boolean on, boolean hot) {
		well(g, x, y, 11, 11, hot ? 0xFFA8A8A8 : SLOT);

		if (on) {
			sprite(g, "icon/checkmark", x + 1, y + 2, 9, 8);
		}
	}

	/** The furnace's arrow, 24 by 16, filled as far as something is done. */
	static void arrow(GuiGraphicsExtractor g, int x, int y, double done) {
		// Only the full one is a picture of its own.
		g.fill(x, y + 6, x + 14, y + 10, SLOT);

		for (int i = 0; i < 8; i++) {
			g.fill(x + 14 + i, y + i, x + 15 + i, y + 16 - i, SLOT);
		}

		int fine = fine(g);
		int n = (int) Math.round(24 * fine * Math.clamp(done, 0, 1));

		if (n > 0) {
			g.pose().pushMatrix();
			g.pose().translate(x, y);
			g.pose().scale(1f / fine, 1);
			g.blitSprite(GuiPipeline.TEXTURED, ARROW, 24 * fine, 16, 0, 0, 0, 0, n, 16);
			g.pose().popMatrix();
		}
	}

	static void field(GuiGraphicsExtractor g, int x, int y, int w, int h, boolean busy) {
		sprite(g, busy ? "widget/text_field_highlighted" : "widget/text_field", x, y, w, h);
	}

	/** {@code at} from 0 to 1. */
	static void slider(GuiGraphicsExtractor g, int x, int y, int w, int h, double at, boolean hot) {
		sprite(g, "widget/slider", x, y, w, h);
		sprite(g, hot ? "widget/slider_handle_highlighted" : "widget/slider_handle", x + (int) Math.round((w - 8) * at), y, 8, h);
	}

	/** Under and over what the mouse is on, as the game marks its own slots; {@code x, y} is where the item lies. */
	static void lit(GuiGraphicsExtractor g, int x, int y, boolean front) {
		sprite(g, front ? "container/slot_highlight_front" : "container/slot_highlight_back", x - 4, y - 4, 24, 24);
	}

	/** The red cross that shuts places of a chest; {@code x, y} is where an item would lie. */
	static void shut(GuiGraphicsExtractor g, int x, int y) {
		sprite(g, "container/beacon/cancel", x - 1, y - 1, 18, 18);
	}
}
