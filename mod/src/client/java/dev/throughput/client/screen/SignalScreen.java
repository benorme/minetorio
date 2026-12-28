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
	private static final List<String> STATES = List.of("Closed", "Held shut by its wires", "Reserved for a train", "Some ways are open", "Open");
	private static final int[] COLORS = {Style.RED, Style.RED, Style.AMBER, 0xFF3F8FD0, Style.GREEN};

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

		int state = Math.clamp(s.state(), 0, STATES.size() - 1);
		ui.paint(LEFT, TOP, (g, x, y, hot) -> {
			Style.plate(g, x, y, 14, 14);
			Style.lamp(g, x + 4, y + 4, COLORS[state]);
		});
		ui.text(LEFT + 20, TOP + 3, STATES.get(state), Style.TEXT);
		ui.fact(LEFT, TOP + 24, INNER, "Guards block", "#" + s.block());
		ui.fact(LEFT, TOP + 35, INNER, "A train is in it", s.occupied() ? "yes" : "no");

		if (s.claimedBy() < 0) {
			ui.fact(LEFT, TOP + 46, INNER, "Claimed by", "no train");
			return;
		}

		SimClient sim = ThroughputClient.sim();
		EntityDetail first = sim == null ? null : sim.detail(s.claimedBy());
		Part.Train t = first == null ? null : first.part(Part.TRAIN);
		ui.fact(LEFT, TOP + 46, INNER, "Claimed by", "train " + s.claimedBy());

		if (t != null) {
			ui.fact(LEFT, TOP + 57, INNER, "That train", TrainScreen.state(t));
		}
	}
}
