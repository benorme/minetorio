package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/**
 * Works for anything: its status, every inventory it has on the left, and every
 * fact the core reports on the right.
 */
final class MachineScreen extends SimScreen {
	private static final int COLUMNS = 4;
	private static final int BOTTOM = SimMenu.INVENTORY_Y - 20;
	private static final int FACTS_X = LEFT + 84;
	private static final int FACTS_Y = TOP + 28;
	private static final int LINES = (BOTTOM - FACTS_Y) / 10;
	private static final int FACTS_W = INNER - 84;
	private int scroll;

	MachineScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	/** Gives a value a line of its own where it does not fit beside its label. */
	private List<Facts.Line> split(List<Facts.Line> lines) {
		List<Facts.Line> out = new ArrayList<>();

		for (Facts.Line l : lines) {
			if (this.font.width(l.label()) + 6 + this.font.width(l.value()) <= FACTS_W) {
				out.add(l);
			} else {
				out.add(new Facts.Line(l.label(), ""));
				out.add(new Facts.Line("", l.value()));
			}
		}

		return out;
	}

	private interface Place {
		void at(EntityDetail.Inventory inv, int y);
	}

	/** Stacks the inventories; what does not fit is left to the facts to mention. */
	private static void stack(EntityDetail d, Place place) {
		int y = FACTS_Y;

		for (EntityDetail.Inventory inv : d.inventories()) {
			int rows = Math.min(2, (inv.slots().size() + COLUMNS - 1) / COLUMNS);

			if (rows > 0 && y + 9 + rows * 18 <= BOTTOM + 4) {
				place.at(inv, y);
				y += 11 + rows * 18;
			}
		}
	}

	@Override
	protected void arrange(EntityDetail d, Protos protos) {
		stack(d, (inv, y) -> grid(inv, LEFT, y + 9, COLUMNS, 0, 2));
	}

	@Override
	protected void draw(GuiGraphicsExtractor g, EntityDetail d, Protos protos, int x, int y) {
		SimClient sim = ThroughputClient.sim();
		text(g, Facts.status(d), x + LEFT, y + TOP, Style.stateColor(d));
		text(g, energy(d), x + LEFT, y + TOP + 11, Style.DIM);

		if (d.progress() > 0) {
			Style.bar(g, x + FACTS_X + 42, y + TOP, INNER - 126, 7, d.progress() / 65535f, 0xFFB07A24);
		}

		stack(d, (inv, at) -> text(g, inventoryName(inv), x + LEFT, y + at, Style.DIM));
		List<Facts.Line> facts = sim == null ? List.of() : split(Facts.lines(d, sim, protos));
		this.scroll = Math.clamp(this.scroll, 0, Math.max(0, facts.size() - LINES));

		for (int i = 0; i < Math.min(LINES, facts.size() - this.scroll); i++) {
			Facts.Line line = facts.get(i + this.scroll);
			text(g, line.label(), x + FACTS_X, y + FACTS_Y + i * 10, Style.DIM);
			String value = this.font.plainSubstrByWidth(line.value(), FACTS_W);
			text(g, value, x + LEFT + INNER - this.font.width(value), y + FACTS_Y + i * 10, Style.TEXT);
		}

		if (facts.isEmpty() && d.inventories().isEmpty()) {
			text(g, "Nothing to put in or take out", x + LEFT, y + FACTS_Y, Style.DIM);
		}
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		this.scroll -= (int) Math.signum(scrollY);
		return true;
	}
}
