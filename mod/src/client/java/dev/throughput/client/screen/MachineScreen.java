package dev.throughput.client.screen;

import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/**
 * Works for anything: its status, every inventory it has on the left, and every
 * fact the core reports on the right.
 */
class MachineScreen extends SimScreen {
	private static final int COLUMNS = 4;

	MachineScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		head(ui, d);
		int y = TOP + 28;
		inventories(ui, d, y);
		boolean slots = d.inventories().stream().anyMatch(i -> !i.slots().isEmpty());
		facts(ui, d, p, slots ? LEFT + 84 : LEFT, y, slots ? INNER - 84 : INNER, BOTTOM - y);

		if (d.facts().isEmpty() && !slots) {
			ui.text(LEFT, y, "Nothing to put in or take out", Style.DIM);
		}
	}

	/** Its status, its energy and how far it is. */
	static void head(Ui ui, EntityDetail d) {
		ui.text(LEFT, TOP, Facts.status(d), Style.stateColor(d));
		ui.text(LEFT, TOP + 11, energy(d), Style.DIM);

		if (d.progress() > 0) {
			ui.bar(LEFT + 126, TOP, INNER - 126, 7, d.progress() / 65535.0, 0xFFB07A24);
		}
	}

	/** Stacks the inventories; what does not fit is left to the facts to mention. */
	void inventories(Ui ui, EntityDetail d, int y) {
		for (EntityDetail.Inventory inv : d.inventories()) {
			int rows = Math.min(2, (inv.slots().size() + COLUMNS - 1) / COLUMNS);

			if (rows > 0 && y + 9 + rows * 18 <= BOTTOM + 4) {
				ui.text(LEFT, y, inventoryName(inv), Style.DIM);
				grid(inv, LEFT, y + 9, COLUMNS, 0, 2);
				y += 11 + rows * 18;
			}
		}
	}

	/** Every fact, a value on a line of its own where it does not fit beside its label. */
	static void facts(Ui ui, EntityDetail d, Protos p, int x, int y, int w, int h, int... without) {
		List<Facts.Line> lines = new ArrayList<>();

		for (Facts.Line l : Facts.lines(d, ThroughputClient.sim(), p, without)) {
			if (ui.font.width(l.label()) + 6 + ui.font.width(l.value()) <= w - 6) {
				lines.add(l);
			} else {
				lines.add(new Facts.Line(l.label(), ""));
				lines.add(new Facts.Line("", l.value()));
			}
		}

		int room = lines.size() * 10 > h ? w - 7 : w;
		ui.rows("facts", x, y, w, h, 10, lines.size(), (i, at) -> ui.fact(x, at, room, lines.get(i).label(), lines.get(i).value()));
	}

	/** The facts the power page shows better. */
	static final int[] POWER = {Layout.FACT_NETWORK, Layout.FACT_NET_SATISFACTION, Layout.FACT_NET_DEMAND, Layout.FACT_NET_SUPPLY,
			Layout.FACT_NET_STORED, Layout.FACT_NET_CAPACITY};
}
