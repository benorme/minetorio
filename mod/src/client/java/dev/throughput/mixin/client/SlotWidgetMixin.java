package dev.throughput.mixin.client;

import dev.throughput.client.bar.Bar;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.world.inventory.Slot;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(SlotWidget.class)
abstract class SlotWidgetMixin {
	@Shadow
	@Final
	private Slot slot;

	/** In every inventory the bar's slots show what they are for, as they do in play. */
	@Inject(method = "extractWidgetRenderState", at = @At("RETURN"))
	private void throughput$isFor(GuiGraphicsExtractor g, CallbackInfo ci) {
		AbstractWidget self = (AbstractWidget) (Object) this;
		Bar.drawIn(g, this.slot, self.getX() + (self.getWidth() - 16) / 2, self.getY() + (self.getHeight() - 16) / 2);
	}
}
