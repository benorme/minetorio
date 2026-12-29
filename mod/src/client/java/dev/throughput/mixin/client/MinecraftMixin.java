package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.v2.WrapWithCondition;
import dev.throughput.client.CopySettings;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.PlanHand;
import dev.throughput.client.TakeAway;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	/** The second of the two is that of the button held down. */
	@WrapWithCondition(method = "handleKeybinds", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;startUseItem()V", ordinal = 1))
	private boolean throughput$repeat(Minecraft mc) {
		return Placing.mayRepeat(mc);
	}

	/** With settings in hand the left button gives them; nothing is dug meanwhile, nor until that button has been let go of. */
	@ModifyArg(method = "handleKeybinds", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;continueAttack(Z)V"))
	private boolean throughput$dig(boolean down) {
		return down && !CopySettings.attacking();
	}

	/** A carriage has no block to break, nor has what is only planned; and laying track ends with this key. */
	@Inject(method = "startAttack", at = @At("HEAD"), cancellable = true)
	private void throughput$take(CallbackInfoReturnable<Boolean> info) {
		if (Placing.end() || PlanHand.take((Minecraft) (Object) this) || TakeAway.begin((Minecraft) (Object) this)) {
			info.setReturnValue(false);
		}
	}

	@Inject(method = "continueAttack", at = @At("HEAD"), cancellable = true)
	private void throughput$taking(boolean down, CallbackInfo info) {
		if (Placing.ending(down) || PlanHand.taking((Minecraft) (Object) this, down) || TakeAway.go((Minecraft) (Object) this, down)) {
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
