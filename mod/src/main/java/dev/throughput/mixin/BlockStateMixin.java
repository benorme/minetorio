package dev.throughput.mixin;

import dev.throughput.world.Dig;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.state.BlockBehaviour;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(BlockBehaviour.BlockStateBase.class)
abstract class BlockStateMixin {
	/** Where ore lies on the ground one digs the ore, and that takes as long whatever block the ground is. Asked only for the block a player digs at. */
	@Inject(method = "getDestroyProgress", at = @At("HEAD"), cancellable = true)
	private void throughput$ore(Player player, BlockGetter level, BlockPos pos, CallbackInfoReturnable<Float> cir) {
		float ore = Dig.progress(player, pos);

		if (ore >= 0) {
			cir.setReturnValue(ore);
		}
	}
}
