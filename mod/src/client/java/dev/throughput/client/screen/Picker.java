package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.Protos;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.function.Consumer;
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/**
 * Lets the player choose one of many things by picture or by name. One for all
 * screens: the static methods say what there is to choose from.
 */
final class Picker {
	static final String SEARCH = "picker:search";
	static final String SCROLL = "picker";
	private static final int X = 4;
	private static final int Y = 20;
	private static final int W = SimMenu.WIDTH - 2 * X;
	private static final int H = SimMenu.HEIGHT - Y - 4;
	private static final int COLUMNS = 12;

	interface ItemChoice {
		void of(int item, int quality);
	}

	/** {@code choose} is given the quality picked, which most ignore. */
	private record Entry(Icons.@Nullable Icon icon, String name, String group, List<Component> tip, IntConsumer choose) {
		Entry(Icons.@Nullable Icon icon, String name, String group, IntConsumer choose) {
			this(icon, name, group, Ui.tip(name), choose);
		}
	}

	private final String title;
	private final List<Entry> entries = new ArrayList<>();
	private final List<String> groups = new ArrayList<>();
	private String group = "";
	/** The quality to choose in, or -1 where there is none to choose. */
	private int quality = -1;
	private @Nullable LongConsumer number;
	private @Nullable Consumer<String> free;
	/** Names in rows instead of pictures. */
	private boolean list;
	private @Nullable Entry none;
	private List<Entry> shown = List.of();
	private Runnable close = () -> {
	};

	private Picker(String title) {
		this.title = title;
	}

	private void add(Entry e) {
		this.entries.add(e);

		if (!e.group.isEmpty() && !this.groups.contains(e.group)) {
			this.groups.add(e.group);
		}
	}

	private Picker withNone(String name, Runnable none) {
		this.none = new Entry((g, f, x, y) -> g.text(f, "x", x + 6, y + 4, Style.RED, false), name, "", q -> none.run());
		this.entries.addFirst(this.none);
		return this;
	}

	// ---- what there is to choose from ----

	/** Items that exist for the player: named ones, not the game's own placeholders. */
	private static boolean real(String name) {
		return !name.startsWith("parameter-") && !name.endsWith("-unknown") && !name.startsWith("simple-entity-");
	}

	private void items(Protos p, ItemChoice then) {
		for (int i = 0; i < p.items.size(); i++) {
			int id = i;

			if (real(p.items.get(i).name())) {
				add(new Entry(Icons.item(p, i, p.baseQuality), Icons.itemName(p, i, p.baseQuality), "Items", q -> then.of(id, q)));
			}
		}
	}

	static Picker item(Protos p, @Nullable String none, ItemChoice then) {
		Picker k = new Picker("Choose an item");
		k.quality = p.baseQuality;
		k.items(p, then);
		return none == null ? k : k.withNone(none, () -> then.of(-1, p.baseQuality));
	}

	/** Where quality makes no difference. */
	static Picker plainItem(Protos p, String none, IntConsumer then) {
		Picker k = item(p, none, (item, q) -> then.accept(item));
		k.quality = -1;
		return k;
	}

	static Picker fluid(Protos p, @Nullable String none, IntConsumer then) {
		Picker k = new Picker("Choose a fluid");

		for (int i = 0; i < p.fluids.size(); i++) {
			int id = i;

			if (real(p.fluids.get(i).name())) {
				k.add(new Entry(Icons.fluid(p, i), Icons.fluidName(p, i), "", q -> then.accept(id)));
			}
		}

		return none == null ? k : k.withNone(none, () -> then.accept(-1));
	}

	static Picker recipe(Protos p, List<Integer> choices, IntConsumer then) {
		Picker k = new Picker("Choose a recipe");

		for (int id : choices) {
			Protos.RecipeProto r = p.recipes.get(id);
			k.add(new Entry(Icons.recipe(p, id), Names.of(Names.Kind.RECIPE, r.name()).getString(), "", SimScreen.describe(p, r), q -> then.accept(id)));
		}

		return k.withNone("No recipe", () -> then.accept(-1));
	}

	/** {@code special}: whether each, anything and everything make sense here. */
	static Picker signal(Protos p, boolean special, IntConsumer then) {
		Picker k = new Picker("Choose a signal");
		k.quality = p.baseQuality;

		for (Protos.SignalProto s : p.signals) {
			if (!real(s.name()) || s.special() != 0 && !special || s.kind() == Protos.SignalKind.ENTITY && !real(s.name())) {
				continue;
			}

			int plain = p.signal(s.kind(), s.index(), p.baseQuality);
			String group = switch (s.kind()) {
			case ITEM -> "Items";
			case FLUID -> "Fluids";
			case VIRTUAL -> "Signals";
			case RECIPE -> "Recipes";
			case ENTITY -> "Machines";
			default -> "Other";
			};
			boolean graded = s.kind() == Protos.SignalKind.ITEM || s.kind() == Protos.SignalKind.RECIPE || s.kind() == Protos.SignalKind.ENTITY;
			k.add(new Entry(Icons.signal(p, plain), Icons.signalName(p, plain), group,
					q -> then.accept(graded ? p.signal(s.kind(), s.index(), q) : plain)));
		}

		k.group = k.groups.contains("Signals") ? "Signals" : k.group;
		return k.withNone("No signal", () -> then.accept(Circuit.NO_SIGNAL));
	}

	/** A signal or a number. */
	static Picker operand(Protos p, boolean special, IntConsumer signal, LongConsumer number) {
		Picker k = signal(p, special, signal);
		k.number = number;
		return k;
	}

	/** One of some names, or with {@code free} any other that is typed. */
	static Picker name(String title, List<String> names, @Nullable Consumer<String> free, Consumer<String> then) {
		Picker k = new Picker(title);
		k.list = true;
		k.free = free;
		new java.util.LinkedHashSet<>(names).forEach(n -> k.add(new Entry(null, n, "", q -> then.accept(n))));
		return k;
	}

	// ---- layout ----

	boolean covers(double x, double y) {
		return x >= X && x < X + W && y >= Y && y < Y + H;
	}

	/** Takes the first of what is listed. */
	void first() {
		if (!this.shown.isEmpty()) {
			take(this.shown.getFirst());
		}
	}

	private void take(Entry e) {
		this.close.run();
		e.choose.accept(this.quality);
	}

	void build(Ui ui, Protos p) {
		this.close = ui::closePicker;
		String wanted = ui.typed(SEARCH).strip().toLowerCase(Locale.ROOT);
		Set<String> words = new HashSet<>(List.of(wanted.split(" +")));
		words.remove("");
		// A search looks everywhere, whatever group is open.
		this.shown = new ArrayList<>(this.entries.stream().filter(e -> words.isEmpty() ? e.group.isEmpty() || this.group.isEmpty() || e.group.equals(this.group)
				: words.stream().allMatch(e.name.toLowerCase(Locale.ROOT)::contains)).toList());

		if (!words.isEmpty()) {
			// What begins like that comes first, and "none" last.
			this.shown.sort(Comparator.comparingInt(e -> e == this.none ? 3 : e.name.equalsIgnoreCase(wanted) ? 0 : e.name.toLowerCase(Locale.ROOT).startsWith(wanted) ? 1 : 2));
		}

		if (this.free != null && !wanted.isEmpty() && this.shown.stream().noneMatch(e -> e.name.equals(ui.typed(SEARCH).strip()))) {
			String text = ui.typed(SEARCH).strip();
			this.shown.add(new Entry(null, "Use \"" + text + "\"", "", q -> this.free.accept(text)));
		}

		ui.add(X, Y, W, H, "", (g, x, y, hot) -> Style.panel(g, x, y, W, H), null, List.of());
		ui.text(X + 8, Y + 7, this.title, Style.TEXT);
		ui.button(X + W - 20, Y + 5, 13, "x", "Close", ui::closePicker);
		int at = Y + 20;
		ui.field(SEARCH, X + 8, at, W - 16, "", 40, "", s -> {
		});

		if (wanted.isEmpty()) {
			ui.text(X + 14, at + 2, "Type to search", Style.DIM);
		}

		at += 16;

		if (this.groups.size() > 1) {
			int gx = X + 8;

			for (String g : this.groups) {
				int w = ui.font.width(g) + 8;
				boolean on = g.equals(this.group);

				if (gx + w > X + W - 6) {
					gx = X + 8;
					at += 13;
				}

				ui.add(gx, at, w, 12, g, (out, x, y, hot) -> {
					Style.plate(out, x, y, w, 12);
					out.text(ui.font, g, x + 4, y + 2, on || hot ? Style.AMBER : Style.DIM, false);
				}, b -> this.group = on ? "" : g, List.of());
				gx += w + 2;
			}

			at += 15;
		}

		int bottom = Y + H - 6;

		if (this.number != null) {
			bottom -= 14;
			ui.text(X + 8, bottom + 4, "or a number", Style.DIM);
			ui.field("picker:number", X + 78, bottom + 2, 70, "", 14, "", s -> {
				Long v = Ui.parse(s);

				if (v != null) {
					ui.closePicker();
					this.number.accept(Math.clamp(v, Integer.MIN_VALUE, Integer.MAX_VALUE));
				}
			});
		}

		if (this.quality >= 0 && p.qualities.size() > 1) {
			bottom -= 14;
			int qx = X + 8;

			for (int i : IntStream.range(0, p.qualities.size()).boxed().sorted(Comparator.comparing(q -> p.qualities.get(q).level())).toList()) {
				if (qx > X + W - 20) {
					break;
				}

				String name = Names.of(Names.Kind.QUALITY, p.qualities.get(i).name()).getString();
				int id = i;

				if (!real(p.qualities.get(i).name()) || name.toLowerCase(Locale.ROOT).contains("unknown")) {
					continue;
				}

				int w = Math.min(ui.font.width(name) + 6, X + W - 8 - qx);
				ui.add(qx, bottom + 2, w, 12, name, (out, x, y, hot) -> {
					Style.plate(out, x, y, w, 12);
					out.text(ui.font, ui.font.plainSubstrByWidth(name, w - 4), x + 3, y + 2, this.quality == id || hot ? Style.AMBER : Style.DIM, false);
				}, b -> this.quality = id, List.of());
				qx += w + 1;
			}
		}

		List<Entry> all = this.shown;

		if (all.isEmpty()) {
			ui.text(X + 8, at + 4, "Nothing is called that", Style.DIM);
		} else if (this.list) {
			ui.rows(SCROLL, X + 8, at, W - 14, bottom - at, 12, all.size(), (i, y) -> {
				Entry e = all.get(i);
				ui.add(X + 8, y, W - 22, 12, e.name, (g, px, py, hot) -> {
					if (hot) {
						g.fill(px, py, px + W - 22, py + 12, 0x40E0A030);
					}

					g.text(ui.font, ui.font.plainSubstrByWidth(e.name, W - 28), px + 3, py + 2, Style.TEXT, false);
				}, b -> take(e), List.of());
			});
		} else {
			ui.rows(SCROLL, X + 4, at, W - 8, bottom - at, 18, (all.size() + COLUMNS - 1) / COLUMNS, (row, y) -> {
				for (int i = row * COLUMNS; i < Math.min(all.size(), (row + 1) * COLUMNS); i++) {
					Entry e = all.get(i);
					ui.icon(X + 4 + i % COLUMNS * 18, y, e.icon, null, e.tip, b -> take(e));
				}
			});
		}
	}
}
