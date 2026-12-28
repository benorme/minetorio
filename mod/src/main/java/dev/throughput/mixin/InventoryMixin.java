package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import dev.throughput.bar.Toolbar;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** What comes in goes to the slot of the bar that waits for it, and past those that wait for something else. */
@Mixin(Inventory.class)
abstract class InventoryMixin {
	@WrapOperation(method = {"addResource(Lnet/minecraft/world/item/ItemStack;)I",
			"placeItemBackInInventory(Lnet/minecraft/world/item/ItemStack;ZLnet/minecraft/util/Prediction;)V"},
			at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/player/Inventory;getSlotWithRemainingSpace(Lnet/minecraft/world/item/ItemStack;)I"))
	private int throughput$waiting(Inventory self, ItemStack stack, Operation<Integer> own) {
		int slot = Toolbar.waiting(self, stack);
		return slot >= 0 ? slot : own.call(self, stack);
	}

	@WrapOperation(method = {"addResource(Lnet/minecraft/world/item/ItemStack;)I", "add(ILnet/minecraft/world/item/ItemStack;)Z",
			"placeItemBackInInventory(Lnet/minecraft/world/item/ItemStack;ZLnet/minecraft/util/Prediction;)V"},
			at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/player/Inventory;getFreeSlot()I"))
	private int throughput$free(Inventory self, Operation<Integer> own, @Local(argsOnly = true) ItemStack stack) {
		int slot = Toolbar.waiting(self, stack);
		return slot >= 0 ? slot : Toolbar.free(self, stack, own.call(self));
	}

	@WrapOperation(method = "addAndPickItem", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/player/Inventory;getSuitableHotbarSlot()I"))
	private int throughput$pickNew(Inventory self, Operation<Integer> own, @Local(argsOnly = true) ItemStack stack) {
		return Toolbar.pick(self, stack, own.call(self));
	}

	@WrapOperation(method = "pickSlot", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/player/Inventory;getSuitableHotbarSlot()I"))
	private int throughput$pick(Inventory self, Operation<Integer> own, @Local(argsOnly = true) int from) {
		return Toolbar.pick(self, self.getItem(from), own.call(self));
	}
}
