package dev.throughput.mixin.client;

import dev.throughput.client.bar.Bar;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Setting and clearing the slot of the bar under the mouse, but not while somebody types. */
@Mixin(AbstractContainerScreen.class)
abstract class AbstractContainerScreenMixin {
	@Shadow
	protected abstract SlotWidget getHoveredSlot();

	@Inject(method = "keyPressed", at = @At("HEAD"), cancellable = true)
	private void throughput$key(KeyEvent event, CallbackInfoReturnable<Boolean> done) {
		if (!((Screen) (Object) this).isInputCaptured() && Bar.sets(k -> k.matches(event)) && Bar.keepUnderMouse(getHoveredSlot())) {
			done.setReturnValue(true);
		}
	}

	@Inject(method = "mouseClicked", at = @At("HEAD"), cancellable = true)
	private void throughput$button(MouseButtonEvent event, boolean twice, CallbackInfoReturnable<Boolean> done) {
		if (Bar.sets(k -> k.matchesMouse(event)) && Bar.keepUnderMouse(getHoveredSlot())) {
			done.setReturnValue(true);
		}
	}
}
