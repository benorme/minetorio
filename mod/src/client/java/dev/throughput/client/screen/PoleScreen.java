package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A pole: it leads to the statistics of its electric network, at once unless there is something to say about its red and green wires. */
final class PoleScreen extends MachineScreen {
	PoleScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static void statistics(EntityDetail d) {
		StatisticsScreen.network((int) d.fact(Layout.FACT_NETWORK, -1)).show();
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		boolean network = d.fact(Layout.FACT_NETWORK, -1) >= 0;
		List<Part.Network> wires = d.part(Part.SIGNALS);

		if (network && (wires == null || wires.isEmpty())) {
			// Not while this screen is being laid out.
			this.minecraft.execute(() -> {
				if (this.minecraft.gui.screen() == this) {
					statistics(d);
				}
			});
			return;
		}

		if (network) {
			ui.button(0, 0, INNER, "Electricity statistics", "What its network makes, uses and stores", () -> statistics(d));
		}

		facts(ui, d, p, network ? 19 : 0, POWER);
	}
}
