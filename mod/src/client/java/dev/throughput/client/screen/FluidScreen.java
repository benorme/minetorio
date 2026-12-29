package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.Locale;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Whatever holds or moves fluid or heat: pipes, tanks, pumps, boilers, generators and reactors. */
final class FluidScreen extends MachineScreen {
	FluidScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static String units(long v) {
		double u = v / 65536.0;
		return u < 100_000 ? String.format(Locale.ROOT, "%,.0f", u) : Facts.scaled(u, "");
	}

	private static String degrees(long hundredths) {
		return String.format(Locale.ROOT, "%,.0f \u00b0C", hundredths / 100.0);
	}

	/** A fluid with how much there is of it, 20 pixels high. */
	static void gauge(Ui ui, Protos p, int x, int y, int w, int fluid, long amount, long capacity) {
		ui.icon(x, y, Icons.fluid(p, fluid), null, Ui.tip(fluid < 0 ? "Empty" : Icons.fluidName(p, fluid)), null);
		ui.text(x + 22, y, fluid < 0 ? "Empty" : Icons.fluidName(p, fluid), Grey.TEXT);
		ui.right(x + w, y, units(amount) + " of " + units(capacity).strip(), Grey.TEXT);
		ui.bar(x + 22, y + 10, w - 22, 8, capacity == 0 ? 0 : amount / (double) capacity, 0xFF4E8CB8);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		List<Part.Tank> tanks = d.part(Part.FLUIDS);
		int y = progress(ui, d, 0);

		if (d.entityClass() == Layout.CLASS_PUMP) {
			y = filter(ui, d, p, y);
		}

		for (Part.Tank t : tanks == null ? List.<Part.Tank>of() : tanks) {
			boolean some = t.fluid() >= 0 && t.amount() > 0;
			gauge(ui, p, 0, y, some ? INNER - 18 : INNER, t.fluid(), t.amount(), t.capacity());

			if (some) {
				ui.remove(INNER - 14, y + 2, "Throw it away", "Shift-click: out of its pipes as well",
						() -> push(Action.flush(this.menu.entity, t.box(), this.minecraft.hasShiftDown())));
			}

			y += 22;

			if (t.fluid() >= 0) {
				ui.fact(0, y, INNER, "Temperature", degrees(t.temperature()));
				y += 10;
			}

			if (tanks.size() == 1 && t.totalCapacity() > t.capacity()) {
				ui.fact(0, y, INNER, "With its pipes", units(t.total()) + " of " + units(t.totalCapacity()).strip());
				y += 10;
			}

			if (t.tooLong()) {
				ui.text(0, y, "The pipe is too long; add a pump", Grey.RED);
				y += 10;
			}

			y += 3;
		}

		runs(ui, d, facts(ui, d, p, blocks(d.inventories(), y), Layout.FACT_PUMP_FILTER));
	}

	/** The one fluid it may move. An offshore pump has no say. */
	private int filter(Ui ui, EntityDetail d, Protos p, int y) {
		if (d.facts().stream().noneMatch(f -> f.key() == Layout.FACT_PUMP_FILTER)) {
			return y;
		}

		int now = (int) d.fact(Layout.FACT_PUMP_FILTER, -1);
		ui.icon(0, y, now < 0 ? Icons.ADD : Icons.fluid(p, now), null, Ui.tip("Pump filter", now < 0 ? "Moves any fluid" : Icons.fluidName(p, now)), b -> {
			if (b == 1) {
				push(Action.setPumpFilter(this.menu.entity, -1));
			} else {
				ui.open(Picker.fluid(p, "Any fluid", f -> push(Action.setPumpFilter(this.menu.entity, f))));
			}
		});
		ui.fit(23, y + 5, INNER - 23, now < 0 ? "Moves any fluid" : "Moves only " + Icons.fluidName(p, now), Grey.TEXT);
		return y + 23;
	}
}
