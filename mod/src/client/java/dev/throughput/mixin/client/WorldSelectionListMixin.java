package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.screen.KindScreen;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(WorldSelectionList.class)
abstract class WorldSelectionListMixin {
	/** Where there is no world yet, Minecraft goes on to making one by itself. */
	@WrapOperation(method = "handleNewLevels", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/screens/worldselection/CreateWorldScreen;openFresh(Lnet/minecraft/client/Minecraft;Ljava/lang/Runnable;)V"))
	private void throughput$kinds(Minecraft mc, Runnable back, Operation<Void> open) {
		mc.gui.setScreen(new KindScreen(back));
	}

	/** Room for the kind of world before what Minecraft says of it. */
	@ModifyReturnValue(method = "getRowWidth", at = @At("RETURN"))
	private int throughput$wider(int is) {
		return Math.max(is, Math.min(((WorldSelectionList) (Object) this).getWidth() - 40, 380));
	}
}
