package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.Trains;
import net.minecraft.client.Camera;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(Camera.class)
abstract class CameraMixin {
	@Shadow
	private Entity entity;

	/** The eye of whoever rides on a train stays where it is on it. */
	@WrapOperation(method = "alignWithEntity", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Camera;setPosition(DDD)V"))
	private void throughput$ride(Camera camera, double x, double y, double z, Operation<Void> set, float partial) {
		Trains.look(this.entity, partial);
		Vec3 by = Trains.shift();
		set.call(camera, x + by.x, y + by.y, z + by.z);
	}
}
