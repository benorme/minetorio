package dev.throughput.client.bar;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.Interaction;
import dev.throughput.client.screen.RowsScreen;
import dev.throughput.mixin.client.KeyMappingAccessor;
import dev.throughput.mixin.client.SlotWrapperAccessor;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElement;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.AttackIndicatorStatus;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import org.jspecify.annotations.Nullable;

/**
 * What the game's toolbar gains: rows, and slots that remember what they are for. The server does it ({@link Toolbar}); this
 * asks, and draws over the game's own bar. Client thread.
 */
public final class Bar {
	/** The game has this key too, but only together with a number and only in Creative: so ours counts when it is let go. */
	public static final KeyMapping OTHER = new KeyMapping("key.throughput.toolbar_other", InputConstants.KEY_X, Interaction.ROTATE.getCategory());
	public static final KeyMapping CHOOSE = new KeyMapping("key.throughput.toolbar_choose", InputConstants.KEY_Z, Interaction.ROTATE.getCategory());
	public static final KeyMapping KEEP = new KeyMapping("key.throughput.toolbar_keep", InputConstants.KEY_K, Interaction.ROTATE.getCategory());
	public static final KeyMapping ALL = new KeyMapping("key.throughput.toolbar_rows", InputConstants.KEY_B, Interaction.ROTATE.getCategory());

	private static final Identifier SPRITE = Identifier.withDefaultNamespace("hud/hotbar");
	/** Half the game's bar, and from one of its slots to the next. */
	private static final int HALF = 91;
	private static final int STEP = 20;
	/** How far everything over the bar moves up for a second row: its height, and room for the frame of the slot in hand. */
	private static final int LIFT = 23;
	/** Over the picture of a thing of which there is none, in the colour of the ground under it. */
	private static final int PALE = 0x98242424;
	private static final int PALE_MENU = 0xA08B8B8B;
	private static final int MARK = 0xFFFFFFFF;
	private static final int MARK_SHADE = 0xFF303030;

	private static int presses;
	private static boolean number;
	private static final int[] none = new int[Rows.WIDE];
	/** How much the player carries of what is in the slots, or of what they are for; -1 where the game's own number is right. */
	private static int[] carried = none;
	private static int[] above = none;

	private Bar() {
	}

	public static void register() {
		List.of(OTHER, CHOOSE, KEEP, ALL).forEach(KeyMappingHelper::registerKeyMapping);
		// Before the game looks at the numbers.
		ClientTickEvents.START_CLIENT_TICK.register(Bar::keys);
		ClientTickEvents.END_CLIENT_TICK.register(Bar::count);
		HudElementRegistry.attachElementAfter(VanillaHudElements.HOTBAR, Throughput.id("toolbar"), Bar::draw);

		for (Identifier over : List.of(VanillaHudElements.ARMOR_BAR, VanillaHudElements.HEALTH_BAR, VanillaHudElements.FOOD_BAR, VanillaHudElements.AIR_BAR,
				VanillaHudElements.MOUNT_HEALTH, VanillaHudElements.INFO_BAR, VanillaHudElements.EXPERIENCE_LEVEL, VanillaHudElements.INFO_BAR_FOREGROUND,
				VanillaHudElements.HELD_ITEM_TOOLTIP, VanillaHudElements.OVERLAY_MESSAGE, VanillaHudElements.CHAT)) {
			HudElementRegistry.replaceElement(over, own -> new HudElement() {
				@Override
				public void update(DeltaTracker delta) {
					own.update(delta);
				}

				@Override
				public void extractRenderState(GuiGraphicsExtractor g) {
					int lift = lift();

					if (lift == 0) {
						own.extractRenderState(g);
						return;
					}

					g.pose().pushMatrix();
					g.pose().translate(0, -lift);
					own.extractRenderState(g);
					g.pose().popMatrix();
				}
			});
		}
	}

	/** The rows of the player at this computer. */
	public static Rows rows() {
		LocalPlayer player = Minecraft.getInstance().player;
		return player == null || player.isSpectator() ? Rows.NONE : Toolbar.of(player);
	}

	/** How much higher than usual everything over the bar is drawn. */
	public static int lift() {
		return rows().above() < 0 ? 0 : LIFT;
	}

	// ---- keys ----

	private static void keys(Minecraft mc) {
		LocalPlayer player = mc.player;

		if (player == null || player.isSpectator() || mc.gui.screen() != null) {
			presses = 0;
			number = false;
			return;
		}

		KeyMapping[] numbers = mc.options.keyHotbarSlots;

		for (int i = 0; i < numbers.length && CHOOSE.isDown(); i++) {
			while (numbers[i].consumeClick()) {
				ask(Toolbar.ROW, i);
			}
		}

		while (OTHER.consumeClick()) {
			presses++;
		}

		number |= Arrays.stream(numbers).anyMatch(k -> k.isDown() || ((KeyMappingAccessor) k).throughput$clicks() > 0);

		if (!OTHER.isDown()) {
			if (presses > 0 && !number) {
				ask(Toolbar.OTHER, presses);
			}

			presses = 0;
			number = false;
		}

		while (KEEP.consumeClick()) {
			keep(mc, player.getInventory().getSelectedSlot());
		}

		while (ALL.consumeClick()) {
			if (there()) {
				mc.gui.setScreen(new RowsScreen(-1));
			}
		}
	}

	/** The wheel with the key for rows held; false if it is not held. */
	public static boolean wheel(double by) {
		if (!CHOOSE.isDown()) {
			return false;
		}

		if (by != 0) {
			// As with slots: up is back.
			ask(Toolbar.STEP, by > 0 ? -1 : 1);
		}

		return true;
	}

	/** Whether the server knows of rows at all. */
	public static boolean there() {
		return ClientPlayNetworking.canSend(Toolbar.Ask.TYPE);
	}

	public static void ask(int what, int at) {
		if (there()) {
			ClientPlayNetworking.send(new Toolbar.Ask(what, at, Optional.empty()));
		}
	}

	/** Place {@code at} of all ninety is for this from now on, or for nothing. */
	public static void set(int at, @Nullable ItemStack thing) {
		if (there()) {
			ClientPlayNetworking.send(new Toolbar.Ask(Toolbar.SET, at, thing == null ? Optional.empty() : Optional.of(ItemStackTemplate.fromNonEmptyStack(thing))));
		}
	}

	/** Sets the slot for what is in it, or clears it; where there is nothing to go by, asks for what. */
	private static void keep(Minecraft mc, int slot) {
		if (mc.player.getInventory().getItem(slot).isEmpty() && rows().place(rows().hand(), slot) == null) {
			if (there()) {
				mc.gui.setScreen(new RowsScreen(rows().hand() * Rows.WIDE + slot));
			}
		} else {
			ask(Toolbar.KEEP, slot);
		}
	}

	/**
	 * Whether this key or button sets a slot in an inventory: ours, or the one that picks blocks, which there does
	 * something in Creative only.
	 */
	public static boolean sets(Predicate<KeyMapping> pressed) {
		Minecraft mc = Minecraft.getInstance();
		return pressed.test(KEEP) || mc.player != null && !mc.player.hasInfiniteMaterials() && pressed.test(mc.options.keyPickItem);
	}

	/** False if that is no slot of the bar. */
	public static boolean keepUnderMouse(@Nullable SlotWidget widget) {
		int slot = widget == null ? -1 : slot(widget.slot());

		if (slot < 0 || !there()) {
			return false;
		}

		Minecraft mc = Minecraft.getInstance();
		boolean asks = mc.player.getInventory().getItem(slot).isEmpty() && rows().place(rows().hand(), slot) == null;

		// To ask closes the inventory, but should not close a machine or a chest.
		if (!asks) {
			keep(mc, slot);
		} else if (mc.gui.screen() instanceof InventoryScreen || mc.gui.screen() instanceof CreativeModeInventoryScreen) {
			mc.player.closeContainer();
			keep(mc, slot);
		}

		return true;
	}

	/** Which slot of the bar of the player at this computer it is; -1 if none. */
	private static int slot(Slot slot) {
		Slot of = slot instanceof SlotWrapperAccessor w ? w.throughput$target() : slot;
		LocalPlayer player = Minecraft.getInstance().player;
		return player != null && of.container == player.getInventory() && of.getContainerSlot() < Rows.WIDE ? of.getContainerSlot() : -1;
	}

	// ---- numbers ----

	private static void count(Minecraft mc) {
		LocalPlayer player = mc.player;
		Rows rows = rows();

		if (player == null) {
			return;
		}

		carried = new int[Rows.WIDE];
		List<Rows.@Nullable Place> hand = rows.row(rows.hand());

		for (int s = 0; s < Rows.WIDE; s++) {
			ItemStack there = player.getInventory().getItem(s);
			Rows.Place p = hand.get(s);
			carried[s] = p != null && (there.isEmpty() || p.set() && p.takes(there)) ? carried(player, p) : there.is(Throughput.ITEM) ? carried(player, there) : -1;
		}

		if (rows.above() >= 0) {
			above = rows.row(rows.above()).stream().mapToInt(p -> p == null ? -1 : carried(player, p)).toArray();
		}
	}

	private static int carried(LocalPlayer player, Predicate<ItemStack> what) {
		Inventory all = player.getInventory();
		int n = 0;

		for (int i = 0; i < all.getContainerSize(); i++) {
			ItemStack there = all.getItem(i);
			n += !there.isEmpty() && what.test(there) ? there.getCount() : 0;
		}

		return n;
	}

	public static int carried(LocalPlayer player, Rows.Place place) {
		return carried(player, place::takes);
	}

	private static int carried(LocalPlayer player, ItemStack like) {
		return carried(player, s -> ItemStack.isSameItemSameComponents(s, like));
	}

	/** What to write on a stack in the bar instead of its own number, or null for that. */
	public static @Nullable String number(ItemStack stack) {
		LocalPlayer player = Minecraft.getInstance().player;

		for (int s = 0; player != null && s < Rows.WIDE; s++) {
			if (player.getInventory().getItem(s) == stack) {
				return carried[s] < 0 ? null : brief(carried[s]);
			}
		}

		return null;
	}

	/** As wide as a slot at most; nothing for a single one, as in the game. */
	public static String brief(int n) {
		return n <= 1 ? "" : n < 1000 ? Integer.toString(n) : n < 10_000 ? String.format(Locale.ROOT, "%.1fk", Math.floor(n / 100.0) / 10)
				: n < 1_000_000 ? n / 1000 + "k" : n / 1_000_000 + "M";
	}

	// ---- drawing ----

	private static void draw(GuiGraphicsExtractor g) {
		Minecraft mc = Minecraft.getInstance();
		LocalPlayer player = mc.player;
		Rows rows = rows();

		// Whoever uses none of this sees the game's own.
		if (player == null || rows.equals(Rows.NONE)) {
			return;
		}

		int left = g.guiWidth() / 2 - HALF;
		int top = g.guiHeight() - 19;
		List<Rows.@Nullable Place> hand = rows.row(rows.hand());

		for (int s = 0; s < Rows.WIDE; s++) {
			Rows.Place p = hand.get(s);
			int x = left + 3 + s * STEP;

			if (p != null && player.getInventory().getItem(s).isEmpty()) {
				thing(g, p.thing().create(), x, top, carried[s], true, PALE);
			}

			if (p != null && p.set()) {
				mark(g, x, top);
			}
		}

		// What the game may draw at the left of its bar.
		int beside = player.getMainArm() == HumanoidArm.RIGHT ? player.getOffhandItem().isEmpty() ? 0 : 29 : mc.options.attackIndicator().get() == AttackIndicatorStatus.HOTBAR ? 24 : 0;
		number(g, rows.hand(), left - 4 - beside, top + 4, 0xFFFFFFFF);

		if (rows.above() >= 0) {
			int up = top - LIFT;
			g.blitSprite(GuiPipeline.TEXTURED, SPRITE, left, up - 3, 2 * HALF, 22);
			List<Rows.@Nullable Place> over = rows.row(rows.above());

			for (int s = 0; s < Rows.WIDE; s++) {
				Rows.Place p = over.get(s);
				int x = left + 3 + s * STEP;

				if (p != null) {
					thing(g, p.thing().create(), x, up, above[s], above[s] <= 0, PALE);

					if (p.set()) {
						mark(g, x, up);
					}
				}
			}

			number(g, rows.above(), left - 4, up + 4, 0xFFB0B0B0);
		}
	}

	private static void number(GuiGraphicsExtractor g, int row, int right, int y, int color) {
		Minecraft mc = Minecraft.getInstance();
		String s = Integer.toString(row + 1);
		g.text(mc.font, s, right - mc.font.width(s), y, color, true);
	}

	/** A thing with a number, pale if there is none of it at hand. */
	public static void thing(GuiGraphicsExtractor g, ItemStack stack, int x, int y, int n, boolean pale, int over) {
		g.fakeItem(stack, x, y);

		if (pale) {
			g.fill(x, y, x + 16, y + 16, over);
		}

		g.itemDecorations(Minecraft.getInstance().font, stack, x, y, brief(n));
	}

	/** In the corner of a slot that the player has set: the one that neither numbers nor the marks of the factory's icons use. */
	public static void mark(GuiGraphicsExtractor g, int x, int y) {
		for (int i = 0; i < 5; i++) {
			g.fill(x + 11 + i, y + i, x + 16, y + i + 1, MARK_SHADE);
			g.fill(x + 12 + i, y + i, x + 16, y + i + 1, MARK);
		}
	}

	/** Over a slot of an inventory on the screen. */
	public static void drawIn(GuiGraphicsExtractor g, Slot slot, int x, int y) {
		int s = rows().places().isEmpty() || !slot.isActive() ? -1 : slot(slot);
		Rows.Place p = s < 0 ? null : rows().place(rows().hand(), s);

		if (p == null) {
			return;
		}

		if (!slot.hasItem()) {
			thing(g, p.thing().create(), x, y, 0, true, PALE_MENU);
		}

		if (p.set()) {
			mark(g, x, y);
		}
	}
}
