package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.v2.WrapWithCondition;
import dev.throughput.client.Placing;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	/** The second of the two is that of the button held down. */
	@WrapWithCondition(method = "handleKeybinds", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Minecraft;startUseItem()V", ordinal = 1))
	private boolean throughput$repeat(Minecraft mc) {
		return Placing.mayRepeat(mc);
	}
}
