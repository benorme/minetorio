package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.client.Trains;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(Player.class)
abstract class CrouchMixin {
	/** Somebody crouching stops where it goes down. On the roof of a train that is not everywhere. */
	@ModifyReturnValue(method = "canFallAtLeast", at = @At("RETURN"))
	private boolean throughput$roof(boolean falls, double dx, double dz, double drop) {
		return falls && !((Object) this instanceof LocalPlayer player && Trains.below(player, dx, dz, drop));
	}
}
