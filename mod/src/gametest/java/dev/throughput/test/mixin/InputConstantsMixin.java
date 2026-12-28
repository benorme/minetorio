package dev.throughput.test.mixin;

import com.mojang.blaze3d.platform.InputConstants;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The pointer stays with whoever is moving it. */
@Mixin(InputConstants.class)
abstract class InputConstantsMixin {
	@Inject(method = {"grabMouse", "releaseMouse"}, at = @At("HEAD"), cancellable = true)
	private static void throughput$leaveThePointer(CallbackInfo ci) {
		ci.cancel();
	}
}
