package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.v2.WrapWithCondition;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.TakeAway;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	/** The second of the two is that of the button held down. */
	@WrapWithCondition(method = "handleKeybinds", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;startUseItem()V", ordinal = 1))
	private boolean throughput$repeat(Minecraft mc) {
		return Placing.mayRepeat(mc);
	}

	/** A carriage has no block to break. */
	@Inject(method = "startAttack", at = @At("HEAD"), cancellable = true)
	private void throughput$take(CallbackInfoReturnable<Boolean> info) {
		if (TakeAway.begin((Minecraft) (Object) this)) {
			info.setReturnValue(false);
		}
	}

	@Inject(method = "continueAttack", at = @At("HEAD"), cancellable = true)
	private void throughput$taking(boolean down, CallbackInfo info) {
		if (TakeAway.go((Minecraft) (Object) this, down)) {
			info.cancel();
		}
	}

	@Inject(method = "pickBlockOrEntity", at = @At("HEAD"), cancellable = true)
	private void throughput$pick(CallbackInfo info) {
		if (Interaction.pick((Minecraft) (Object) this)) {
			info.cancel();
		}
	}
}
