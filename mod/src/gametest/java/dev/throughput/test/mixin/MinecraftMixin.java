package dev.throughput.test.mixin;

import dev.throughput.test.HandsOff;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	@Inject(method = "createTitle", at = @At("HEAD"), cancellable = true)
	private void throughput$title(CallbackInfoReturnable<String> cir) {
		cir.setReturnValue(HandsOff.TITLE);
	}
}
