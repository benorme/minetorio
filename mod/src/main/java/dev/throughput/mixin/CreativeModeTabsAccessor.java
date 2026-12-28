package dev.throughput.mixin;

import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTabs;
import org.jspecify.annotations.Nullable;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** The tabs of the creative inventory are filled once; without this the game would not look again when a factory opens. */
@Mixin(CreativeModeTabs.class)
public interface CreativeModeTabsAccessor {
	@Accessor("CACHED_PARAMETERS")
	static void throughput$setFilledFor(CreativeModeTab.@Nullable ItemDisplayParameters parameters) {
		throw new AssertionError();
	}
}
