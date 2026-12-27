package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.world.SimMenu;
import net.minecraft.client.core.registries.BuiltInClientRegistries;
import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.core.WritableRegistry;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Picks the screen for a machine. A new kind of screen is one more case here. */
public final class SimScreens {
	private SimScreens() {
	}

	public static void register() {
		MenuScreens.<SimMenu, SimScreen>register((WritableRegistry<MenuScreens.ScreenConstructor<?, ?>>) BuiltInClientRegistries.MENU_SCREEN,
				Throughput.MENU, SimScreens::create);
	}

	private static SimScreen create(SimMenu menu, Inventory inventory, Component title) {
		SimClient sim = ThroughputClient.sim();
		EntityDetail d = sim == null ? null : sim.detail(menu.entity);

		return switch (d == null ? -1 : d.entityClass()) {
		case Layout.CLASS_CHEST -> new ChestScreen(menu, inventory, title);
		case Layout.CLASS_CRAFTER -> new CrafterScreen(menu, inventory, title);
		default -> new MachineScreen(menu, inventory, title);
		};
	}
}
