package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import dev.throughput.client.map.SmallMap;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.toasts.ToastManager;
import org.spongepowered.asm.mixin.Mixin;

@Mixin(ToastManager.class)
abstract class ToastManagerMixin {
	/** The game's notices come in below the small map and not over it. */
	@WrapMethod(method = "extractRenderState")
	private void throughput$below(GuiGraphicsExtractor g, Operation<Void> own) {
		g.pose().pushMatrix();
		g.pose().translate(0, SmallMap.foot());
		own.call(g);
		g.pose().popMatrix();
	}
}
