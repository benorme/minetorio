package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import dev.throughput.client.render.SheetSize;
import java.util.List;
import net.minecraft.client.renderer.texture.SpriteContents;
import net.minecraft.client.renderer.texture.SpriteLoader;
import net.minecraft.client.renderer.texture.Stitcher;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** Once for each sheet of pictures, when they are loaded. */
@Mixin(SpriteLoader.class)
abstract class SpriteLoaderMixin {
	@WrapOperation(method = "stitch", at = @At(value = "NEW", target = "(IIII)Lnet/minecraft/client/renderer/texture/Stitcher;"))
	private Stitcher<SpriteContents> throughput$fits(int width, int height, int halvings, int smoothing, Operation<Stitcher<SpriteContents>> make, @Local(argsOnly = true) List<SpriteContents> pictures) {
		return make.call(width, height, halvings, SheetSize.smoothing(pictures, width, height, halvings, smoothing));
	}
}
