package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.world.Carriage;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.world.entity.Entity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(ServerGamePacketListenerImpl.class)
abstract class FloatingMixin {
	/** A server sends away whoever hangs in the air for four seconds. Whoever stands on a train does not. */
	@ModifyReturnValue(method = "noBlocksAround", at = @At("RETURN"))
	private boolean throughput$train(boolean none, Entity entity) {
		return none && !Carriage.overTrack(entity);
	}
}
