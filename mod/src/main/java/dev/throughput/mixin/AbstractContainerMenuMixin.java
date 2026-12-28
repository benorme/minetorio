package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.bar.Toolbar;
import net.minecraft.core.NonNullList;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;

/** A click with Shift, too, fills the slot of the bar that waits for the thing, and leaves alone those that wait for another. */
@Mixin(AbstractContainerMenu.class)
abstract class AbstractContainerMenuMixin {
	@Shadow
	@Final
	public NonNullList<Slot> slots;

	/** While others' slots are passed by. */
	@Unique
	private boolean throughput$polite;

	@WrapMethod(method = "moveItemStackTo")
	private boolean throughput$move(ItemStack stack, int from, int to, boolean back, Operation<Boolean> own) {
		boolean rows = false;

		for (int i = from; i < to && !stack.isEmpty(); i++) {
			Slot slot = this.slots.get(i);
			Inventory bar = Toolbar.bar(slot);
			rows |= bar != null;

			if (bar != null && !slot.hasItem() && Toolbar.waiting(bar, stack) == slot.getContainerSlot() && slot.mayPlace(stack)) {
				slot.setByPlayer(stack.split(Math.min(stack.getCount(), slot.getMaxStackSize(stack))));
				slot.setChanged();
				return true;
			}
		}

		if (!rows) {
			return own.call(stack, from, to, back);
		}

		this.throughput$polite = true;

		try {
			if (own.call(stack, from, to, back)) {
				return true;
			}
		} finally {
			this.throughput$polite = false;
		}

		return own.call(stack, from, to, back);
	}

	@WrapOperation(method = "moveItemStackTo", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/inventory/Slot;mayPlace(Lnet/minecraft/world/item/ItemStack;)Z"))
	private boolean throughput$pass(Slot slot, ItemStack stack, Operation<Boolean> own) {
		Inventory bar = this.throughput$polite ? Toolbar.bar(slot) : null;
		return (bar == null || !Toolbar.waitsForOther(bar, slot.getContainerSlot(), stack)) && own.call(slot, stack);
	}
}
