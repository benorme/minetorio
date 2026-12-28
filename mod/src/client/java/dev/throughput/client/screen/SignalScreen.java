package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A rail signal: what it shows and why. */
final class SignalScreen extends MachineScreen {
	SignalScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.RailSignal s = d.part(Part.RAIL_SIGNAL);

		if (s == null) {
			super.main(ui, d, p);
			return;
		}

		ui.fact(0, 0, INNER, "Train in the track ahead", s.occupied() ? "yes" : "no");

		if (s.claimedBy() < 0) {
			ui.fact(0, 10, INNER, "Kept for", "no train");
			return;
		}

		SimClient sim = ThroughputClient.sim();
		EntityDetail first = sim == null ? null : sim.detail(s.claimedBy());
		Part.Train t = first == null ? null : first.part(Part.TRAIN);
		ui.fact(0, 10, INNER, "Kept for", "a train");

		if (t != null) {
			ui.fact(0, 20, INNER, "That train", TrainScreen.state(t));
		}
	}
}
