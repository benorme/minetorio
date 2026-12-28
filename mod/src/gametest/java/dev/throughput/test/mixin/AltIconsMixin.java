package dev.throughput.test.mixin;

import dev.throughput.client.render.AltIcons;
import dev.throughput.test.PassTimer;
import net.minecraft.client.renderer.state.level.CameraRenderState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(AltIcons.class)
abstract class AltIconsMixin {
	@Inject(method = "draw(Lnet/minecraft/client/renderer/state/level/CameraRenderState;)V", at = @At("HEAD"))
	private void throughput$before(CallbackInfo info) {
		if (PassTimer.marks != null) {
			PassTimer.marks.before();
		}
	}

	@Inject(method = "draw(Lnet/minecraft/client/renderer/state/level/CameraRenderState;)V", at = @At("RETURN"))
	private void throughput$after(CallbackInfo info) {
		if (PassTimer.marks != null) {
			PassTimer.marks.after();
		}
	}
}
