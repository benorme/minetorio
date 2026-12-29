package dev.throughput;

import dev.throughput.mixin.CreativeModeTabAccessor;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.creativetab.v1.FabricCreativeModeTab;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * What the factory knows, in the creative inventory: a tab for each group of the original's. Which groups there are is known only
 * once a world is open, and tabs have to be there before: so there are more than are needed, and the game hides those with
 * nothing in them. How a tab is laid out and searched is the client's part.
 */
public final class CreativeTab {
	/** With other mods' tabs they stand on pages of ten. */
	public static final int MOST = 9;
	private static final List<CreativeModeTab> TABS = new ArrayList<>();

	private CreativeTab() {
	}

	static void register() {
		for (int i = 0; i < MOST; i++) {
			int place = i;
			// The plate is the one of the game's own search, as these are searched too.
			TABS.add(Registry.register(BuiltInRegistries.CREATIVE_MODE_TAB, Throughput.id("group_" + (i + 1)),
					FabricCreativeModeTab.builder().title(Component.translatable("itemGroup.throughput")).icon(() -> new ItemStack(Throughput.ITEM))
							.backgroundTexture(CreativeModeTab.createTextureLocation("item_search")).displayItems((parameters, output) -> fill(place, output)).build()));
		}
	}

	private static void fill(int place, CreativeModeTab.Output output) {
		Goods goods = Goods.now();

		if (place < goods.groups().size()) {
			Goods.Group group = goods.groups().get(place);
			CreativeModeTabAccessor tab = (CreativeModeTabAccessor) TABS.get(place);
			tab.throughput$setDisplayName(group.title());
			tab.throughput$setIcon(goods.one(group.sign(), 0));
			group.rows().forEach(r -> r.forEach(item -> output.accept(goods.one(item, 0))));
		}
	}

	/** The group on a tab; null for the game's own tabs, other mods' and those of ours that are empty. */
	public static Goods.@Nullable Group group(CreativeModeTab tab) {
		int place = TABS.indexOf(tab);
		List<Goods.Group> groups = Goods.now().groups();
		return place < 0 || place >= groups.size() ? null : groups.get(place);
	}

	/** Those with something in them, in their order. */
	public static List<CreativeModeTab> tabs() {
		return TABS.stream().filter(CreativeModeTab::hasAnyItems).toList();
	}
}
