package dev.throughput.test.mixin;

import com.mojang.blaze3d.systems.RenderSystem;
import dev.throughput.test.HandsOff;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(RenderSystem.class)
abstract class RenderSystemMixin {
	@Inject(method = "initBackendSystem", at = @At("HEAD"))
	private static void throughput$hints(CallbackInfoReturnable<?> cir) {
		HandsOff.hints();
	}
}
