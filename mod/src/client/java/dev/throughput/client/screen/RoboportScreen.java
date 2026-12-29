package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A roboport: the robots docked in it by kind, its repair packs and its pads. */
final class RoboportScreen extends MachineScreen {
	RoboportScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Roboport r = d.part(Part.ROBOPORT);

		if (r == null) {
			super.main(ui, d, p);
			return;
		}

		int y = blocks(held(d, Layout.ROLE_ROBOTS, Layout.ROLE_MAIN), 0);
		String[][] lines = {{"Logistic robots in it", r.logistic() + ""}, {"Construction robots in it", r.construction() + ""}, {"Charging", r.charging() + ""},
				{"Waiting to charge", r.waiting() + ""}, {"Carries items up to", r.logisticRadius() / 256 + " tiles away"}, {"Builds up to", r.constructionRadius() / 256 + " tiles away"},
				{"Uses", Facts.scaled(r.draw() * 60 / 1e6, "W")}};

		for (String[] l : lines) {
			ui.fact(0, y, INNER, l[0], l[1]);
			y += 10;
		}

		if (!d.has(Part.LOGISTIC_NETWORK)) {
			ui.text(0, y + 2, "Without power it is in no network", Grey.RED);
		}
	}

	@Override
	protected String nameOf(EntityDetail.Inventory inv) {
		return inv.role() == Layout.ROLE_MAIN ? "Repair packs" : super.nameOf(inv);
	}
}
