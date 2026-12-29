package dev.throughput.test.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.test.SheetClientTest;
import net.minecraft.client.renderer.texture.TextureAtlas;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** A graphics chip that takes no larger sheet than a test says. */
@Mixin(TextureAtlas.class)
abstract class TextureAtlasMixin {
	@ModifyReturnValue(method = "maxSupportedTextureSize", at = @At("RETURN"))
	private int throughput$largest(int size) {
		return Math.min(size, SheetClientTest.largest);
	}
}
