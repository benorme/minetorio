package dev.throughput.test.mixin;

import com.mojang.blaze3d.audio.Listener;
import org.lwjgl.openal.AL10;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Everything is played as in the game, for ears that hear nothing. The game itself never sets how well they hear. */
@Mixin(Listener.class)
abstract class ListenerMixin {
	@Inject(method = "reset", at = @At("TAIL"))
	private void throughput$silence(CallbackInfo ci) {
		AL10.alListenerf(AL10.AL_GAIN, 0);
	}
}
