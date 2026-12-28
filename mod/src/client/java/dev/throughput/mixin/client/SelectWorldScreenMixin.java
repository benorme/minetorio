package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.SavesScreen;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.layouts.LayoutElement;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(SelectWorldScreen.class)
abstract class SelectWorldScreenMixin {
	/** Which kind of world it is to be comes before what else there is to say of it. */
	@WrapOperation(method = "lambda$createFooterButtons$1", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/screens/worldselection/CreateWorldScreen;openFresh(Lnet/minecraft/client/Minecraft;Ljava/lang/Runnable;)V"))
	private void throughput$kinds(Minecraft mc, Runnable back, Operation<Void> open) {
		mc.gui.setScreen(new KindScreen(back));
	}

	/** Beside the field to search in. */
	@WrapOperation(method = "init", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/layouts/LinearLayout;addChild(Lnet/minecraft/client/gui/layouts/LayoutElement;)Lnet/minecraft/client/gui/layouts/LayoutElement;"))
	private LayoutElement throughput$saves(LinearLayout row, LayoutElement child, Operation<LayoutElement> add) {
		LayoutElement added = add.call(row, child);

		if (child instanceof EditBox) {
			row.addChild(Button.builder(Component.translatable("throughput.saves.button"),
					b -> Minecraft.getInstance().gui.setScreen(new SavesScreen((Screen) (Object) this))).width(100).build());
		}

		return added;
	}
}
