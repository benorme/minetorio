package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.world.Weather;
import dev.throughput.world.WorldSync;
import net.minecraft.core.BlockPos;
import net.minecraft.network.protocol.Packet;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.players.PlayerList;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ServerLevel.class)
abstract class ServerLevelMixin {
	/** The one place every change of a block in a loaded chunk passes, whoever makes it. */
	@Inject(method = "updatePOIOnBlockStateChange", at = @At("HEAD"))
	private void throughput$changed(BlockPos pos, BlockState old, BlockState now, CallbackInfo ci) {
		WorldSync.changed((ServerLevel) (Object) this, pos, old, now);
	}

	/** The weather is the whole server's, and our worlds must not each move it on. */
	@Inject(method = "advanceWeatherCycle", at = @At("HEAD"), cancellable = true)
	private void throughput$follow(CallbackInfo ci) {
		ServerLevel self = (ServerLevel) (Object) this;

		if (Weather.own(self.dimension())) {
			Weather.follow(self);
			ci.cancel();
		}
	}

	/** Everyone on the server is told when it starts or stops to rain in one world. In ours a trace of it would stay. */
	@WrapOperation(method = "advanceWeatherCycle", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/server/players/PlayerList;broadcastAll(Lnet/minecraft/network/protocol/Packet;)V"))
	private void throughput$tell(PlayerList players, Packet<?> packet, Operation<Void> all) {
		if (!Weather.tellOthers(players, packet)) {
			all.call(players, packet);
		}
	}
}
