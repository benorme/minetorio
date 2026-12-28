package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.client.render.UnderWater;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.state.level.LevelRenderState;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(LevelRenderer.class)
abstract class LevelRendererMixin {
	@Shadow
	@Final
	private LevelRenderState levelRenderState;

	/** Only for {@link UnderWater}. */
	@ModifyReturnValue(method = "shouldRenderSky", at = @At("RETURN"))
	private boolean throughput$sky(boolean is) {
		return is && !UnderWater.skyIsLeftOut(this.levelRenderState.cameraRenderState.fogType);
	}
}
