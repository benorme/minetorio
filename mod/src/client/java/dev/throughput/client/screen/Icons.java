package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.render.ItemIcons;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.Protos;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStack;

/** Pictures and names of whatever a screen can point at. */
final class Icons {
	/** Draws in 16 by 16 pixels. */
	interface Icon {
		void draw(GuiGraphicsExtractor g, Font font, int x, int y);

		/** What lies over the picture; drawn after the pictures of all slots. */
		default void over(GuiGraphicsExtractor g, int x, int y) {
		}
	}

	/** {@code marks} are the diamonds of its quality, at the lower left: three in a row, and the others above them. */
	record Item(ItemStack stack, int marks) implements Icon {
		@Override
		public void draw(GuiGraphicsExtractor g, Font font, int x, int y) {
			g.item(this.stack, x, y);
		}

		@Override
		public void over(GuiGraphicsExtractor g, int x, int y) {
			Icons.marks(g, this.marks, x, y);
		}
	}

	/** How far above the ordinary a thing is, over the lower left of its picture. */
	static void marks(GuiGraphicsExtractor g, int level, int x, int y) {
		int n = Math.clamp(level, 0, 5);

		for (int i = 0; i < n; i++) {
			diamond(g, x + i % 3 * 3, y + 12 - i / 3 * 3, 2, 0xFF2A2433);
		}

		for (int i = 0; i < n; i++) {
			diamond(g, x + 1 + i % 3 * 3, y + 13 - i / 3 * 3, 1, BETTER);
		}
	}

	private static final int BETTER = 0xFFC9A0FF;

	/** {@code r} pixels from its middle to each corner. */
	private static void diamond(GuiGraphicsExtractor g, int x, int y, int r, int color) {
		for (int i = -r; i <= r; i++) {
			g.fill(x + Math.abs(i), y + r + i, x + 2 * r + 1 - Math.abs(i), y + r + i + 1, color);
		}
	}

	static final Icon NONE = (g, f, x, y) -> {
	};
	/** An empty place that takes something. */
	static final Icon ADD = letters("+", 0xFFFFFFFF, 0);
	/** The place of a signal where a number is given instead. */
	static final Icon NUMBER = letters("#", 0xFFFFFFFF, 0);

	private Icons() {
	}

	/** Creatures and asteroids come in sizes: "big" and "behemoth" would both be B. */
	private static final Map<String, String> CLASSES = Map.of("small", "1", "medium", "2", "big", "3", "behemoth", "4", "huge", "4");

	private static Icon sized(String what, String size) {
		return (g, f, x, y) -> {
			g.fill(x + 1, y + 1, x + 15, y + 15, 0xFF3A4644);
			g.text(f, what, x + 3, y + 2, 0xFFE0E0E0, false);
			Graph.small(g, f, size, x + 10, y + 8, 0xFFE0A030, false);
		};
	}

	private static Icon letters(String s, int color, int back) {
		return (g, f, x, y) -> {
			if (back != 0) {
				g.fill(x + 1, y + 1, x + 15, y + 15, back);
			}

			g.text(f, s, x + 8 - f.width(s) / 2, y + 3, color, false);
		};
	}

	static Icon item(Protos p, int item, int quality) {
		if (p.item(item) == null) {
			return NONE;
		}

		int marks = quality == p.baseQuality || quality >= p.qualities.size() ? 0 : Math.clamp(p.qualities.get(quality).level(), 1, 5);
		return new Item(Throughput.stack(p, item, p.baseQuality, 1), marks);
	}

	/** The name of a planet or another place platforms fly to. */
	static String place(Protos p, int place) {
		return p.signals.stream().filter(s -> s.kind() == Protos.SignalKind.LOCATION && s.index() == place).findFirst()
				.map(s -> dev.throughput.Names.of(dev.throughput.Names.Kind.SPACE_LOCATION, s.name()).getString()).orElse("Unknown");
	}

	/** A thing of which only the name is known. */
	static Icon named(String name) {
		return picture(name);
	}

	private static Icon picture(String name) {
		if (ItemIcons.missing(name)) {
			String size = CLASSES.get(name.split("-")[0]);
			return size == null ? letters(initials(name), 0xFFE0E0E0, 0xFF3A4644) : sized(initials(name.substring(name.indexOf('-') + 1)).substring(0, 1), size);
		}

		return (g, f, x, y) -> g.blitSprite(GuiPipeline.TEXTURED, ItemIcons.byName(name), x, y, 16, 16);
	}

	/** As many diamonds as things of that quality have, in the middle; a grey one for the ordinary. */
	static Icon grade(Protos p, int quality) {
		int n = quality == p.baseQuality ? 0 : Math.clamp(p.qualities.get(quality).level(), 1, 5);
		return (g, f, x, y) -> grade(g, n, x, y);
	}

	static void grade(GuiGraphicsExtractor g, int level, int x, int y) {
		int n = Math.clamp(level, 0, 5);

		for (int i = 0; i < Math.max(1, n); i++) {
			diamond(g, x + 8 - 2 * Math.clamp(n, 1, 3) + i % 3 * 4, y + (n > 3 ? 8 : 6) - i / 3 * 4, 1, n == 0 ? 0xFF606060 : BETTER);
		}
	}

	/** One of Minecraft's own. */
	static Icon own(net.minecraft.world.level.ItemLike item) {
		return new Item(new ItemStack(item), 0);
	}

	static Icon fluid(Protos p, int fluid) {
		return fluid < 0 || fluid >= p.fluids.size() ? NONE : picture(p.fluids.get(fluid).name());
	}

	static Icon recipe(Protos p, int recipe) {
		if (recipe < 0 || recipe >= p.recipes.size()) {
			return NONE;
		}

		List<Protos.RecipePart> out = p.recipes.get(recipe).out();
		return out.isEmpty() ? picture(p.recipes.get(recipe).name()) : out.getFirst().fluid() ? fluid(p, out.getFirst().id())
				: item(p, out.getFirst().id(), p.baseQuality);
	}

	static Icon signal(Protos p, int signal) {
		Protos.SignalProto s = p.signal(signal);

		if (s == null) {
			return signal == Circuit.NO_SIGNAL ? NONE : letters("?", 0xFFFF6A5A, 0);
		}

		int quality = p.signalQuality(signal);
		return switch (s.kind()) {
		case ITEM -> item(p, s.index(), quality);
		case FLUID -> fluid(p, s.index());
		case RECIPE -> recipe(p, s.index());
		case ENTITY, CHUNK -> picture(s.name());
		case VIRTUAL -> s.special() == 1 ? letters("Each", 0xFFE8B84A, 0xFF4A3A18) : s.special() == 2 ? letters("Any", 0xFF9FC46A, 0xFF28361A)
				: s.special() == 3 ? letters("All", 0xFFE07A6A, 0xFF401C18)
				: s.colour() >= 0 ? letters("", 0, 0xFF000000 | s.colour()) : letters(initials(s.name().replaceFirst("^signal[-_]", "")), 0xFFE0E0E0, 0xFF39424A);
		case LOCATION, QUALITY -> letters(initials(s.name()), 0xFFE0E0E0, 0xFF45394A);
		};
	}

	/** One letter for a single word, two for more. */
	private static String initials(String name) {
		String[] words = name.split("[-_ ]+");
		return (words[0].isEmpty() ? "?" : words[0].substring(0, 1) + (words.length > 1 && !words[1].isEmpty() ? words[1].substring(0, 1) : ""))
				.toUpperCase(Locale.ROOT);
	}

	// ---- names ----

	private static String quality(Protos p, int quality) {
		return quality == p.baseQuality || quality >= p.qualities.size() ? ""
				: " (" + Names.of(Names.Kind.QUALITY, p.qualities.get(quality).name()).getString() + ")";
	}

	static String itemName(Protos p, int item, int quality) {
		return p.item(item) == null ? "nothing" : Names.of(Names.Kind.ITEM, p.item(item).name()).getString() + quality(p, quality);
	}

	static String fluidName(Protos p, int fluid) {
		return fluid < 0 || fluid >= p.fluids.size() ? "nothing" : Names.of(Names.Kind.FLUID, p.fluids.get(fluid).name()).getString();
	}

	static String techName(Protos p, int tech) {
		return tech < 0 || tech >= p.techs.size() ? "nothing" : Names.of(Names.Kind.TECHNOLOGY, p.techs.get(tech).name()).getString();
	}

	static String signalName(Protos p, int signal) {
		Protos.SignalProto s = p.signal(signal);

		if (s == null) {
			return signal == Circuit.NO_SIGNAL ? "no signal" : "signal " + signal;
		}

		return Names.of(switch (s.kind()) {
		case ITEM -> Names.Kind.ITEM;
		case FLUID -> Names.Kind.FLUID;
		case RECIPE -> Names.Kind.RECIPE;
		case ENTITY -> Names.Kind.ENTITY;
		case VIRTUAL -> Names.Kind.VIRTUAL_SIGNAL;
		case LOCATION -> Names.Kind.SPACE_LOCATION;
		case CHUNK -> Names.Kind.ASTEROID_CHUNK;
		case QUALITY -> Names.Kind.QUALITY;
		}, s.name()).getString() + (s.kind() == Protos.SignalKind.QUALITY ? "" : quality(p, p.signalQuality(signal)));
	}

	static List<Component> tip(String name, String more) {
		return more.isEmpty() ? Ui.tip(name) : Ui.tip(name, more);
	}
}
