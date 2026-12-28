package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** What a collector of asteroid chunks holds, and which it takes. */
final class CollectorScreen extends MachineScreen {
	CollectorScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private void chunks(Consumer<List<Integer>> how) {
		change(Part.COLLECTOR, c -> Action.setCollector(this.menu.entity, c.chunks()), c -> how.accept(c.chunks()));
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Collector c = d.part(Part.COLLECTOR);

		if (c == null) {
			super.main(ui, d, p);
			return;
		}

		int y = blocks(d.inventories(), 0);
		ui.text(0, y, c.any() ? "Takes any chunk" : "Takes only these", Grey.DIM);
		y += 11;
		int n = c.chunks().size();

		for (int i = 0; i < n; i++) {
			int chunk = c.chunks().get(i);
			int signal = p.signal(Protos.SignalKind.CHUNK, chunk, p.baseQuality);
			ui.icon(i * 18, y, Icons.signal(p, signal), null, Ui.tip(Icons.signalName(p, signal), "Right-click to remove"), b -> {
				if (b == 1) {
					chunks(list -> list.remove((Integer) chunk));
				}
			});
		}

		ui.icon(n * 18, y, Icons.ADD, null, Ui.tip("Take only certain chunks"), b -> ui.open(Picker.chunk(p, i -> chunks(list -> {
			if (!list.contains(i)) {
				list.add(i);
			}
		}))));
		y += 23;
		ui.fact(0, y, INNER, "Arms out", c.out() + " of " + c.arms());
		runs(ui, d, facts(ui, d, p, y + 10));
	}
}
