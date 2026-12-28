package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A rail signal: what it shows and why. */
final class SignalScreen extends MachineScreen {
	/** By {@code Layout.SIGNAL_*}. */
	private static final List<String> STATES = List.of("Closed", "Closed by wires", "Kept for a train", "Partly open", "Open");
	private static final int[] COLORS = {Grey.STOPPED, Grey.STOPPED, Grey.WAITS, 0xFF3F8FD0, Grey.GOES};

	SignalScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static int now(EntityDetail d) {
		Part.RailSignal s = d.part(Part.RAIL_SIGNAL);
		return s == null ? -1 : Math.clamp(s.state(), 0, STATES.size() - 1);
	}

	@Override
	protected String state(EntityDetail d) {
		return now(d) < 0 ? "" : STATES.get(now(d));
	}

	@Override
	protected int stateColor(EntityDetail d) {
		return now(d) < 0 ? Grey.DIM : COLORS[now(d)];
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
