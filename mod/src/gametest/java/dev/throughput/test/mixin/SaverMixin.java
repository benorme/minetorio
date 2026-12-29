package dev.throughput.test.mixin;

import dev.throughput.test.Kept;
import java.util.List;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Lets a test kill the game in the middle of a save: when all is written beside the save before, and nothing has taken its place yet. */
@Mixin(targets = "dev.throughput.sim.Saver")
public class SaverMixin {
	@Inject(method = "replace", at = @At(value = "INVOKE", target = "Ljava/nio/file/Files;move(Ljava/nio/file/Path;Ljava/nio/file/Path;[Ljava/nio/file/CopyOption;)Ljava/nio/file/Path;"))
	private static void throughput$tear(List<?> files, CallbackInfo ci) {
		Kept.written();
	}
}
