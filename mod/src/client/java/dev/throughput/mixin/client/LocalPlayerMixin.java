package dev.throughput.mixin.client;

import dev.throughput.client.Carried;
import net.minecraft.client.player.LocalPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(LocalPlayer.class)
abstract class LocalPlayerMixin {
	/** After their own step and before the server is told where they are. */
	@Inject(method = "aiStep", at = @At("TAIL"))
	private void throughput$carried(CallbackInfo info) {
		Carried.tick((LocalPlayer) (Object) this);
	}
}
