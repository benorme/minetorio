package dev.throughput.mixin.client;

import dev.throughput.world.WorldKind;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(CreateWorldScreen.class)
abstract class CreateWorldScreenMixin {
	@Shadow
	@Final
	private WorldCreationUiState uiState;

	/** Of the kind that was chosen Minecraft keeps only what it is made of, and with ore fields that is the same as without. */
	@Inject(method = "createNewWorld", at = @At("HEAD"))
	private void throughput$kind(CallbackInfoReturnable<Boolean> cir) {
		var kind = this.uiState.getWorldType().preset();
		WorldKind.next(kind != null && kind.is(WorldKind.FIELDS) ? WorldKind.of(WorldKind.Kind.FIELDS) : null);
	}
}
