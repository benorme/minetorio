package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.CreativeTab;
import dev.throughput.client.screen.Shelf;
import java.util.List;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.CreativeModeTab;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Our tabs in the game's own screen: rows by kind, the search of the original, which needs no tab of its own, and the qualities. The game's tabs stay as they are. */
@Mixin(CreativeModeInventoryScreen.class)
abstract class CreativeModeInventoryScreenMixin extends AbstractContainerScreen<CreativeModeInventoryScreen.ItemPickerMenu> {
	@Shadow
	private static CreativeModeTab selectedTab;
	@Shadow
	private EditBox searchBox;
	@Shadow
	private float scrollOffs;
	@Shadow
	private boolean ignoreTextInput;
	@Shadow
	private boolean hasClickedOutside;
	@Unique
	private List<AbstractButton> throughput$grades = List.of();

	private CreativeModeInventoryScreenMixin(CreativeModeInventoryScreen.ItemPickerMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Shadow
	private void refreshSearchResults() {
	}

	@Unique
	private static boolean throughput$ours() {
		return CreativeTab.group(selectedTab) != null;
	}

	/** Before the tab is shown that was open the last time. */
	@Inject(method = "init", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/gui/screens/inventory/CreativeModeInventoryScreen;selectTab(Lnet/minecraft/world/item/CreativeModeTab;)V"))
	private void throughput$init(CallbackInfo ci) {
		this.throughput$grades = Shelf.grades(this.leftPos - 20, this.topPos + 17, this::throughput$fill);
		this.throughput$grades.forEach(this::addRenderableWidget);
		this.searchBox.setResponder(typed -> {
			if (throughput$ours()) {
				this.scrollOffs = 0;
				throughput$fill();
			} else if (selectedTab.getType() == CreativeModeTab.Type.SEARCH) {
				refreshSearchResults();
			}
		});
	}

	@Unique
	private void throughput$fill() {
		this.menu.items.clear();
		this.menu.items.addAll(Shelf.of(selectedTab, this.searchBox.getValue()));
		this.menu.scrollTo(this.scrollOffs);
	}

	@Inject(method = "showTab", at = @At("TAIL"))
	private void throughput$show(CreativeModeTab tab, CallbackInfo ci) {
		boolean ours = throughput$ours();
		this.throughput$grades.forEach(b -> b.setVisible(ours));
		this.searchBox.setHint(ours ? Component.translatable("screen.throughput.toolbar.search").withStyle(EditBox.SEARCH_HINT_STYLE) : Component.empty());

		if (ours) {
			this.searchBox.setVisible(true);

			// Out of the game's own search one would go on typing.
			if (getFocused() == this.searchBox) {
				setFocused(null);
			}

			throughput$fill();
		}
	}

	/** The game has filled its tabs anew while one looks. */
	@Inject(method = "refreshCurrentTabContents", at = @At("TAIL"))
	private void throughput$refresh(CallbackInfo ci) {
		if (throughput$ours()) {
			throughput$fill();
		}
	}

	/** While one types into the field, keys mean here what they mean in the game's own search. */
	@ModifyExpressionValue(method = {"charTyped", "preeditUpdated", "keyPressed"}, at = @At(value = "INVOKE", target = "Lnet/minecraft/world/item/CreativeModeTab;getType()Lnet/minecraft/world/item/CreativeModeTab$Type;"))
	private CreativeModeTab.Type throughput$typing(CreativeModeTab.Type type) {
		return throughput$ours() && this.searchBox.isFocused() ? CreativeModeTab.Type.SEARCH : type;
	}

	/** The game's key for its search leads to ours in our tabs, and so does the original's. */
	@Inject(method = "keyPressed", at = @At("HEAD"), cancellable = true)
	private void throughput$search(KeyEvent event, CallbackInfoReturnable<Boolean> done) {
		boolean find = event.key() == InputConstants.KEY_F && event.hasControlDownWithQuirk();

		if (throughput$ours() && !this.searchBox.isFocused() && (find || this.minecraft.options.keyChat.matches(event))) {
			this.ignoreTextInput = true;
			setFocused(this.searchBox);
			done.setReturnValue(true);
		}
	}

	@ModifyExpressionValue(method = "extractLabels", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/item/CreativeModeTab;getDisplayName()Lnet/minecraft/network/chat/Component;"))
	private Component throughput$title(Component name) {
		return throughput$ours() ? Shelf.title(this.font, name) : name;
	}

	/** The buttons stand beside the plate: what one holds is not thrown away there. The screen asks its own note of it later. */
	@ModifyReturnValue(method = "hasClickedOutside", at = @At("RETURN"))
	private boolean throughput$outside(boolean outside, double x, double y) {
		return this.hasClickedOutside = outside && this.throughput$grades.stream().noneMatch(b -> b.isMouseOver(x, y));
	}

	/** In the game's search every click leads back into the field. Here one takes things with the number keys too, and types only when one means to. */
	@ModifyExpressionValue(method = "mouseReleased", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/gui/components/EditBox;isVisible()Z"))
	private boolean throughput$back(boolean visible, MouseButtonEvent event) {
		if (!visible || !throughput$ours() || this.searchBox.isMouseOver(event.x(), event.y())) {
			return visible;
		}

		if (getFocused() == this.searchBox) {
			setFocused(null);
		}

		return false;
	}
}
