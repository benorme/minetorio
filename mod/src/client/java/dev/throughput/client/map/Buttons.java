package dev.throughput.client.map;

import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.mixin.client.KeyMappingAccessor;
import java.util.List;
import java.util.Objects;
import java.util.function.BooleanSupplier;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/** The row below the small map. A button presses its key, so whatever the key does, it does. */
final class Buttons {
	/** @param key what it is called in the settings; a button without such a key is left out, and one that has nothing to open */
	private record Button(String key, Item picture, BooleanSupplier possible) {
		@Nullable KeyMapping mapping() {
			return KeyMapping.get(this.key);
		}
	}

	/** From left to right. The original's order as far as we remember it, not checked. */
	private static final List<Button> ALL = List.of(new Button("key.throughput.statistics", Items.WRITABLE_BOOK, StatisticsScreen::answered),
			new Button("key.throughput.research", Items.EXPERIENCE_BOTTLE, ResearchScreen::possible));
	static final int SIZE = 20;
	private static final int GAP = 2;

	private Buttons() {
	}

	private static List<Button> there() {
		return ALL.stream().filter(b -> b.mapping() != null && b.possible.getAsBoolean()).toList();
	}

	/** Ends at the right edge {@code right}. */
	static void draw(GuiGraphicsExtractor g, int right, int top) {
		List<Button> there = there();
		boolean free = Minecraft.getInstance().gui.screen() instanceof FreeMouse;
		int over = free ? under(g.mouseX(), g.mouseY(), right, top) : -1;

		for (int i = 0; i < there.size(); i++) {
			int x = left(there, i, right);
			g.fill(x, top, x + SIZE, top + SIZE, 0xFF17191C);
			g.fill(x + 1, top + 1, x + SIZE - 1, top + SIZE - 1, over == i ? 0xFF8A9096 : 0xFF4A4E52);
			g.item(new ItemStack(there.get(i).picture()), x + 2, top + 2);
		}

		if (over >= 0) {
			KeyMapping key = Objects.requireNonNull(there.get(over).mapping());
			Component name = Component.translatable(key.getName());
			g.setTooltipForNextFrame(key.isUnbound() ? name : Component.empty().append(name).append(" (").append(key.getTranslatedKeyMessage()).append(")"), g.mouseX(), g.mouseY());
		}
	}

	private static int left(List<Button> there, int i, int right) {
		return right - (there.size() - i) * (SIZE + GAP) + GAP;
	}

	private static int under(double x, double y, int right, int top) {
		List<Button> there = there();

		for (int i = 0; i < there.size(); i++) {
			if (y >= top && y < top + SIZE && x >= left(there, i, right) && x < left(there, i, right) + SIZE) {
				return i;
			}
		}

		return -1;
	}

	/** For tests: the middle of a button. */
	static int[] at(int i, int right, int top) {
		return new int[] {left(there(), i, right) + SIZE / 2, top + SIZE / 2};
	}

	static boolean click(Minecraft mc, double x, double y, int right, int top) {
		int i = under(x, y, right, top);

		if (i < 0) {
			return false;
		}

		press(mc, Objects.requireNonNull(there().get(i).mapping()));
		return true;
	}

	static void press(Minecraft mc, KeyMapping key) {
		mc.gui.setScreen(null);
		KeyMappingAccessor clicks = (KeyMappingAccessor) key;
		clicks.setClickCount(clicks.getClickCount() + 1);
	}
}
