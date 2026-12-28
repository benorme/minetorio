package dev.throughput.client.bar;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.Interaction;
import dev.throughput.client.map.Buttons;
import dev.throughput.client.map.FreeMouse;
import java.util.Arrays;
import java.util.Locale;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * What the game's toolbar gains: rows, and slots kept for a thing. The server does it
 * ({@link Toolbar}); this asks, and draws over the game's own bar. Client thread.
 */
@SuppressWarnings("UnstableApiUsage")
public final class Bar {
	/** The game has this key too, but only together with a number and only in creative: so ours counts when it is let go. */
	public static final KeyMapping ROW = new KeyMapping("key.throughput.toolbar_row", InputConstants.KEY_X, Interaction.ROTATE.getCategory());
	public static final KeyMapping KEEP = new KeyMapping("key.throughput.toolbar_keep", InputConstants.KEY_K, Interaction.ROTATE.getCategory());
	/** Half the game's bar, and from one of its slots to the next. */
	private static final int HALF = 91;
	private static final int STEP = 20;
	/** Over the picture of a thing that has run out. */
	private static final int PALE = 0xA0303030;
	private static final int KEPT = 0xFFC8C8C8;

	private static int presses;
	private static boolean number;
	/** How much of what a kept slot is for the player carries; -1 where none is kept. */
	private static final int[] carried = new int[Rows.WIDE];
	private static final ItemStack[] missing = new ItemStack[Rows.WIDE];

	private Bar() {
	}

	public static void register() {
		KeyMappingHelper.registerKeyMapping(ROW);
		KeyMappingHelper.registerKeyMapping(KEEP);
		ClientTickEvents.END_CLIENT_TICK.register(Bar::tick);
		HudElementRegistry.attachElementAfter(VanillaHudElements.HOTBAR, Throughput.id("toolbar"), (g, delta) -> draw(g));
	}

	private static Rows rows(LocalPlayer player) {
		return player.getAttachedOrElse(Rows.TYPE, Rows.NONE);
	}

	private static void tick(Minecraft mc) {
		LocalPlayer player = mc.player;

		if (player == null || player.isSpectator()) {
			presses = 0;
			Arrays.fill(carried, -1);
			return;
		}

		while (ROW.consumeClick()) {
			presses++;
		}

		number |= Arrays.stream(mc.options.keyHotbarSlots).anyMatch(KeyMapping::isDown);

		if (!ROW.isDown()) {
			if (presses > 0 && !number) {
				ask(mc.hasShiftDown() ? -presses : presses, -1);
			}

			presses = 0;
			number = false;
		}

		while (KEEP.consumeClick()) {
			ask(0, player.getInventory().getSelectedSlot());
		}

		count(player);
	}

	private static void ask(int turn, int slot) {
		if (ClientPlayNetworking.canSend(Toolbar.Ask.TYPE)) {
			ClientPlayNetworking.send(new Toolbar.Ask(turn, slot));
		}
	}

	private static void count(LocalPlayer player) {
		Rows rows = rows(player);

		for (int s = 0; s < Rows.WIDE; s++) {
			Rows.Place p = rows.kept(s);
			carried[s] = p == null ? -1 : 0;
			missing[s] = p == null ? ItemStack.EMPTY : p.thing().create();

			for (int i = 0; p != null && i < player.getInventory().getNonEquipmentItems().size(); i++) {
				ItemStack there = player.getInventory().getItem(i);
				carried[s] += !there.isEmpty() && p.takes(there) ? there.getCount() : 0;
			}
		}
	}

	/** What to write on a stack in the bar instead of its own number, or null for that. */
	public static @Nullable String number(ItemStack stack) {
		LocalPlayer player = Minecraft.getInstance().player;

		for (int s = 0; player != null && s < Rows.WIDE; s++) {
			if (player.getInventory().getItem(s) == stack) {
				Rows.Place p = carried[s] < 0 ? null : rows(player).kept(s);
				return p == null || !p.takes(stack) || carried[s] <= 1 ? null : brief(carried[s]);
			}
		}

		return null;
	}

	/** Three signs at most, as wide as a slot. */
	static String brief(int n) {
		return n < 1000 ? Integer.toString(n) : n < 10_000 ? String.format(Locale.ROOT, "%.1fk", Math.floor(n / 100.0) / 10) : n / 1000 + "k";
	}

	private static void draw(GuiGraphicsExtractor g) {
		Minecraft mc = Minecraft.getInstance();
		LocalPlayer player = mc.player;

		if (player == null || player.isSpectator()) {
			return;
		}

		int left = g.guiWidth() / 2 - HALF;
		int top = g.guiHeight() - 19;

		for (int s = 0; s < Rows.WIDE; s++) {
			if (carried[s] < 0) {
				continue;
			}

			int x = left + 3 + s * STEP;

			if (player.getInventory().getItem(s).isEmpty()) {
				g.fakeItem(missing[s], x, top);
				g.fill(x, top, x + 16, top + 16, PALE);
				g.text(mc.font, "0", x + 17 - mc.font.width("0"), top + 9, 0xFFB0B0B0, true);
			}

			g.fill(x, top + 17, x + 16, top + 18, KEPT);
		}

		boolean leftHanded = player.getMainArm() == HumanoidArm.LEFT;
		boolean offhand = !player.getOffhandItem().isEmpty();
		String row = Integer.toString(rows(player).now() + 1);
		g.text(mc.font, row, left - 5 - (offhand && !leftHanded ? 29 : 0) - mc.font.width(row), top + 4, 0xFFFFFFFF, true);
		Buttons.TOOLS.draw(g, tools(g.guiWidth(), offhand && leftHanded), g.guiHeight() - 21);
	}

	/** Where the buttons end that stand to the right of the bar. */
	private static int tools(int width, boolean offhand) {
		return width / 2 + HALF + 8 + (offhand ? 29 : 0) + Buttons.TOOLS.width();
	}

	/** Left takes a slot in hand, the middle button keeps it, as it does in the original. */
	public static boolean click(Minecraft mc, double x, double y, int button) {
		LocalPlayer player = mc.player;
		int width = mc.getWindow().getGuiScaledWidth();
		int height = mc.getWindow().getGuiScaledHeight();

		if (player == null || player.isSpectator()) {
			return false;
		}

		int slot = (int) Math.floor((x - (width / 2.0 - HALF + 1)) / STEP);

		if (y >= height - 22 && slot >= 0 && slot < Rows.WIDE) {
			if (button == InputConstants.MOUSE_BUTTON_MIDDLE) {
				ask(0, slot);
			} else if (button == InputConstants.MOUSE_BUTTON_LEFT) {
				player.getInventory().setSelectedSlot(slot);
			}

			return true;
		}

		return Buttons.TOOLS.click(mc, x, y, tools(width, !player.getOffhandItem().isEmpty() && player.getMainArm() == HumanoidArm.LEFT), height - 21);
	}
}
