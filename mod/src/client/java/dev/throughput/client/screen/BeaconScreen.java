package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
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
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Beacon b = d.part(Part.BEACON);

		if (b == null) {
			super.main(ui, d, p);
			return;
		}

		ui.text(LEFT, TOP, b.powered() ? "Working" : "No power", b.powered() ? Style.GREEN : Style.RED);
		ui.text(LEFT, TOP + 11, energy(d), Style.DIM);
		EntityDetail.Inventory modules = d.inventory(Layout.ROLE_MODULES);

		if (modules != null) {
			ui.text(LEFT, TOP + 26, roleName(Layout.ROLE_MODULES), Style.DIM);
			grid(modules, LEFT, TOP + 36, 4, 0, 2);
		}

		// By kind, for there may be dozens.
		SimClient sim = ThroughputClient.sim();
		Map<String, Integer> kinds = new TreeMap<>();

		for (int id : b.machines()) {
			EntityDetail m = sim == null ? null : sim.detail(id);
			Protos.EntityProto proto = m == null ? null : p.entity(m.entity().proto());
			kinds.merge(proto == null ? "..." : Names.of(Names.Kind.ENTITY, proto.name()).getString(), 1, Integer::sum);
		}

		int x = LEFT + 84;
		int w = INNER - 84;
		ui.text(x, TOP + 26, b.machines().isEmpty() ? "Reaches no machine" : "Reaches " + b.machines().size() + (b.machines().size() == 1 ? " machine" : " machines"),
				Style.DIM);
		List<Map.Entry<String, Integer>> list = new ArrayList<>(kinds.entrySet());
		ui.rows("reached", x, TOP + 38, w, BOTTOM - TOP - 38, 10, list.size(), (i, y) -> {
			ui.fit(x, y, w - 32, list.get(i).getKey(), Style.TEXT);
			ui.right(x + w - 7, y, "x" + list.get(i).getValue(), Style.TEXT);
		});
	}
}
