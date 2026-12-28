package dev.throughput.mixin;

import net.minecraft.network.chat.Component;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.gen.Accessor;

/** What our tabs are called and show depends on the world one is in. */
@Mixin(CreativeModeTab.class)
public interface CreativeModeTabAccessor {
	@Mutable
	@Accessor("displayName")
	void throughput$setDisplayName(Component name);

	@Accessor("iconItemStack")
	void throughput$setIcon(ItemStack icon);
}
