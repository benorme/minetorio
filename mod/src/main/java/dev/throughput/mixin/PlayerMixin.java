package dev.throughput.mixin;

import dev.throughput.world.Reach;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Player.class)
abstract class PlayerMixin {
	/** What the server asks before a block is used, broken or picked. */
	@Inject(method = "isWithinBlockInteractionRange", at = @At("RETURN"), cancellable = true)
	private void throughput$machines(BlockPos pos, double more, CallbackInfoReturnable<Boolean> info) {
		if (!info.getReturnValueZ() && Reach.machine((Player) (Object) this, pos, more)) {
			info.setReturnValue(true);
		}
	}
}
