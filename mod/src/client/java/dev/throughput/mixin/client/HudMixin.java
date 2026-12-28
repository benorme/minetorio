package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.bar.Bar;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.Hud;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(Hud.class)
abstract class HudMixin {
	/** A slot of the factory's, or one the player has set, says how much of it one carries in all. */
	@WrapOperation(method = "extractSlot", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/GuiGraphicsExtractor;itemDecorations(Lnet/minecraft/client/gui/Font;Lnet/minecraft/world/item/ItemStack;II)V"))
	private void throughput$inAll(GuiGraphicsExtractor g, Font font, ItemStack stack, int x, int y, Operation<Void> own) {
		String number = Bar.number(stack);

		if (number == null) {
			own.call(g, font, stack, x, y);
		} else {
			g.itemDecorations(font, stack, x, y, number);
		}
	}
}
