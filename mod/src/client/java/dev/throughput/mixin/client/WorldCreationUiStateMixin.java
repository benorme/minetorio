package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.client.screen.LandScreen;
import net.minecraft.client.gui.screens.worldselection.PresetEditor;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import org.jspecify.annotations.Nullable;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** The game has a fixed list of the kinds of world that have settings. */
@Mixin(WorldCreationUiState.class)
abstract class WorldCreationUiStateMixin {
	@ModifyReturnValue(method = "getPresetEditor", at = @At("RETURN"))
	private @Nullable PresetEditor throughput$ours(@Nullable PresetEditor is) {
		return LandScreen.editor(((WorldCreationUiState) (Object) this).getWorldType(), is);
	}
}
