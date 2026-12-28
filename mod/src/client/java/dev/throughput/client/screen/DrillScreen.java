package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.Locale;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A drill: what it digs, how much of each kind is left, and where that goes. */
final class DrillScreen extends MachineScreen {
	private static final int[] HIDDEN = IntStream.concat(IntStream.of(POWER), IntStream.of(Layout.FACT_ORE, Layout.FACT_ORE_LEFT, Layout.FACT_ORE_KIND,
			Layout.FACT_ORE_KIND_LEFT)).toArray();

	DrillScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		int y = progress(ui, d, 0);

		if (d.bonusProgress() > 0) {
			ui.text(0, y, "Bonus", Grey.DIM);
			ui.bar(40, y, INNER - 40, 8, d.bonusProgress() / 10000.0, Grey.BONUS);
			y += 12;
		}

		long now = d.fact(Layout.FACT_ORE, -1);

		// Which it is, and then how much there is of it.
		for (int i = 0; i + 1 < d.facts().size(); i++) {
			if (d.facts().get(i).key() == Layout.FACT_ORE_KIND) {
				int kind = (int) d.facts().get(i).value();
				String ore = p.resources.get(kind).name();
				String name = Names.of(Names.Kind.ENTITY, ore).getString();
				ui.icon(0, y, Icons.named(ore), null, Ui.tip(name), null);
				ui.text(22, y, name, Grey.TEXT);
				ui.text(22, y + 10, String.format(Locale.ROOT, "%,d left", d.facts().get(i + 1).value()), Grey.DIM);

				if (kind == now) {
					ui.right(INNER, y, "digs this now", Grey.GREEN);
				}

				y += 21;
			}
		}

		List<Part.Tank> tanks = d.part(Part.FLUIDS);

		for (Part.Tank t : tanks == null ? List.<Part.Tank>of() : tanks) {
			FluidScreen.gauge(ui, p, 0, y, INNER, t.fluid(), t.amount(), t.capacity());
			y += 22;
		}

		runs(ui, d, facts(ui, d, p, blocks(d.inventories(), y), HIDDEN));
	}
}
