package dev.throughput.client.screen;

import dev.throughput.Throughput;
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
		Asking.register();
		MenuScreens.<SimMenu, SimScreen>register((WritableRegistry<MenuScreens.ScreenConstructor<?, ?>>) BuiltInClientRegistries.MENU_SCREEN,
				Throughput.MENU, SimScreens::create);
	}

	private static SimScreen create(SimMenu menu, Inventory inventory, Component title) {
		return switch (menu.entityClass) {
		case Layout.CLASS_CHEST -> new ChestScreen(menu, inventory, title);
		case Layout.CLASS_INSERTER -> new ArmScreen(menu, inventory, title);
		case Layout.CLASS_DRILL -> new DrillScreen(menu, inventory, title);
		case Layout.CLASS_TURRET -> new TurretScreen(menu, inventory, title);
		case Layout.CLASS_BELT -> new BeltScreen(menu, inventory, title);
		case Layout.CLASS_COLLECTOR -> new CollectorScreen(menu, inventory, title);
		case Layout.CLASS_POLE -> new PoleScreen(menu, inventory, title);
		case Layout.CLASS_CRAFTER -> new CrafterScreen(menu, inventory, title);
		case Layout.CLASS_DEVICE -> new DeviceScreen(menu, inventory, title);
		case Layout.CLASS_PIPE, Layout.CLASS_PUMP, Layout.CLASS_BOILER, Layout.CLASS_GENERATOR, Layout.CLASS_REACTOR -> new FluidScreen(menu, inventory, title);
		case Layout.CLASS_ROBOPORT -> new RoboportScreen(menu, inventory, title);
		case Layout.CLASS_RAIL_SIGNAL -> new SignalScreen(menu, inventory, title);
		case Layout.CLASS_TRAIN_STOP -> new StopScreen(menu, inventory, title);
		case Layout.CLASS_STOCK -> new TrainScreen(menu, inventory, title);
		case Layout.CLASS_BEACON -> new BeaconScreen(menu, inventory, title);
		default -> new MachineScreen(menu, inventory, title);
		};
	}
}
