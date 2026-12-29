package dev.throughput.client.screen;

import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.Locale;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Works for anything: how far it is, every inventory it has, and every fact the core reports. */
class MachineScreen extends SimScreen {
	/** What the statistics of its network show better. */
	private static final int[] POWER = {Layout.FACT_NET_SATISFACTION, Layout.FACT_NET_DEMAND, Layout.FACT_NET_SUPPLY, Layout.FACT_NET_STORED, Layout.FACT_NET_CAPACITY};

	MachineScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		runs(ui, d, facts(ui, d, p, blocks(d.inventories(), progress(ui, d, 0))));
	}

	/** How far it is with what it does. The bar of a machine that has jobs stays between two of them, or all below would jump. */
	static int progress(Ui ui, EntityDetail d, int y) {
		if (d.progress() == 0 && d.craftLen() == 0) {
			return y;
		}

		ui.bar(0, y, INNER, 9, Running.of(d, Running::job), Grey.DONE);
		return y + 14;
	}

	/** What its productivity has gathered for something free, and how much each job adds. */
	static int bonus(Ui ui, EntityDetail d, int y) {
		long each = d.fact(Layout.FACT_PRODUCTIVITY, 0);

		if (each == 0 && d.bonusProgress() == 0) {
			return y;
		}

		String more = each == 0 ? "" : String.format(Locale.ROOT, "+%.0f%%", each * 100 / 65536.0);
		int wide = more.isEmpty() ? 0 : ui.font.width(more) + 4;
		ui.text(0, y, "Bonus", Grey.DIM);
		ui.bar(40, y, INNER - 40 - wide, 8, Running.of(d, Running::bonus), Grey.BONUS);
		ui.right(INNER, y, more, Grey.DIM);
		return y + 12;
	}

	/** What it runs on. */
	static int runs(Ui ui, EntityDetail d, int y) {
		Facts.Line energy = energy(d);

		if (energy.label().isEmpty()) {
			return y;
		}

		ui.fact(0, y + 1, INNER, energy.label(), energy.value());
		return y + 11;
	}

	/** A line for each fact but those {@code without}, or two where the value does not fit beside its label. */
	static int facts(Ui ui, EntityDetail d, Protos p, int y, int... without) {
		for (Facts.Line l : Facts.lines(d, ThroughputClient.sim(), p, IntStream.concat(IntStream.of(POWER), IntStream.of(without)).toArray())) {
			boolean fits = ui.font.width(l.label()) + 6 + ui.font.width(l.value()) <= INNER;
			ui.fact(0, y + 1, INNER, l.label(), fits ? l.value() : "");
			y += 10;

			if (!fits) {
				ui.fact(0, y + 1, INNER, "", l.value());
				y += 10;
			}
		}

		return y;
	}
}
