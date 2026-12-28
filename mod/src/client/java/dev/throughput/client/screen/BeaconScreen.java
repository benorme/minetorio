package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A beacon: its modules, and the machines they act on. */
final class BeaconScreen extends MachineScreen {
	BeaconScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected String state(EntityDetail d) {
		Part.Beacon b = d.part(Part.BEACON);
		return b == null ? super.state(d) : b.powered() ? "Working" : "No power";
	}

	@Override
	protected int stateColor(EntityDetail d) {
		Part.Beacon b = d.part(Part.BEACON);
		return b == null ? super.stateColor(d) : b.powered() ? Grey.GOES : Grey.STOPPED;
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Beacon b = d.part(Part.BEACON);

		if (b == null) {
			super.main(ui, d, p);
			return;
		}

		int y = runs(ui, d, blocks(held(d, Layout.ROLE_MODULES), 0)) + 4;
		// By kind, for there may be dozens.
		SimClient sim = ThroughputClient.sim();
		Map<String, Integer> kinds = new TreeMap<>();

		for (int id : b.machines()) {
			EntityDetail m = sim == null ? null : sim.detail(id);
			Protos.EntityProto proto = m == null ? null : p.entity(m.entity().proto());
			kinds.merge(proto == null ? "..." : Names.of(Names.Kind.ENTITY, proto.name()).getString(), 1, Integer::sum);
		}

		int n = b.machines().size();
		ui.text(0, y, n == 0 ? "Reaches no machine" : "Reaches " + n + (n == 1 ? " machine" : " machines"), Grey.DIM);

		for (Map.Entry<String, Integer> k : kinds.entrySet()) {
			y += 10;
			ui.fit(0, y, INNER - 32, k.getKey(), Grey.TEXT);
			ui.right(INNER, y, "x" + k.getValue(), Grey.TEXT);
		}
	}
}
