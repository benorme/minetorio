package dev.throughput.mixin.client;

import dev.throughput.client.map.BigMap;
import dev.throughput.client.render.AltIcons;
import dev.throughput.client.render.PlanMesh;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.state.GameRenderState;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(GameRenderer.class)
abstract class GameRendererMixin {
	@Shadow
	@Final
	private GameRenderState gameRenderState;

	/** The big map covers all of the window, so the world behind it need not be drawn. */
	@ModifyVariable(method = "extract", at = @At("HEAD"), argsOnly = true)
	private boolean throughput$covered(boolean level) {
		return level && !BigMap.shown();
	}

	/**
	 * The world is finished, whoever has drawn it, a shader pack included, and its depth
	 * is still there: the hand, which comes next, begins by clearing it. Hiding the
	 * interface leaves the marks, as they have a key of their own.
	 */
	@Inject(method = "renderLevel", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/renderer/GameRenderer;render3dHud(Lnet/minecraft/client/renderer/state/level/CameraRenderState;Lnet/minecraft/client/renderer/state/level/PlayerRenderState;Lnet/minecraft/client/renderer/state/OptionsRenderState;Z)V"))
	private void throughput$marks(CallbackInfo info) {
		PlanMesh.INSTANCE.draw(this.gameRenderState.levelRenderState.cameraRenderState);
		AltIcons.INSTANCE.draw(this.gameRenderState.levelRenderState.cameraRenderState);
	}
}
