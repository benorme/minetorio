package dev.throughput.mixin.client;

import dev.throughput.client.Carried;
import dev.throughput.client.Trains;
import dev.throughput.world.Reach;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.HitResult;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(LocalPlayer.class)
abstract class LocalPlayerMixin {
	/** Before their own step, which is to find the trains where they are when it ends. */
	@Inject(method = "aiStep", at = @At("HEAD"))
	private void throughput$trains(CallbackInfo info) {
		Carried.begin();
		Trains.tick((LocalPlayer) (Object) this);
	}

	/** After their own step and before the server is told where they are. */
	@Inject(method = "aiStep", at = @At("TAIL"))
	private void throughput$carried(CallbackInfo info) {
		Carried.tick((LocalPlayer) (Object) this);
		Trains.stepped((LocalPlayer) (Object) this);
	}

	/** What is under the crosshair: past the game's reach there are still machines. */
	@Inject(method = "raycastHitResult", at = @At("RETURN"), cancellable = true)
	private void throughput$machines(float partial, Entity eye, CallbackInfoReturnable<HitResult> info) {
		if (info.getReturnValue().getType() == HitResult.Type.MISS) {
			HitResult far = Reach.beyond((LocalPlayer) (Object) this, eye, partial);

			if (far != null) {
				info.setReturnValue(far);
			}
		}
	}
}
