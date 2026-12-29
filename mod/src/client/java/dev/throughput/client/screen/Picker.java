package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;
import java.util.function.IntConsumer;
import java.util.function.IntFunction;
import java.util.function.LongConsumer;
import java.util.function.Supplier;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/**
 * Lets the player choose one of many things by picture or by name: groups on
 * tabs, and in a group a row for every kind, in the order of the player's own
 * export. One for all screens: the static methods say what there is to choose
 * from. It lies over a screen, or is a part of one: {@link #part}.
 */
final class Picker implements Ui.Overlay {
	static final String SEARCH = "picker:search";
	static final String SCROLL = "picker";
	private static final int COLUMNS = 10;
	private static final int INNER = COLUMNS * 18;
	static final int WIDE = INNER + 18;
	/** Of the row of tabs, what stands out of the plate. */
	static final int OUT = 28;
	/** The highest plate. */
	static final int HIGH = 212;
	private static final int TABS = 7;
	/** After all that have a place of their own. */
	private static final int LAST = 1 << 20;

	interface ItemChoice {
		void of(int item, int quality);
	}

	/** What the groups are called; those that hold what has no place are not in it. */
	private final Map<Integer, String> groups = new HashMap<>();

	/** How a thing looks just now that is not simply there to choose: {@code count} is on it, and it is red if there is not {@code enough} for it. */
	record Look(@Nullable String count, boolean enough, List<Component> tip) {
	}

	/** {@code choose} is given the quality picked, which most ignore. What has a {@code look} is told the mouse button instead. */
	private record Entry(Icons.@Nullable Icon icon, String name, int group, int row, List<Component> tip, IntConsumer choose, @Nullable Supplier<Look> look) {
		Entry(Icons.@Nullable Icon icon, String name, int group, int row, List<Component> tip, IntConsumer choose) {
			this(icon, name, group, row, tip, choose, null);
		}
	}

	private final String title;
	private final List<Entry> entries = new ArrayList<>();
	/** The group on show, or -1 for the first there is. */
	private int group = -1;
	/** The quality to choose in, or -1 where there is none to choose. */
	private int quality = -1;
	private @Nullable LongConsumer number;
	private @Nullable Consumer<String> free;
	/** Names in rows instead of pictures. */
	private boolean list;
	private @Nullable String none;
	private Runnable clear = () -> {
	};
	private List<Entry> shown = List.of();
	private Runnable close = () -> {
	};
	private int left;
	private int top;
	private int high;

	private Picker(String title) {
		this.title = title;
	}

	private Picker withNone(String name, Runnable none) {
		this.none = name;
		this.clear = none;
		return this;
	}

	// ---- what there is to choose from ----

	/** Things that exist for the player: named ones, not the game's own placeholders. */
	private static boolean real(String name) {
		return !name.startsWith("parameter-") && !name.endsWith("-unknown") && !name.startsWith("simple-entity-");
	}

	private interface Make {
		@Nullable Entry of(int index, int group, int row);
	}

	/** All of a kind, in their places; what has none comes last. */
	private void add(Protos p, Protos.SignalKind kind, int count, Make make) {
		boolean[] placed = new boolean[count];

		for (Protos.Place at : p.places) {
			if (at.kind() == kind && at.index() < count) {
				placed[at.index()] = true;
				this.groups.putIfAbsent(at.group(), Names.of(Names.Kind.ITEM_GROUP, at.name()).getString());
				add(make.of(at.index(), at.group(), at.row()));
			}
		}

		for (int i = 0; i < count; i++) {
			if (!placed[i]) {
				add(make.of(i, LAST + kind.ordinal(), LAST + kind.ordinal()));
			}
		}
	}

	private void add(@Nullable Entry e) {
		if (e != null) {
			this.entries.add(e);
		}
	}

	/** Several kinds were added one after the other. */
	private Picker sorted() {
		this.entries.sort(Comparator.comparingInt(Entry::group).thenComparingInt(Entry::row));
		return this;
	}

	static Picker item(Protos p, @Nullable String none, ItemChoice then) {
		Picker k = new Picker("Items");
		k.quality = p.baseQuality;
		k.add(p, Protos.SignalKind.ITEM, p.items.size(), (i, group, row) -> !real(p.items.get(i).name()) ? null
				: new Entry(Icons.item(p, i, p.baseQuality), Icons.itemName(p, i, p.baseQuality), group, row, Ui.tip(Icons.itemName(p, i, p.baseQuality)), q -> then.of(i, q)));
		return none == null ? k : k.withNone(none, () -> then.of(-1, p.baseQuality));
	}

	/** One of the things that lie in {@code slots}. */
	static Picker held(Protos p, String title, List<EntityDetail.Slot> slots, ItemChoice then) {
		Picker k = new Picker(title);
		k.list = true;
		Map<Long, Integer> all = new LinkedHashMap<>();
		slots.stream().filter(s -> s.count() > 0).forEach(s -> all.merge((long) s.item() << 8 | s.quality(), s.count(), Integer::sum));
		all.forEach((key, n) -> {
			int item = (int) (key >> 8);
			int quality = (int) (key & 0xFF);
			String name = Icons.itemName(p, item, quality);
			k.entries.add(new Entry(Icons.item(p, item, quality), String.format(Locale.ROOT, "%s: %,d", name, n), 0, 0, Ui.tip(name), q -> then.of(item, quality)));
		});
		return k;
	}

	/** Where quality makes no difference. */
	static Picker plainItem(Protos p, String none, IntConsumer then) {
		Picker k = item(p, none, (item, q) -> then.accept(item));
		k.quality = -1;
		return k;
	}

	static Picker fluid(Protos p, @Nullable String none, IntConsumer then) {
		Picker k = new Picker("Fluids");
		k.add(p, Protos.SignalKind.FLUID, p.fluids.size(), (i, group, row) -> !real(p.fluids.get(i).name()) ? null
				: new Entry(Icons.fluid(p, i), Icons.fluidName(p, i), 0, row, Ui.tip(Icons.fluidName(p, i)), q -> then.accept(i)));
		return none == null ? k : k.withNone(none, () -> then.accept(-1));
	}

	/** Opens where the one now set is. */
	static Picker recipe(Protos p, List<Integer> choices, int now, int quality, ItemChoice then) {
		Picker k = new Picker("Recipes");
		Set<Integer> open = new HashSet<>(choices);
		k.quality = quality;
		k.add(p, Protos.SignalKind.RECIPE, p.recipes.size(), (i, group, row) -> {
			if (!open.contains(i)) {
				return null;
			}

			k.group = i == now ? group : k.group;
			return new Entry(Icons.recipe(p, i), Names.of(Names.Kind.RECIPE, p.recipes.get(i).name()).getString(), group, row, SimScreen.describe(p, p.recipes.get(i)),
					q -> then.of(i, q));
		});
		return now < 0 ? k : k.withNone("No recipe", () -> then.of(-1, quality));
	}

	interface Turn {
		void of(int recipe, int button);
	}

	/** What hands can make, as a part of their screen. */
	static Picker hands(Protos p, Set<Integer> known, int group, IntFunction<Look> look, Turn make) {
		Picker k = new Picker("Make by hand");
		k.group = group;
		k.add(p, Protos.SignalKind.RECIPE, p.recipes.size(), (i, at, row) -> !known.contains(i) || p.recipes.get(i).hidden() ? null
				: new Entry(Icons.recipe(p, i), Names.of(Names.Kind.RECIPE, p.recipes.get(i).name()).getString(), at, row, List.of(), b -> make.of(i, b), () -> look.apply(i)));
		return k;
	}

	/** {@code special}: whether each, anything and everything make sense here. */
	static Picker signal(Protos p, boolean special, IntConsumer then) {
		Picker k = new Picker("Signals");
		k.quality = p.baseQuality;

		for (Protos.SignalKind kind : Protos.SignalKind.values()) {
			List<Protos.SignalProto> all = p.signals.stream().filter(s -> s.kind() == kind).toList();
			k.add(p, kind, all.stream().mapToInt(s -> s.index() + 1).max().orElse(0), (i, group, row) -> {
				Protos.SignalProto s = p.signal(p.signal(kind, i, p.baseQuality));

				if (s == null || !real(s.name()) || s.special() != 0 && !special) {
					return null;
				}

				int plain = p.signal(kind, i, p.baseQuality);
				boolean graded = kind == Protos.SignalKind.ITEM || kind == Protos.SignalKind.RECIPE || kind == Protos.SignalKind.ENTITY;
				k.group = kind == Protos.SignalKind.VIRTUAL && k.group < 0 ? group : k.group;
				String name = Icons.signalName(p, plain);
				// Recipes would stand between the items they make.
				boolean apart = kind == Protos.SignalKind.RECIPE;
				return new Entry(Icons.signal(p, plain), name, apart ? LAST + kind.ordinal() : group, row, Ui.tip(name), q -> then.accept(graded ? p.signal(kind, i, q) : plain));
			});
		}

		return k.sorted().withNone("No signal", () -> then.accept(Circuit.NO_SIGNAL));
	}

	/** Where platforms fly. */
	static Picker place(Protos p, @Nullable String none, IntConsumer then) {
		Picker k = of(p, "Places", Protos.SignalKind.LOCATION, then);
		return none == null ? k : k.withNone(none, () -> then.accept(-1));
	}

	static Picker chunk(Protos p, IntConsumer then) {
		return of(p, "Asteroid chunks", Protos.SignalKind.CHUNK, then);
	}

	private static Picker of(Protos p, String title, Protos.SignalKind kind, IntConsumer then) {
		Picker k = new Picker(title);
		k.list = true;
		p.signals.stream().filter(s -> s.kind() == kind && real(s.name())).mapToInt(Protos.SignalProto::index).distinct().forEach(i -> {
			int signal = p.signal(kind, i, p.baseQuality);
			String name = Icons.signalName(p, signal);
			k.entries.add(new Entry(Icons.signal(p, signal), name, 0, 0, Ui.tip(name), q -> then.accept(i)));
		});
		return k;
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
		new java.util.LinkedHashSet<>(names).forEach(n -> k.entries.add(new Entry(null, n, 0, 0, Ui.tip(n), q -> then.accept(n))));
		return k;
	}

	// ---- layout ----

	@Override
	public boolean covers(double x, double y) {
		return x >= this.left && x < this.left + WIDE && y >= this.top - OUT && y < this.top + this.high + OUT;
	}

	/** Takes the first of what is listed. */
	@Override
	public void first() {
		if (!this.shown.isEmpty()) {
			take(this.shown.getFirst());
		}
	}

	private void take(Entry e) {
		this.close.run();
		e.choose.accept(this.quality);
	}

	@Override
	public void build(Ui ui, Protos p) {
		this.close = ui::close;
		String typed = ui.typed(SEARCH).strip();
		List<Integer> groups = sift(typed);
		boolean above = groups.size() > 1;
		boolean below = groups.size() > TABS;
		this.high = Math.min(HIGH, ui.screenHigh - 4 - (above ? OUT : 0) - (below ? OUT : 0));
		this.left = (ui.screenWide - WIDE) / 2;
		this.top = (ui.screenHigh - this.high + (above ? OUT : 0) - (below ? OUT : 0)) / 2;
		ui.paint(0, 0, 0, (g, x, y, hot) -> g.fill(x, y, x + ui.screenWide, y + ui.screenHigh, 0x90101010));
		plate(ui, groups);
		int x0 = this.left + 8;
		ui.field(SEARCH, x0 + 82, this.top + 4, INNER - 98, "", 40, "", s -> {
		});

		if (typed.isEmpty()) {
			ui.text(x0 + 86, this.top + 7, this.free == null ? "Search..." : "Type a name...", 0xFF8B8B8B);
		}

		ui.add(x0 + INNER - 13, this.top + 4, 14, 14, "Close", (g, x, y, hot) -> Grey.cross(g, x, y, hot), b -> ui.close(), Ui.tip("Close"));
		things(ui, x0, this.top + 22, foot(ui, p, x0, this.top + this.high - 8), !typed.isEmpty());
	}

	/** The same as a part of a screen, always in this place; {@code hold} keeps what is searched for. Returns the group that is open. */
	int part(Ui ui, int left, int top, int high, Map<String, String> hold, Runnable close) {
		this.left = left;
		this.top = top;
		this.high = high;
		String typed = hold.getOrDefault(SCROLL, "").strip();
		plate(ui, sift(typed));
		int x0 = left + 8;
		ui.search(SCROLL, x0 + 82, top + 4, INNER - 98, hold);
		ui.add(x0 + INNER - 13, top + 4, 14, 14, "Close", (g, x, y, hot) -> Grey.cross(g, x, y, hot), b -> close.run(), Ui.tip("Close"));
		things(ui, x0, top + 22, top + high - 8, !typed.isEmpty());
		return this.group;
	}

	/** Finds what is to be seen; returns the groups there are. */
	private List<Integer> sift(String typed) {
		String wanted = typed.toLowerCase(Locale.ROOT);
		List<Integer> groups = this.entries.stream().map(Entry::group).distinct().toList();
		this.group = groups.contains(this.group) || groups.isEmpty() ? this.group : groups.getFirst();
		int open = this.group;
		// A search looks everywhere, whatever group is open.
		this.shown = new ArrayList<>(this.entries.stream().filter(e -> wanted.isEmpty() ? e.group == open : List.of(wanted.split(" +")).stream()
				.allMatch(e.name.toLowerCase(Locale.ROOT)::contains)).toList());

		if (!wanted.isEmpty()) {
			// What begins like that comes first.
			this.shown.sort(Comparator.comparingInt(e -> e.name.equalsIgnoreCase(wanted) ? 0 : e.name.toLowerCase(Locale.ROOT).startsWith(wanted) ? 1 : 2));
		}

		if (this.free != null && !wanted.isEmpty() && this.shown.stream().noneMatch(e -> e.name.equals(typed))) {
			this.shown.add(new Entry(null, "Use \"" + typed + "\"", 0, 0, List.of(), q -> this.free.accept(typed)));
		}

		return groups;
	}

	/** The plate with its title, and the tabs around it if there are several. */
	private void plate(Ui ui, List<Integer> groups) {
		boolean several = groups.size() > 1;

		for (int i = 0; several && i < Math.min(groups.size(), 2 * TABS); i++) {
			if (groups.get(i) != this.group) {
				tab(ui, groups, i, false);
			}
		}

		ui.add(this.left, this.top, WIDE, this.high, "", (g, x, y, hot) -> Grey.panel(g, x, y, WIDE, this.high), null, List.of());

		if (several) {
			tab(ui, groups, groups.indexOf(this.group), true);
		}

		ui.fit(this.left + 8, this.top + 7, 78, this.title, Grey.TEXT);
	}

	private void tab(Ui ui, List<Integer> groups, int i, boolean open) {
		boolean below = i >= TABS;
		Icons.Icon icon = this.entries.stream().filter(e -> e.group == groups.get(i)).findFirst().orElseThrow().icon;
		int y = below ? this.top + this.high - 4 : this.top - OUT;
		ui.add(this.left + i % TABS * (Grey.TAB_WIDTH + 1), y, Grey.TAB_WIDTH, Grey.TAB_HEIGHT, "group " + (i + 1), (g, x, at, hot) -> {
			Grey.tab(g, x, at, i % TABS, open, below);
			ui.hold(icon, x + 5, at + (below ? 7 : 9), null, 0, 0, 0, false);
		}, b -> {
			this.group = groups.get(i);
			ui.scrollUp(SCROLL);
		}, Ui.tip(this.groups.getOrDefault(groups.get(i), "Others")));
	}

	/** What stands under the list; returns where that has to end. */
	private int foot(Ui ui, Protos p, int x, int bottom) {
		if (this.number != null) {
			bottom -= 16;
			ui.text(x, bottom + 5, "or a number", Grey.DIM);
			ui.field("picker:number", x + 70, bottom + 2, 70, "", 14, "", s -> {
				Long v = Ui.parse(s);

				if (v != null) {
					ui.close();
					this.number.accept(Math.clamp(v, Integer.MIN_VALUE, Integer.MAX_VALUE));
				}
			});
		}

		List<Integer> grades = this.quality < 0 ? List.of() : IntStream.range(0, p.qualities.size()).boxed().filter(q -> real(p.qualities.get(q).name()))
				.filter(q -> !p.qualities.get(q).name().contains("unknown")).sorted(Comparator.comparing(q -> p.qualities.get(q).level())).toList();

		if (this.none == null && grades.size() < 2) {
			return bottom - 2;
		}

		bottom -= 18;

		if (this.none != null) {
			ui.button(x, bottom + 2, 80, this.none, "", () -> {
				this.close.run();
				this.clear.run();
			});
		}

		for (int i = 0; grades.size() > 1 && i < grades.size(); i++) {
			int q = grades.get(i);
			ui.button(x + INNER - (grades.size() - i) * 18, bottom, Icons.grade(p, q), q == this.quality, Names.of(Names.Kind.QUALITY, p.qualities.get(q).name()).getString(),
					() -> this.quality = q);
		}

		return bottom - 2;
	}

	private void things(Ui ui, int x, int top, int bottom, boolean mixed) {
		if (this.shown.isEmpty()) {
			ui.text(x, top + 4, "Nothing is called that", Grey.DIM);
			return;
		}

		if (this.list) {
			ui.rows(SCROLL, x, top, INNER - 4, bottom - top, 12, this.shown.size(), (i, y) -> {
				Entry e = this.shown.get(i);
				ui.add(x, y, INNER - 4, 12, e.name, (g, px, py, hot) -> {
					if (hot) {
						g.fill(px, py, px + INNER - 4, py + 12, 0x60FFFFFF);
					}

					g.text(ui.font, ui.cut(e.name, INNER - 10), px + 3, py + 2, Grey.TEXT, false);
				}, b -> take(e), List.of());
			});
			return;
		}

		// A new kind begins a new row.
		List<List<Entry>> rows = new ArrayList<>();
		int kind = -1;

		for (Entry e : this.shown) {
			if (rows.isEmpty() || rows.getLast().size() == COLUMNS || !mixed && e.row != kind) {
				rows.add(new ArrayList<>());
			}

			kind = e.row;
			rows.getLast().add(e);
		}

		ui.rows(SCROLL, x, top, INNER, bottom - top, 18, rows.size(), (row, y) -> {
			for (int i = 0; i < rows.get(row).size(); i++) {
				Entry e = rows.get(row).get(i);

				if (e.look == null) {
					ui.icon(x + i * 18, y, e.icon, null, e.tip, b -> take(e));
				} else {
					Look look = e.look.get();
					ui.icon(x + i * 18, y, e.icon, look.count, look.enough, look.tip, e.choose::accept);
				}
			}
		});
	}
}
