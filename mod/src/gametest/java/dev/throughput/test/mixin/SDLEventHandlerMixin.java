package dev.throughput.test.mixin;

import com.mojang.blaze3d.platform.SDLEventHandler;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Real keys and the real mouse do nothing, as in the game tests of Fabric. What a test presses does not come this way. */
@Mixin(SDLEventHandler.class)
abstract class SDLEventHandlerMixin {
	@Inject(method = {"handleKeyEvent", "handleTextEditingEvent", "handleTextInputEvent", "handleMouseMotionEvent", "handleMouseButtonEvent", "handleMouseWheelEvent",
			"handleDropFileEvent", "handleDropBeginEvent", "handleDropCompleteEvent"}, at = @At("HEAD"), cancellable = true)
	private void throughput$handsOff(CallbackInfo ci) {
		ci.cancel();
	}
}
