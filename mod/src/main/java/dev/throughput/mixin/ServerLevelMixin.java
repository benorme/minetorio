package dev.throughput.mixin;

import dev.throughput.world.WorldSync;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The one place every change of a block in a loaded chunk passes, whoever makes it. */
@Mixin(ServerLevel.class)
abstract class ServerLevelMixin {
	@Inject(method = "updatePOIOnBlockStateChange", at = @At("HEAD"))
	private void throughput$changed(BlockPos pos, BlockState old, BlockState now, CallbackInfo ci) {
		WorldSync.changed((ServerLevel) (Object) this, pos, now);
	}
}
