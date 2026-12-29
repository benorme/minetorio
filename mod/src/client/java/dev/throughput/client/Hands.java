package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.screen.HandScreen;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.HandPayload;
import dev.throughput.sim.HandsPayload;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.screen.v1.ScreenEvents;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

/** What this player makes with their hands, as the server last told it. Client thread. */
public final class Hands {
	public static final KeyMapping OPEN = new KeyMapping("key.throughput.hands", InputConstants.KEY_H, Interaction.KEYS);
	private static HandsPayload now = new HandsPayload(0, List.of());

	private Hands() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(OPEN);
		ClientPlayNetworking.registerGlobalReceiver(HandsPayload.TYPE, (payload, context) -> now = payload);
		ClientTickEvents.END_CLIENT_TICK.register(mc -> {
			while (OPEN.consumeClick()) {
				open();
			}

			if (mc.level == null) {
				now = new HandsPayload(0, List.of());
			}
		});
		ScreenEvents.AFTER_INIT.register((mc, screen, width, height) -> HandScreen.Door.into(screen));
	}

	/** Opens the screen, or says why there is none. */
	public static void open() {
		Minecraft mc = Minecraft.getInstance();

		if (mc.player == null || mc.player.isSpectator()) {
			return;
		}

		if (ThroughputClient.any() == null) {
			mc.player.sendOverlayMessage(Component.literal("There is nothing to make here yet: /throughput says how to get machines"));
			return;
		}

		ask(HandPayload.LOOK, 0, 0);
		mc.gui.setScreen(new HandScreen(mc.player));
	}

	public static HandsPayload now() {
		return now;
	}

	public static void ask(int what, int which, int times) {
		ClientPlayNetworking.send(new HandPayload(what, which, times));
	}

	/** What the player carries that the factory knows, of the usual quality, by item: what {@code PlayerPurse.stock} finds. */
	public static Map<Integer, Integer> stock(Protos p, Inventory inventory) {
		Map<Integer, Integer> out = new HashMap<>();

		for (int i = 0; i < inventory.getContainerSize(); i++) {
			ItemStack stack = inventory.getItem(i);
			String name = Exchange.name(stack);
			int item = name == null || stack.has(Throughput.SIM_QUALITY) ? -1 : p.itemId(name);

			if (item >= 0) {
				out.merge(item, stack.getCount(), Integer::sum);
			}
		}

		return out;
	}
}
