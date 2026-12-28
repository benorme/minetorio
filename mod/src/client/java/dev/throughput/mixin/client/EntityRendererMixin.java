package dev.throughput.mixin.client;

import dev.throughput.client.Trains;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.state.EntityRenderState;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(EntityRenderer.class)
abstract class EntityRendererMixin {
	/** Seen from outside, whoever rides on a train goes along with it as their eye does. */
	@Inject(method = "extractRenderState", at = @At("TAIL"))
	private void throughput$ride(Entity entity, EntityRenderState state, float partial, CallbackInfo info) {
		if (entity instanceof LocalPlayer) {
			Vec3 by = Trains.shift();
			state.x += by.x;
			state.y += by.y;
			state.z += by.z;
		}
	}
}
