package dev.throughput.client.screen;

import dev.throughput.CreativeTab;
import dev.throughput.Goods;
import dev.throughput.Names;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.client.rendering.v1.ExtractItemDecorationsCallback;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.input.InputWithModifiers;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;

/** What our tabs of the creative inventory show: the rows of a group, or what is found by its name in all of them, in one quality. */
public final class Shelf {
	/** As many as the game's own tabs have beside each other. */
	private static final int WIDE = 9;
	/** The one last chosen; empty is the ordinary one. It is kept from one opening to the next. */
	private static String quality = "";

	private Shelf() {
	}

	/** Better things are marked in every slot, as in the menus of machines. */
	public static void register() {
		ExtractItemDecorationsCallback.EVENT.register((g, font, stack, x, y) -> Icons.marks(g, Goods.now().level(stack), x, y));
	}

	public static List<ItemStack> of(CreativeModeTab tab, String typed) {
		Goods.Group group = CreativeTab.group(tab);
		Goods goods = Goods.now();
		int q = chosen(goods);

		if (!typed.isBlank()) {
			// Like the lists of the menus this one looks everywhere, whatever group is open.
			return Goods.find(goods.all(), typed, i -> Names.of(Names.Kind.ITEM, i).getString()).stream().map(i -> goods.one(i, q)).toList();
		}

		List<ItemStack> out = new ArrayList<>();

		for (List<String> row : group == null ? List.<List<String>>of() : group.rows()) {
			while (out.size() % WIDE != 0) {
				out.add(ItemStack.EMPTY);
			}

			row.forEach(i -> out.add(goods.one(i, q)));
		}

		return out;
	}

	private static int chosen(Goods goods) {
		for (int i = 0; i < goods.qualities().size(); i++) {
			if (goods.qualities().get(i).name().equals(quality)) {
				return i;
			}
		}

		return -1;
	}

	/** The buttons for the qualities, below each other; none where all is of one. {@code changed} runs when another is chosen. */
	public static List<AbstractButton> grades(int x, int y, Runnable changed) {
		List<Goods.Quality> all = Goods.now().qualities();
		return all.size() < 2 ? List.of() : all.stream().<AbstractButton>map(q -> new Grade(x, y + 18 * all.indexOf(q), q, changed)).toList();
	}

	private static final class Grade extends AbstractButton {
		private final Goods.Quality of;
		private final Runnable changed;

		Grade(int x, int y, Goods.Quality of, Runnable changed) {
			super(x, y, 18, 18, Names.of(Names.Kind.QUALITY, of.name()));
			this.of = of;
			this.changed = changed;
			setTooltip(Tooltip.create(getMessage()));
		}

		private boolean down() {
			return this.of.name().equals(quality) || this.of.level() == 0 && chosen(Goods.now()) < 0;
		}

		@Override
		public void onPress(InputWithModifiers input) {
			quality = this.of.name();
			this.changed.run();
		}

		@Override
		protected void extractContents(GuiGraphicsExtractor g) {
			Grey.button(g, getX(), getY(), getWidth(), getHeight(), isHovered() || isFocused(), down());
			Icons.grade(g, this.of.level(), getX() + 1, getY() + 1);
		}

		@Override
		protected void updateWidgetNarration(NarrationElementOutput out) {
			defaultButtonNarrationText(out);
		}
	}

	/** A name that has to end before the field for searching. */
	public static Component title(net.minecraft.client.gui.Font font, Component name) {
		int room = 70;
		return font.width(name) <= room ? name : Component.literal(font.plainSubstrByWidth(name.getString(), room - font.width("...")).strip() + "...");
	}
}
