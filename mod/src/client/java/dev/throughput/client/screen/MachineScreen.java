package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Works for anything: every inventory it has, by role, and what it is doing. */
final class MachineScreen extends SimScreen {
	private static final int COLUMNS = 8;

	MachineScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected void arrange(EntityDetail d, Protos protos) {
		int y = TOP + 26;

		for (EntityDetail.Inventory inv : d.inventories()) {
			y = grid(inv, LEFT + 56, y, COLUMNS, 0, 2) + 4;
		}
	}

	@Override
	protected void draw(GuiGraphicsExtractor g, EntityDetail d, Protos protos, int x, int y) {
		text(g, d.stateName() == null ? "In place" : d.stateName(), x + LEFT, y + TOP, Style.AMBER);
		text(g, energy(d), x + LEFT, y + TOP + 11, Style.DIM);
		int row = y + TOP + 26;

		for (EntityDetail.Inventory inv : d.inventories()) {
			text(g, roleName(inv.role()), x + LEFT, row + 5, Style.DIM);
			row += Math.min(2, (inv.slots().size() + COLUMNS - 1) / COLUMNS) * 18 + 4;
		}

		if (d.inventories().isEmpty()) {
			text(g, "Nothing to put in or take out", x + LEFT, row + 5, Style.DIM);
		}
	}
}
