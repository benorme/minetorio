package dev.throughput.test.mixin;

import com.mojang.renderpearl.api.device.GpuSurface;
import com.mojang.renderpearl.api.device.SurfaceException;
import dev.throughput.test.HandsOff;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	@Inject(method = "createTitle", at = @At("HEAD"), cancellable = true)
	private void throughput$title(CallbackInfoReturnable<String> cir) {
		cir.setReturnValue(HandsOff.TITLE);
	}

	/**
	 * A window behind others gets a picture of the screen's only as often as that shows one,
	 * whatever the options say. Without one the game draws all the same and only leaves out the last copy.
	 */
	@Redirect(method = "renderFrame", at = @At(value = "INVOKE", target = "Lcom/mojang/renderpearl/api/device/GpuSurface;acquireNextTexture()V"))
	private void throughput$unshown(GpuSurface surface) throws SurfaceException {
		if (!HandsOff.unshown) {
			surface.acquireNextTexture();
		}
	}
}
