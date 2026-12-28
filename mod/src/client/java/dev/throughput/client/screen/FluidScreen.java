package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.Locale;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Whatever holds or moves fluid or heat: pipes, tanks, pumps, boilers, generators and reactors. */
final class FluidScreen extends MachineScreen {
	FluidScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	/** Facts shown elsewhere. */
	private static final int[] HIDDEN = IntStream.concat(IntStream.of(POWER), IntStream.of(Layout.FACT_PUMP_FILTER)).toArray();

	private static String units(long v) {
		double u = v / 65536.0;
		return u < 100_000 ? String.format(Locale.ROOT, "%,.0f", u) : Facts.scaled(u, "");
	}

	private static String degrees(long hundredths) {
		return String.format(Locale.ROOT, "%,.0f \u00b0C", hundredths / 100.0);
	}

	/** A fluid with how much there is of it, 20 pixels high. */
	static void gauge(Ui ui, Protos p, int x, int y, int w, int fluid, long amount, long capacity, String more) {
		ui.icon(x, y, Icons.fluid(p, fluid), null, Ui.tip(fluid < 0 ? "Empty" : Icons.fluidName(p, fluid)), null);
		ui.text(x + 22, y, fluid < 0 ? "Empty" : Icons.fluidName(p, fluid), Style.TEXT);
		ui.right(x + w, y, units(amount) + " of " + units(capacity).strip() + more, Style.TEXT);
		ui.bar(x + 22, y + 10, w - 22, 8, capacity == 0 ? 0 : amount / (double) capacity, 0xFF4E7C86);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		List<Part.Tank> tanks = d.part(Part.FLUIDS);
		boolean still = d.status() == Layout.STATUS_NONE && d.energy() == Layout.ENERGY_VOID;
		int y = TOP;

		if (!still) {
			head(ui, d);
			y += 25;
		}

		if (d.entityClass() == Layout.CLASS_PUMP) {
			filter(ui, d, p);
		}

		if (tanks != null) {
			for (int i = 0; i < Math.min(2, tanks.size()); i++) {
				Part.Tank t = tanks.get(i);
				String more = t.fluid() < 0 ? "" : ", " + degrees(t.temperature());
				gauge(ui, p, LEFT, y, INNER, t.fluid(), t.amount(), t.capacity(), more);
				y += 22;

				if (tanks.size() == 1 && t.totalCapacity() > t.capacity()) {
					ui.fact(LEFT, y, INNER, "In all it is joined to", units(t.total()) + " of " + units(t.totalCapacity()).strip());
					y += 11;
				}

				if (t.tooLong()) {
					ui.text(LEFT, y, "The pipe is too long to work; add a pump", Style.RED);
					y += 11;
				}
			}
		}

		List<EntityDetail.Inventory> held = d.inventories().stream().filter(i -> !i.slots().isEmpty()).toList();
		int x = LEFT;

		for (EntityDetail.Inventory inv : held) {
			if (y + 28 <= BOTTOM + 4) {
				ui.text(x, y + 1, roleName(inv.role()), Style.DIM);
				grid(inv, x, y + 11, 4, 0, 1);
				x += Math.max(40, inv.slots().size() * 18 + 6);
			}
		}

		int fx = held.isEmpty() ? LEFT : Math.max(LEFT + 84, x);
		facts(ui, d, p, fx, y + 2, LEFT + INNER - fx, BOTTOM - y - 2, HIDDEN);
	}

	/** The one fluid it may move. An offshore pump has no say. */
	private void filter(Ui ui, EntityDetail d, Protos p) {
		if (d.facts().stream().noneMatch(f -> f.key() == Layout.FACT_PUMP_FILTER)) {
			return;
		}

		int now = (int) d.fact(Layout.FACT_PUMP_FILTER, -1);
		ui.right(LEFT + INNER - 22, TOP + 11, now < 0 ? "Any fluid" : "Only " + Icons.fluidName(p, now), Style.DIM);
		ui.icon(LEFT + INNER - 18, TOP + 5, now < 0 ? Icons.ADD : Icons.fluid(p, now), null, Ui.tip("Pump filter", now < 0 ? "Moves any fluid" : Icons.fluidName(p, now)), b -> {
			if (b == 1) {
				push(Action.setPumpFilter(this.menu.entity, -1));
			} else {
				ui.open(Picker.fluid(p, "Any fluid", f -> push(Action.setPumpFilter(this.menu.entity, f))));
			}
		});
	}
}
