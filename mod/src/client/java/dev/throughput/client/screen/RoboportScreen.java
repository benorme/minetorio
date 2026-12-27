package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A roboport: the robots docked in it by kind, its repair kits and its pads. */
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

		EntityDetail.Inventory robots = d.inventory(Layout.ROLE_ROBOTS);
		EntityDetail.Inventory kits = d.inventory(Layout.ROLE_MAIN);
		ui.text(LEFT, TOP, "Docked robots", Style.DIM);

		if (robots != null && !robots.slots().isEmpty()) {
			grid(robots, LEFT, TOP + 10, 7, 0, 1);
		} else {
			ui.text(LEFT, TOP + 15, "none", Style.DIM);
		}

		if (kits != null) {
			ui.text(LEFT + 134, TOP, "Repair kits", Style.DIM);
			grid(kits, LEFT + 134, TOP + 10, 4, 0, 1);
		}

		int y = TOP + 34;
		ui.fact(LEFT, y, INNER, "Logistic / building robots here", r.logistic() + " / " + r.construction());
		ui.fact(LEFT, y + 11, INNER, "Charging, waiting for a pad", r.charging() + ", " + r.waiting());
		ui.fact(LEFT, y + 22, INNER, "Power", Facts.scaled(r.draw() * 60 / 1e6, "W") + " at " + Math.round(r.power() * 100.0 / (1 << 20)) + "%");
		ui.fact(LEFT, y + 33, INNER, "Reach, for items and for building", r.logisticRadius() / 256 + ", " + r.constructionRadius() / 256 + " tiles");

		if (!d.has(Part.LOGISTIC_NETWORK)) {
			ui.text(LEFT, y + 48, "Without power it is in no network", Style.RED);
		}
	}
}
