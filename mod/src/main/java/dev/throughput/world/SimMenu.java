package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.sim.SimHost;
import io.netty.buffer.ByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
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
	/** What the screen is of. The class is told at once, so the right screen opens before any detail arrives. */
	public record Target(int entity, int entityClass) {
		public static final StreamCodec<ByteBuf, Target> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, Target::entity, ByteBufCodecs.VAR_INT,
				Target::entityClass, Target::new);
	}

	public final int entity;
	public final int entityClass;

	public SimMenu(int containerId, Inventory inventory, Target target) {
		super(Throughput.MENU, containerId);
		this.entity = target.entity;
		this.entityClass = target.entityClass;
		// Counted from the corner of the first; the screen says where that is.
		addStandardInventorySlots(inventory, 1, 1);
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
