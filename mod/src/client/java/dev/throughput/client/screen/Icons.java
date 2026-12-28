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

	/** {@code marks} are the notches of its quality. */
	record Item(ItemStack stack, int marks) implements Icon {
		@Override
		public void draw(GuiGraphicsExtractor g, Font font, int x, int y) {
			g.item(this.stack, x, y);
		}

		@Override
		public void over(GuiGraphicsExtractor g, int x, int y) {
			for (int i = 0; i < this.marks; i++) {
				g.fill(x + i * 3, y + 13, x + 2 + i * 3, y + 16, Style.AMBER);
			}
		}
	}

	static final Icon NONE = (g, f, x, y) -> {
	};
	/** An empty place that takes something. */
	static final Icon ADD = letters("+", Style.AMBER, 0);
	/** The place of a signal where a number is given instead. */
	static final Icon NUMBER = letters("#", Style.DIM, 0);

	private Icons() {
	}

	/** Creatures and asteroids come in sizes: "big" and "behemoth" would both be B. */
	private static final Map<String, String> CLASSES = Map.of("small", "1", "medium", "2", "big", "3", "behemoth", "4", "huge", "4");

	private static Icon sized(String what, String size) {
		return (g, f, x, y) -> {
			g.fill(x + 1, y + 1, x + 15, y + 15, 0xFF3A4644);
			g.text(f, what, x + 3, y + 2, Style.TEXT, false);
			Graph.small(g, f, size, x + 10, y + 8, Style.AMBER, false);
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

		// Better qualities get a notch each.
		int marks = quality == p.baseQuality || quality >= p.qualities.size() ? 0 : Math.clamp(p.qualities.get(quality).level(), 1, 5);
		return new Item(Throughput.stack(p, item, p.baseQuality, 1), marks);
	}

	/** A thing of which only the name is known. */
	static Icon named(String name) {
		return picture(name);
	}

	private static Icon picture(String name) {
		if (ItemIcons.missing(name)) {
			String size = CLASSES.get(name.split("-")[0]);
			return size == null ? letters(initials(name), Style.TEXT, 0xFF3A4644) : sized(initials(name.substring(name.indexOf('-') + 1)).substring(0, 1), size);
		}

		return (g, f, x, y) -> g.blitSprite(GuiPipeline.TEXTURED, ItemIcons.byName(name), x, y, 16, 16);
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
			return signal == Circuit.NO_SIGNAL ? NONE : letters("?", Style.RED, 0);
		}

		int quality = p.signalQuality(signal);
		return switch (s.kind()) {
		case ITEM -> item(p, s.index(), quality);
		case FLUID -> fluid(p, s.index());
		case RECIPE -> recipe(p, s.index());
		case ENTITY, CHUNK -> picture(s.name());
		case VIRTUAL -> s.special() == 1 ? letters("Each", Style.AMBER, 0xFF4A3A18) : s.special() == 2 ? letters("Any", 0xFF9FC46A, 0xFF28361A)
				: s.special() == 3 ? letters("All", 0xFFE07A6A, 0xFF401C18)
				: s.colour() >= 0 ? letters("", 0, 0xFF000000 | s.colour()) : letters(initials(s.name().replaceFirst("^signal[-_]", "")), Style.TEXT, 0xFF39424A);
		case LOCATION, QUALITY -> letters(initials(s.name()), Style.TEXT, 0xFF45394A);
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
