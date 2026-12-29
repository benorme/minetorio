package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.client.Trains;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(Entity.class)
abstract class EntityMixin {
	/** What the world leaves of a step, and then the trains. */
	@ModifyReturnValue(method = "collide", at = @At("RETURN"))
	private Vec3 throughput$trains(Vec3 left) {
		return (Object) this instanceof LocalPlayer player ? Trains.stop(player, left) : left;
	}
}
