package dev.throughput;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import java.util.Comparator;
import java.util.List;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.creativetab.v1.FabricCreativeModeTab;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;

/**
 * What the factory knows, in the creative inventory: first what can be placed, kind by
 * kind, then everything else. Without a factory the tab is empty, and the game hides it.
 */
public final class CreativeTab {
	private CreativeTab() {
	}

	static void register() {
		Registry.register(BuiltInRegistries.CREATIVE_MODE_TAB, Throughput.id("items"), FabricCreativeModeTab.builder().title(Component.translatable("itemGroup.throughput"))
				.icon(CreativeTab::icon).displayItems((parameters, output) -> fill(output)).build());
	}

	private static ItemStack icon() {
		ItemStack belt = new ItemStack(Throughput.ITEM);
		belt.set(Throughput.SIM_ITEM, "transport-belt");
		return belt;
	}

	private static void fill(CreativeModeTab.Output output) {
		SimHost host = SimHost.active();

		if (host != null) {
			Protos protos = host.protos();
			items(protos).forEach(i -> output.accept(Throughput.stack(protos, i, protos.baseQuality, 1)));
		}
	}

	/** All there are for a player, in that order. */
	public static List<Integer> items(Protos protos) {
		return IntStream.range(0, protos.items.size()).filter(i -> !placeholder(protos.items.get(i).name())).boxed().sorted(Comparator.comparingInt(i -> kind(protos, i))).toList();
	}

	/** Stand-ins for things a blueprint leaves open or a save no longer knows. */
	private static boolean placeholder(String name) {
		return name.startsWith("parameter-") || name.contains("-unknown");
	}

	/** What is alike stands together; what does nothing yet comes after it, and what cannot be placed last. */
	private static int kind(Protos protos, int item) {
		Protos.EntityProto p = protos.entity(protos.items.get(item).places());
		return p == null ? Integer.MAX_VALUE : p.entityClass() == Layout.CLASS_INERT ? Integer.MAX_VALUE - 1 : p.entityClass();
	}
}
