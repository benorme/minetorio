package dev.throughput.test.mixin;

import com.mojang.blaze3d.platform.Window;
import dev.throughput.test.HandsOff;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(Window.class)
abstract class WindowMixin {
	@Redirect(method = "show", at = @At(value = "INVOKE", target = "Lorg/lwjgl/sdl/SDLVideo;SDL_ShowWindow(J)Z"))
	private boolean throughput$show(long window) {
		return HandsOff.show(window);
	}
}
