package dev.throughput.test;

import java.util.List;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.creativetab.v1.FabricCreativeModeTab;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

/** The tabs of two other mods, one that sorts before ours and one after: more in all than fit on one page. Only for the test of the creative inventory. */
public final class OtherTabs implements ModInitializer {
	static final int BEFORE = 6;
	static final int AFTER = 4;

	@Override
	public void onInitialize() {
		String only = System.getProperty("throughput.test.only");

		// Not in the pictures of a real factory, which show what a player sees.
		if (only != null && System.getProperty("throughput.test.world") == null && List.of(only.split(",")).contains(CreativeClientTest.class.getSimpleName())) {
			for (int i = 0; i < BEFORE + AFTER; i++) {
				String mod = i < BEFORE ? "another" : "yet-another";
				Registry.register(BuiltInRegistries.CREATIVE_MODE_TAB, Identifier.fromNamespaceAndPath(mod, "tab_" + i), FabricCreativeModeTab.builder().title(Component.literal(mod + " " + i))
						.icon(() -> new ItemStack(Items.APPLE)).displayItems((parameters, output) -> {
							output.accept(Items.APPLE);
							output.accept(Items.BREAD);
						}).build());
			}
		}
	}
}
