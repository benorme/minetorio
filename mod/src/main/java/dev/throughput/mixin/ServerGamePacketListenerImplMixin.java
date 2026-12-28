package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.bar.Toolbar;
import java.util.List;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;

/** Where a player puts things by hand, the toolbar follows. */
@Mixin(ServerGamePacketListenerImpl.class)
abstract class ServerGamePacketListenerImplMixin {
	@Shadow
	public ServerPlayer player;

	@WrapOperation(method = "handleContainerClick", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/world/inventory/AbstractContainerMenu;clicked(IILnet/minecraft/world/inventory/ContainerInput;Lnet/minecraft/world/entity/player/Player;)V"))
	private void throughput$clicked(AbstractContainerMenu menu, int slot, int button, ContainerInput input, Player who, Operation<Void> own) {
		// The others do not aim at a slot of the bar.
		boolean aimed = input == ContainerInput.PICKUP || input == ContainerInput.SWAP || input == ContainerInput.QUICK_CRAFT || input == ContainerInput.CLONE;
		List<ItemStack> before = aimed ? Toolbar.bar(this.player) : List.of();
		own.call(menu, slot, button, input, who);

		if (!before.isEmpty()) {
			Toolbar.byHand(this.player, before);
		}
	}

	@WrapOperation(method = "handleSetCreativeModeSlot", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/inventory/Slot;setByPlayer(Lnet/minecraft/world/item/ItemStack;)V"))
	private void throughput$creative(Slot slot, ItemStack stack, Operation<Void> own) {
		List<ItemStack> before = Toolbar.bar(this.player);
		own.call(slot, stack);

		if (!before.isEmpty()) {
			Toolbar.byHand(this.player, before);
		}
	}
}
