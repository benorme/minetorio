package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.Carried;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.LivingEntity;
import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(LivingEntity.class)
abstract class LivingEntityMixin {
	/** Whoever is carried does not walk: for legs and body they began the tick where that would have left them. */
	@WrapOperation(method = {"tick", "calculateEntityAnimation"}, at = @At(value = "FIELD", target = "Lnet/minecraft/world/entity/LivingEntity;xo:D", opcode = Opcodes.GETFIELD))
	private double throughput$east(LivingEntity entity, Operation<Double> read) {
		return entity instanceof LocalPlayer ? read.call(entity) + Carried.east() : read.call(entity);
	}

	@WrapOperation(method = {"tick", "calculateEntityAnimation"}, at = @At(value = "FIELD", target = "Lnet/minecraft/world/entity/LivingEntity;zo:D", opcode = Opcodes.GETFIELD))
	private double throughput$south(LivingEntity entity, Operation<Double> read) {
		return entity instanceof LocalPlayer ? read.call(entity) + Carried.south() : read.call(entity);
	}
}
