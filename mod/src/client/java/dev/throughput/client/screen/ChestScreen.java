package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** All of a chest's slots, and the limit past which machines may not fill it. */
final class ChestScreen extends SimScreen {
	private static final int COLUMNS = 12;
	private static final int ROWS = 4;
	private static final int BAR_Y = TOP + ROWS * 18 + 8;
	private int scroll;

	ChestScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static int rows(EntityDetail.Inventory inv) {
		return (inv.slots().size() + COLUMNS - 1) / COLUMNS;
	}

	@Override
	protected void arrange(EntityDetail d, Protos protos) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);

		if (inv == null) {
			return;
		}

		this.scroll = Math.clamp(this.scroll, 0, Math.max(0, rows(inv) - ROWS));
		grid(inv, LEFT, TOP, COLUMNS, this.scroll, ROWS);
		int n = inv.slots().size();

		// The gauge is a row of buttons, one per slot it can stop at.
		for (int i = 0; i < Math.min(n, INNER); i++) {
			int x0 = i * INNER / n;
			int x1 = (i + 1) * INNER / n;
			int bar = i + 1 == inv.bar() ? i : i + 1;
			this.buttons.add(new Button(LEFT + x0, BAR_Y, x1 - x0, 8, () -> push(Action.setBar(this.menu.entity, Layout.ROLE_MAIN, bar), false),
					List.of(Component.literal("Limit machines to " + (i + 1) + " of " + n + " slots"))));
		}
	}

	@Override
	protected void draw(GuiGraphicsExtractor g, EntityDetail d, Protos protos, int x, int y) {
		EntityDetail.Inventory inv = d.inventory(Layout.ROLE_MAIN);

		if (inv == null) {
			return;
		}

		int n = inv.slots().size();
		long used = inv.slots().stream().filter(s -> s.count() > 0).count();
		String fill = used + " / " + n + " slots";
		text(g, fill, x + this.imageWidth - LEFT - this.font.width(fill), y + 8, Style.DIM);
		Style.bar(g, x + LEFT, y + BAR_Y, INNER, 8, n == 0 ? 0 : inv.bar() / (float) n, 0xFF8A6A2A);
		text(g, inv.is(Layout.INV_SETTINGS) ? "Machines may fill " + inv.bar() + " of " + n + " slots" : "Has no limit to set",
				x + LEFT, y + BAR_Y + 11, Style.DIM);

		if (rows(inv) > ROWS) {
			int h = ROWS * 18;
			Style.well(g, x + this.imageWidth - 8, y + TOP, 4, h);
			int at = this.scroll * h / rows(inv);
			g.fill(x + this.imageWidth - 7, y + TOP + 1 + at, x + this.imageWidth - 5, y + TOP - 1 + at + ROWS * h / rows(inv), Style.AMBER);
		}
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		this.scroll -= (int) Math.signum(scrollY);
		return true;
	}
}
