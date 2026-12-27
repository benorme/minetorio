package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.sim.SimHost;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;

/**
 * The player's side of a machine screen: their inventory and cursor, which
 * Minecraft keeps in step as usual. The machine's own slots are not here; the
 * screen draws them from the sim and changes them with actions.
 */
public final class SimMenu extends AbstractContainerMenu {
	/** Size of every machine screen, so the inventory is always in one place. */
	public static final int WIDTH = 236;
	public static final int HEIGHT = 236;
	public static final int INVENTORY_X = 38;
	public static final int INVENTORY_Y = 150;

	public final int entity;

	public SimMenu(int containerId, Inventory inventory, int entity) {
		super(Throughput.MENU, containerId);
		this.entity = entity;
		addStandardInventorySlots(inventory, INVENTORY_X, INVENTORY_Y);
	}

	/** Shift-click sends a stack into the machine. The client waits for the server. */
	@Override
	public ItemStack quickMoveStack(Player player, int index) {
		SimHost host = SimHost.active();
		Slot slot = this.slots.get(index);

		if (player instanceof ServerPlayer server && host != null && slot.hasItem()) {
			host.quickPut(server, this.entity, slot.getItem());
			slot.setChanged();
		}

		return ItemStack.EMPTY;
	}

	@Override
	public boolean stillValid(Player player) {
		SimHost host = SimHost.active();
		return !(player instanceof ServerPlayer server) || host != null && host.mayTouch(server, this.entity);
	}
}
