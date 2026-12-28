package dev.throughput.client.screen;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.render.ItemIcons;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/**
 * What was made and used, built and lost, given off and drawn, over eight spans of time and in all. Everything it shows is an
 * answer of the core to a question; it keeps nothing but what was chosen, and asks for nothing once it is closed.
 */
public final class StatisticsScreen extends Screen {
	private static final int TAB_ROOM = 28;
	private static final int ROW = 19;
	private static final int EDGE = 8;
	/** Lines a graph can hold before nobody can follow them. */
	private static final int MOST_LINES = 8;
	/** Told apart with any colour vision on black. */
	private static final int[] LINES = {0xFFE69F00, 0xFF56B4E9, 0xFF35C48D, 0xFFF0E442, 0xFFE8743B, 0xFFD98CC0, 0xFF6F8DFF, 0xFFDDDDDD};
	private static final int PLAIN_BAR = 0xFF9A9A9A;
	private static final List<String> SPANS = List.of("5s", "1m", "10m", "1h", "10h", "50h", "250h", "1000h", "all");
	private static final List<String> SPAN_NAMES = List.of("5 s", "1 min", "10 min", "1 h", "10 h", "50 h", "250 h", "1000 h", "All");
	private static final int ALL = 8;
	private static final String EVERYWHERE = "all";

	/** {@code left} and {@code right} are what the core calls its two sides; {@code made} and {@code used} what we call them. */
	public enum Tab {
		ITEMS("items", "Items", "made", "Made", "used", "Used"),
		FLUIDS("fluids", "Fluids", "made", "Made", "used", "Used"),
		MACHINES("machines", "Buildings", "built", "Built", "removed", "Removed"),
		POWER("power", "Electricity", "used", "Used by", "given", "Given by"),
		POLLUTION("pollution", "Pollution", "given_off", "Given off by", "taken_in", "Taken in by"),
		KILLS("kills", "Kills", "killed", "Killed", "lost", "Lost"),
		SCIENCE("science", "Science", "done", "Units researched", "", ""),
		IDLE("idle", "Machines standing still", "", "", "", "");

		private final String kind;
		private final String title;
		private final String[] side;
		private final String[] label;

		Tab(String kind, String title, String left, String made, String right, String used) {
			this.kind = kind;
			this.title = title;
			this.side = new String[] {left, right};
			this.label = new String[] {made, used};
		}

		private ItemStack icon() {
			Item i = switch (this) {
			case ITEMS -> Items.IRON_INGOT;
			case FLUIDS -> Items.WATER_BUCKET;
			case MACHINES -> Items.CRAFTER;
			case POWER -> Items.REDSTONE_TORCH;
			case POLLUTION -> Items.CAMPFIRE;
			case KILLS -> Items.IRON_SWORD;
			case SCIENCE -> Items.EXPERIENCE_BOTTLE;
			case IDLE -> Items.CLOCK;
			};
			return new ItemStack(i);
		}

		private int sides() {
			return this == IDLE ? 0 : this.side[1].isEmpty() ? 1 : 2;
		}
	}

	/** One line of a list. What is not there on a side has a sum of 0. */
	private record Row(String name, String quality, String label, double[] sum, double[] rate, double[] total, double[] trend, double[] most) {
		private String key() {
			return this.name + "/" + this.quality;
		}
	}

	/** A machine that stands still for one reason. */
	private record Cause(String text, String item, String fluid, int machines) {
	}

	private record Idle(String name, String surface, int count, int working, int slow, List<Cause> causes) {
	}

	private record Net(int id, String surface, int consumers, int suppliers, JsonObject now) {
		private double get(String k) {
			return this.now.get(k).getAsDouble();
		}
	}

	/** The course of one line, a value a point, in what the lists show a minute (or watts). */
	private record Course(double[][] side) {
	}

	// What was chosen stays for the next time.
	private static Tab tab = Tab.ITEMS;
	private static int span = 2;
	private static String surface = EVERYWHERE;
	private static String quality = "sum";
	private static String search = "";
	private static final Map<Tab, Set<String>> chosen = new EnumMap<>(Tab.class);

	private int left;
	private int top;
	private int wide;
	private int high;
	private List<String> surfaces = List.of(EVERYWHERE);
	private List<String> qualities = List.of("sum", "each");
	private List<Row> rows = List.of();
	private List<Idle> idle = List.of();
	private List<Net> nets = List.of();
	private Set<String> free = Set.of();
	private Map<String, Course> courses = Map.of();
	private double pointTicks = 1;
	private double lastTicks = 1;
	private double ticks;
	private boolean told;
	private String trouble = "";
	/** Answers to questions of before the last change are passed over. */
	private int round;
	private int waiting;
	private int clock;
	private final int[] scrolled = new int[2];

	public StatisticsScreen() {
		super(Component.literal("Statistics"));
	}

	/** Opens on a page of its own choice. */
	public static StatisticsScreen at(Tab which) {
		tab = which;
		return new StatisticsScreen();
	}

	// ---- asking ----

	private static String word(String s) {
		return URLEncoder.encode(s, StandardCharsets.UTF_8);
	}

	private String question() {
		return "kind=" + tab.kind + "&span=" + SPANS.get(span) + "&surface=" + word(surface) + (tab == Tab.ITEMS ? "&quality=" + word(quality) : "");
	}

	private void changed() {
		this.round++;
		this.waiting = 0;
		this.rows = List.of();
		this.idle = List.of();
		this.nets = List.of();
		this.courses = Map.of();
		this.told = false;
		this.scrolled[0] = this.scrolled[1] = 0;
		ask();
	}

	private void ask() {
		if (this.waiting > 0) {
			return;
		}

		int mine = this.round;
		this.waiting++;
		Asking.ask(question(), (told, why) -> {
			if (mine != this.round) {
				return;
			}

			this.waiting--;
			this.trouble = why;

			if (told != null) {
				read(told);
				course();
			}
		});
	}

	/** The lines of the graph, once it is known which are the largest. */
	private void course() {
		List<String> lines = lines();

		if (lines.isEmpty() || span == ALL) {
			this.courses = Map.of();
			return;
		}

		int mine = this.round;
		this.waiting++;
		String names = lines.stream().map(k -> k.substring(0, k.lastIndexOf('/'))).distinct().filter(n -> !odd(n)).map(StatisticsScreen::word).collect(Collectors.joining(","));
		Asking.ask(question() + "&points=1&names=" + names, (told, why) -> {
			if (mine != this.round) {
				return;
			}

			this.waiting--;

			if (told != null) {
				this.pointTicks = told.get("point_ticks").getAsDouble();
				this.lastTicks = told.get("last_point_ticks").getAsDouble();
				Map<String, Course> all = new HashMap<>();

				for (JsonElement e : told.getAsJsonArray("rows")) {
					JsonObject o = e.getAsJsonObject();
					JsonObject points = o.getAsJsonObject("points");
					double[][] side = new double[2][];

					for (int i = 0; i < 2; i++) {
						side[i] = points != null && !tab.side[i].isEmpty() && points.has(tab.side[i]) ? rates(points.getAsJsonArray(tab.side[i])) : new double[0];
					}

					all.put(text(o, "name") + "/" + text(o, "quality"), new Course(side));
				}

				this.courses = all;
			}
		});
	}

	/** Things that are not prototypes and so cannot be asked for by name. */
	private static boolean odd(String name) {
		return tab == Tab.POLLUTION && Set.of("tiles", "trees", "nests").contains(name) || tab == Tab.POWER && name.equals("accumulators");
	}

	private double[] rates(JsonArray a) {
		double[] v = new double[a.size()];
		double unit = tab == Tab.POWER ? 60 : 3600;

		for (int i = 0; i < v.length; i++) {
			v[i] = a.get(i).getAsDouble() * unit / (i == v.length - 1 ? this.lastTicks : this.pointTicks);
		}

		return v;
	}

	private static String text(JsonObject o, String k) {
		return o.has(k) ? o.get(k).getAsString() : "";
	}

	private static double number(JsonObject o, String k) {
		return o.has(k) && !o.get(k).isJsonNull() ? o.get(k).getAsDouble() : 0;
	}

	private void read(JsonObject told) {
		this.told = true;
		this.ticks = number(told, "ticks");

		if (tab == Tab.IDLE) {
			this.idle = told.getAsJsonArray("rows").asList().stream().map(e -> idle(e.getAsJsonObject())).toList();
			return;
		}

		boolean power = tab == Tab.POWER;
		List<Row> all = new ArrayList<>();

		for (JsonElement e : told.getAsJsonArray("rows")) {
			JsonObject o = e.getAsJsonObject();
			Row r = new Row(text(o, "name"), text(o, "quality"), label(text(o, "name"), text(o, "quality")), new double[2], new double[2], new double[2],
					new double[] {Double.NaN, Double.NaN}, new double[2]);

			for (int i = 0; i < tab.sides(); i++) {
				String n = tab.side[i];
				r.rate[i] = number(o, n + (power ? "_w" : "_per_min"));
				r.sum[i] = power ? r.rate[i] : number(o, n);
				r.total[i] = number(o, n + (power ? "_total_j" : "_total"));
				r.most[i] = power ? number(o, i == 0 ? "wanted_w" : "could_give_w") : 0;
				r.trend[i] = o.has(n + "_trend") && !o.get(n + "_trend").isJsonNull() ? o.get(n + "_trend").getAsDouble() : Double.NaN;
			}

			all.add(r);
		}

		this.rows = all;

		if (power) {
			this.free = told.getAsJsonArray("free_power").asList().stream().map(JsonElement::getAsString).collect(Collectors.toSet());
			this.nets = told.getAsJsonArray("networks").asList().stream().map(JsonElement::getAsJsonObject).map(o -> new Net(o.get("net").getAsInt(), text(o, "surface"),
					o.get("consumers").getAsInt(), o.get("suppliers").getAsInt(), o.getAsJsonObject("now"))).toList();
		}
	}

	private static Idle idle(JsonObject o) {
		List<Cause> causes = o.getAsJsonArray("idle").asList().stream().map(JsonElement::getAsJsonObject)
				.map(c -> new Cause(text(c, "cause"), text(c, "item"), text(c, "fluid"), c.get("machines").getAsInt())).toList();
		return new Idle(text(o, "name"), text(o, "surface"), o.get("count").getAsInt(), o.get("working").getAsInt(), o.get("short_of_power").getAsInt(), causes);
	}

	// ---- names and pictures ----

	private static String place(String s) {
		return s.equals(EVERYWHERE) ? "All planets" : Names.of(Names.Kind.SPACE_LOCATION, s).getString();
	}

	private static String label(String name, String quality) {
		String n = switch (tab) {
		case FLUIDS -> Names.of(Names.Kind.FLUID, name).getString();
		case SCIENCE -> Names.of(Names.Kind.TECHNOLOGY, name).getString();
		case ITEMS -> Names.of(Names.Kind.ITEM, name).getString();
		default -> odd(name) ? switch (name) {
		case "tiles" -> "Ground";
		case "trees" -> "Trees";
		case "nests" -> "Nests";
		default -> "Accumulators";
		} : Names.of(Names.Kind.ENTITY, name).getString();
		};
		return quality.isEmpty() || quality.equals("normal") ? n : n + " (" + Names.of(Names.Kind.QUALITY, quality).getString() + ")";
	}

	private static Icons.Icon icon(String name, boolean fluid) {
		if (odd(name) || tab == Tab.SCIENCE) {
			return new Icons.Item(new ItemStack(switch (name) {
			case "tiles" -> Items.GRASS_BLOCK;
			case "trees" -> Items.OAK_SAPLING;
			case "nests" -> Items.SPAWNER;
			case "accumulators" -> Items.REDSTONE_BLOCK;
			default -> Items.EXPERIENCE_BOTTLE;
			}), 0);
		}

		if (fluid || ItemIcons.missing(name)) {
			return Icons.named(name);
		}

		ItemStack s = new ItemStack(Throughput.ITEM);
		s.set(Throughput.SIM_ITEM, name);
		return new Icons.Item(s, 0);
	}

	/** Four figures at most. */
	private static String amount(double v) {
		if (tab == Tab.POWER) {
			return Facts.scaled(v, "W");
		}

		String s = v >= 1e9 ? short3(v / 1e9) + "G" : v >= 1e6 ? short3(v / 1e6) + "M" : v >= 1e4 ? short3(v / 1e3) + "k" : v >= 100 || v == Math.rint(v)
				? String.format(Locale.ROOT, "%.0f", v) : String.format(Locale.ROOT, v >= 1 ? "%.1f" : "%.2f", v);
		return s;
	}

	private static String short3(double v) {
		return String.format(Locale.ROOT, v >= 100 ? "%.0f" : v >= 10 ? "%.1f" : "%.2f", v);
	}

	private static String rate(double v) {
		return tab == Tab.POWER ? amount(v) : amount(v) + "/min";
	}

	// ---- layout ----

	@Override
	protected void init() {
		this.wide = Math.min(this.width - 16, 420);
		this.high = Math.min(this.height - TAB_ROOM - 12, 290);
		this.left = (this.width - this.wide) / 2;
		this.top = (this.height - this.high - TAB_ROOM) / 2 + TAB_ROOM;
		int x = this.left + this.wide - EDGE;

		EditBox find = new EditBox(this.font, x - 86, this.top + 6, 86, 14, Component.literal("Search"));
		find.setHint(Component.literal("Search...").withStyle(EditBox.SEARCH_HINT_STYLE));
		find.setValue(search);
		find.setResponder(s -> {
			search = s;
			this.scrolled[0] = this.scrolled[1] = 0;
		});
		addRenderableWidget(find);
		x -= 90;

		if (tab == Tab.ITEMS) {
			String now = this.qualities.contains(quality) ? quality : "sum";
			addRenderableWidget(CycleButton.<String>builder(q -> Component.literal(q.equals("sum") ? "All qualities" : q.equals("each") ? "By quality"
					: Names.of(Names.Kind.QUALITY, q).getString()), now).withValues(this.qualities).displayOnlyValue().create(x - 80, this.top + 5, 80, 16,
							Component.literal("Quality"), (b, q) -> {
								quality = q;
								changed();
							}));
			x -= 84;
		}

		String here = this.surfaces.contains(surface) ? surface : EVERYWHERE;
		addRenderableWidget(CycleButton.<String>builder(s -> Component.literal(place(s)), here).withValues(this.surfaces).displayOnlyValue().create(x - 84, this.top + 5, 84, 16,
				Component.literal("Planet"), (b, s) -> {
					surface = s;
					changed();
				}));

		if (tab != Tab.IDLE) {
			int each = (this.wide - 2 * EDGE + 2) / SPANS.size();

			for (int i = 0; i < SPANS.size(); i++) {
				int k = i;
				Button b = Button.builder(Component.literal(SPAN_NAMES.get(i)), p -> {
					span = k;
					rebuildWidgets();
					changed();
				}).bounds(this.left + EDGE + i * each, spansAt(), each - 2, 14).build();
				b.active = i != span;
				addRenderableWidget(b);
			}
		}
	}

	private int graphAt() {
		return this.top + (tab == Tab.POWER ? 52 : 35);
	}

	private int graphHigh() {
		return Math.max(36, (this.high - 60) * 3 / 10);
	}

	private int spansAt() {
		return graphAt() + graphHigh() + 3;
	}

	private int listAt() {
		return tab == Tab.IDLE ? this.top + 26 : spansAt() + 18;
	}

	private int fit() {
		return Math.max(1, (this.top + this.high - 7 - listAt()) / ROW);
	}

	private int sideWide() {
		return tab.sides() == 2 ? (this.wide - 2 * EDGE - 6) / 2 : this.wide - 2 * EDGE;
	}

	private int sideAt(int side) {
		return this.left + EDGE + side * (sideWide() + 6);
	}

	@Override
	public void added() {
		super.added();
		Asking.ask("kind=world", (told, why) -> {
			if (told != null) {
				this.surfaces = Stream.concat(Stream.of(EVERYWHERE), told.getAsJsonArray("surfaces").asList().stream().map(JsonElement::getAsString)).distinct().toList();
				this.qualities = Stream.concat(Stream.of("sum", "each"), told.getAsJsonArray("qualities").asList().stream().map(JsonElement::getAsString)
						.filter(q -> !q.contains("unknown"))).toList();

				if (!this.surfaces.contains(surface)) {
					surface = EVERYWHERE;
				}

				rebuildWidgets();
			}

			changed();
		});
	}

	@Override
	public void removed() {
		super.removed();
		Asking.forget();
	}

	@Override
	public void tick() {
		super.tick();

		if (++this.clock % (span == 0 ? 4 : 10) == 0) {
			ask();
		}
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	@Override
	public boolean isInGameUi() {
		return true;
	}

	/** Those the player chose, or else the largest of each side. */
	private List<String> lines() {
		Set<String> mine = chosen.getOrDefault(tab, Set.of());

		if (!mine.isEmpty()) {
			return mine.stream().filter(k -> this.rows.stream().anyMatch(r -> r.key().equals(k))).toList();
		}

		Set<String> out = new LinkedHashSet<>();

		for (int s = 0; s < tab.sides(); s++) {
			shown(s).stream().filter(r -> !odd(r.name)).limit(MOST_LINES / tab.sides()).forEach(r -> out.add(r.key()));
		}

		return List.copyOf(out);
	}

	private List<Row> shown(int side) {
		String wanted = search.strip().toLowerCase(Locale.ROOT);
		return this.rows.stream().filter(r -> r.sum[side] > 0 && r.label.toLowerCase(Locale.ROOT).contains(wanted))
				.sorted(Comparator.comparingDouble((Row r) -> -r.sum[side]).thenComparing(Row::key)).toList();
	}

	private List<Idle> shownIdle() {
		String wanted = search.strip().toLowerCase(Locale.ROOT);
		return this.idle.stream().filter(i -> Names.of(Names.Kind.ENTITY, i.name).getString().toLowerCase(Locale.ROOT).contains(wanted)).toList();
	}

	// ---- drawing ----

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);

		for (Tab t : Tab.values()) {
			if (t != tab) {
				Grey.tab(g, tabAt(t), this.top - TAB_ROOM, t.ordinal(), false, t.icon());
			}
		}

		Grey.panel(g, this.left, this.top, this.wide, this.high);
		Grey.tab(g, tabAt(tab), this.top - TAB_ROOM, tab.ordinal(), true, tab.icon());
		g.text(this.font, tab.title, this.left + EDGE, this.top + 9, Grey.TEXT, false);

		for (Tab t : Tab.values()) {
			if (over(g, tabAt(t), this.top - TAB_ROOM, Grey.TAB_WIDTH, TAB_ROOM)) {
				g.setTooltipForNextFrame(Component.literal(t.title), g.mouseX(), g.mouseY());
			}
		}

		if (tab == Tab.IDLE) {
			drawIdle(g);
			return;
		}

		if (tab == Tab.POWER) {
			drawGauges(g);
		}

		List<String> lines = lines();

		for (int s = 0; s < tab.sides(); s++) {
			drawSide(g, s, lines);
		}
	}

	private int tabAt(Tab t) {
		return this.left + t.ordinal() * (Grey.TAB_WIDTH + 1);
	}

	private static boolean over(GuiGraphicsExtractor g, int x, int y, int w, int h) {
		return g.mouseX() >= x && g.mouseX() < x + w && g.mouseY() >= y && g.mouseY() < y + h;
	}

	private String cut(String s, int w) {
		return this.font.width(s) <= w ? s : this.font.plainSubstrByWidth(s, w - this.font.width("...")) + "...";
	}

	private void right(GuiGraphicsExtractor g, String s, int x, int y, int color) {
		g.text(this.font, s, x - this.font.width(s), y, color, false);
	}

	private void drawSide(GuiGraphicsExtractor g, int side, List<String> lines) {
		int x = sideAt(side);
		int w = sideWide();
		List<Row> all = shown(side);
		double sum = all.stream().mapToDouble(r -> r.rate[side]).sum();
		g.text(this.font, tab.label[side], x, graphAt() - 10, Grey.TEXT, false);

		if (!all.isEmpty() && tab != Tab.FLUIDS && tab != Tab.ITEMS) {
			right(g, rate(sum), x + w, graphAt() - 10, Grey.DIM);
		}

		drawGraph(g, side, x, graphAt(), w, graphHigh(), lines);
		int y = listAt();
		int fit = fit();
		int from = this.scrolled[side] = Math.clamp(this.scrolled[side], 0, Math.max(0, all.size() - fit));
		boolean more = all.size() > fit;
		int rw = more ? w - 8 : w;
		double most = all.isEmpty() ? 1 : all.getFirst().rate[side];

		if (all.isEmpty()) {
			String none = !this.trouble.isEmpty() ? this.trouble : !this.told ? "..." : tab == Tab.POWER && this.free.contains(surface) ? "Free here, and not measured" : "Nothing yet";
			g.text(this.font, cut(none, w), x + 2, y + 4, this.trouble.isEmpty() ? Grey.DIM : Grey.RED, false);
		}

		for (int i = from; i < Math.min(all.size(), from + fit); i++) {
			Row r = all.get(i);
			int at = y + (i - from) * ROW;
			int line = lines.indexOf(r.key());
			boolean hot = over(g, x, at, rw, ROW);

			if (hot) {
				g.fill(x, at, x + rw, at + ROW - 1, 0x60FFFFFF);
			}

			Grey.slot(g, x, at);
			Icons.Icon icon = icon(r.name, tab == Tab.FLUIDS);
			icon.draw(g, this.font, x + 1, at + 1);
			String v = rate(r.rate[side]);
			g.text(this.font, cut(r.label, rw - 26 - this.font.width(v)), x + 21, at + 1, Grey.TEXT, false);
			right(g, v, x + rw - 1, at + 1, Grey.TEXT);
			Grey.bar(g, x + 21, at + 11, rw - 22, 6, r.rate[side] / most, line >= 0 && span != ALL ? LINES[line % LINES.length] : PLAIN_BAR);

			if (hot) {
				tooltip(g, r, side);
			}
		}

		if (more) {
			Grey.scroller(g, x + w - 6, y, fit * ROW - 1, fit, all.size(), from);
		}
	}

	private void tooltip(GuiGraphicsExtractor g, Row r, int side) {
		List<Component> out = new ArrayList<>();
		out.add(Component.literal(r.label));

		for (int i = 0; i < tab.sides(); i++) {
			if (r.sum[i] > 0 || r.total[i] > 0) {
				String v = tab.label[i] + ": " + rate(r.rate[i]);

				if (tab == Tab.POWER) {
					v += (i == 0 ? " of " + amount(r.most[i]) + " wanted" : ", could give " + amount(r.most[i])) + "; " + Facts.scaled(r.total[i], "J") + " in all";
				} else {
					v += ", " + String.format(Locale.ROOT, "%,.0f", r.sum[i]) + " in this time, " + String.format(Locale.ROOT, "%,.0f", r.total[i]) + " in all";
				}

				out.add(grey(v));
			}
		}

		double t = r.trend[side];

		if (!Double.isNaN(t) && span != ALL) {
			out.add(grey(t > 0.98 && t < 1.02 ? "Steady" : String.format(Locale.ROOT, "%s by %.0f%% since the beginning of this time", t < 1 ? "Fell" : "Rose", Math.abs(t - 1) * 100)));
		}

		if (!odd(r.name) && span != ALL) {
			out.add(grey(chosen.getOrDefault(tab, Set.of()).contains(r.key()) ? "Click to take it off the graph" : "Click to see it on the graph"));
		}

		g.setTooltipForNextFrame(this.font, out, Optional.empty(), g.mouseX(), g.mouseY());
	}

	private static Component grey(String s) {
		return Component.literal(s).withStyle(net.minecraft.ChatFormatting.GRAY);
	}

	/** The next 1, 2 or 5 with zeros, so that the scale seldom moves. */
	private static double nice(double v) {
		double unit = Math.pow(10, Math.floor(Math.log10(Math.max(v, 1e-3))));
		return v <= unit ? unit : v <= 2 * unit ? 2 * unit : v <= 5 * unit ? 5 * unit : 10 * unit;
	}

	private void drawGraph(GuiGraphicsExtractor g, int side, int x, int y, int w, int h, List<String> lines) {
		Grey.well(g, x, y, w, h, 0xFF101010);
		int in = w - 2;

		if (span == ALL) {
			String s = "No course over all time";
			g.text(this.font, s, x + (w - this.font.width(s)) / 2, y + h / 2 - 4, 0xFF808080, false);
			return;
		}

		double[][] at = new double[lines.size()][];
		double most = 0;

		for (int k = 0; k < at.length; k++) {
			Course c = this.courses.get(lines.get(k));
			at[k] = c == null ? null : columns(c.side[side], in);

			for (int i = 0; at[k] != null && i < in; i++) {
				most = Math.max(most, at[k][i]);
			}
		}

		double top = nice(most);

		for (int i = 1; i < 4; i++) {
			g.fill(x + 1, y + h * i / 4, x + w - 1, y + h * i / 4 + 1, 0xFF2A2A2A);
		}

		// The largest last, so that it lies on top.
		for (int k = at.length - 1; k >= 0; k--) {
			if (at[k] != null) {
				line(g, x + 1, y + 2, h - 5, at[k], top, LINES[k % LINES.length]);
			}
		}

		if (most > 0) {
			small(g, rate(top), x + 3, y + 3);
		}

		small(g, "-" + SPAN_NAMES.get(span), x + 3, y + h - 8);
		small(g, "now", x + w - 3 - this.font.width("now") * 3 / 4, y + h - 8);
		int c = g.mouseX() - x - 1;

		if (most > 0 && c >= 0 && c < in && over(g, x, y, w, h)) {
			g.fill(x + 1 + c, y + 1, x + 2 + c, y + h - 1, 0x60FFFFFF);
			List<Component> out = new ArrayList<>();
			out.add(Component.literal(ago((in - 1 - c) * this.pointTicks * 300 / in / 60)));

			for (int k = 0; k < at.length; k++) {
				if (at[k] != null && at[k][c] > 0) {
					String key = lines.get(k);
					String label = this.rows.stream().filter(r -> r.key().equals(key)).map(Row::label).findFirst().orElse(key);
					out.add(Component.literal(label + ": " + rate(at[k][c])).withColor(LINES[k % LINES.length] & 0xFFFFFF));
				}
			}

			g.setTooltipForNextFrame(this.font, out, Optional.empty(), g.mouseX(), g.mouseY());
		}
	}

	private static String ago(double s) {
		return s < 1 ? "Now" : s < 120 ? String.format(Locale.ROOT, "%.0f s ago", s) : s < 7200 ? String.format(Locale.ROOT, "%.0f min ago", s / 60)
				: String.format(Locale.ROOT, "%.0f h ago", s / 3600);
	}

	private void small(GuiGraphicsExtractor g, String s, int x, int y) {
		g.pose().pushMatrix();
		g.pose().translate(x, y);
		g.pose().scale(0.75f, 0.75f);
		g.text(this.font, s, 0, 0, 0xFFA0A0A0, true);
		g.pose().popMatrix();
	}

	/** One value a pixel, the newest at the right; -1 where nothing is known. A point of a few ticks has none or many of a thing, so neighbours are taken together. */
	private double[] columns(double[] v, int w) {
		int points = 300;
		int wide = span == 0 ? 30 : span == 1 ? 8 : 1;
		double[] out = new double[w];

		for (int c = 0; c < w; c++) {
			int hi = (int) ((c + 1L) * points / w) - (points - v.length);
			int lo = Math.min((int) ((long) c * points / w) - (points - v.length), hi - wide);
			double sum = 0;
			int n = 0;

			for (int i = Math.max(0, lo); i < Math.min(v.length, hi); i++, n++) {
				sum += v[i];
			}

			out[c] = n == 0 ? -1 : sum / n;
		}

		return out;
	}

	private static void line(GuiGraphicsExtractor g, int x, int y, int h, double[] at, double top, int color) {
		int before = -1;
		int begun = -1;

		// Level stretches are one piece.
		for (int c = 0; c <= at.length; c++) {
			int v = c == at.length || at[c] < 0 ? -1 : y + h - (int) Math.round(at[c] / top * h);

			if (v == before) {
				continue;
			}

			if (before >= 0) {
				g.fill(x + begun, before, x + c, before + 1, color);

				if (v >= 0) {
					g.fill(x + c, Math.min(before, v), x + c + 1, Math.max(before, v) + 1, color);
				}
			}

			before = v;
			begun = c;
		}
	}

	/** The largest network: what it gets, how much more there could be, and what is stored. */
	private void drawGauges(GuiGraphicsExtractor g) {
		int y = this.top + 26;
		Net n = this.nets.isEmpty() ? null : this.nets.getFirst();

		if (n == null || this.free.contains(surface)) {
			g.text(this.font, this.free.contains(surface) ? "Electricity on " + place(surface) + " is free, as it was imported, and not measured" : this.told ? "No electric network here" : "",
					this.left + EDGE, y + 2, Grey.DIM, false);
			return;
		}

		int w = (this.wide - 2 * EDGE - 12) / 3;
		double met = n.get("satisfaction");
		double could = n.get("could_give_w");
		double given = n.get("solar_w") + n.get("generated_w");
		double room = n.get("capacity_j");
		gauge(g, 0, w, "Satisfied", met, String.format(Locale.ROOT, "%.0f%%", met * 100), met > 0.999 ? 0xFF5FBF3F : met > 0.5 ? 0xFFE0A030 : 0xFFC03028,
				"It gets " + Facts.scaled(n.get("used_w"), "W") + " of the " + Facts.scaled(n.get("wanted_w"), "W") + " it wants", n);
		gauge(g, 1, w, "In use", could == 0 ? 0 : given / could, Facts.scaled(given, "W"), 0xFF56B4E9,
				"Its generators give " + Facts.scaled(given, "W") + " and could give " + Facts.scaled(could, "W"), n);
		gauge(g, 2, w, "Stored", room == 0 ? 0 : n.get("stored_j") / room, room == 0 ? "none" : Facts.scaled(n.get("stored_j"), "J"), 0xFFE69F00,
				room == 0 ? "It has no accumulators" : "Its accumulators hold " + Facts.scaled(n.get("stored_j"), "J") + " of " + Facts.scaled(room, "J"), n);
	}

	private void gauge(GuiGraphicsExtractor g, int i, int w, String label, double full, String value, int color, String tip, Net n) {
		int x = this.left + EDGE + i * (w + 6);
		int y = this.top + 25;
		g.text(this.font, label, x, y, Grey.TEXT, false);
		right(g, value, x + w, y, Grey.TEXT);
		Grey.bar(g, x, y + 9, w, 6, full, color);

		if (over(g, x, y, w, 16)) {
			g.setTooltipForNextFrame(this.font, List.of(Component.literal(tip), grey("Network " + n.id + " on " + place(n.surface) + ", the largest" + (surface.equals(EVERYWHERE) ? "" : " here")),
					grey(String.format(Locale.ROOT, "%,d machines use it, %,d feed it", n.consumers, n.suppliers))), Optional.empty(), g.mouseX(), g.mouseY());
		}
	}

	private static String reason(Cause c) {
		String what = !c.item.isEmpty() ? " " + Names.of(Names.Kind.ITEM, c.item).getString() : !c.fluid.isEmpty() ? " " + Names.of(Names.Kind.FLUID, c.fluid).getString() : "";
		String text = c.text.replace('-', ' ');
		return Character.toUpperCase(text.charAt(0)) + text.substring(1) + what;
	}

	private void drawIdle(GuiGraphicsExtractor g) {
		List<Idle> all = shownIdle();
		int x = sideAt(0);
		int w = sideWide();
		int y = listAt();
		int fit = fit();
		int from = this.scrolled[0] = Math.clamp(this.scrolled[0], 0, Math.max(0, all.size() - fit));
		int rw = all.size() > fit ? w - 8 : w;

		if (all.isEmpty()) {
			g.text(this.font, this.trouble.isEmpty() ? this.told ? "No machines" : "..." : this.trouble, x + 2, y + 4, Grey.DIM, false);
		}

		for (int i = from; i < Math.min(all.size(), from + fit); i++) {
			Idle r = all.get(i);
			int at = y + (i - from) * ROW;
			boolean hot = over(g, x, at, rw, ROW);

			if (hot) {
				g.fill(x, at, x + rw, at + ROW - 1, 0x60FFFFFF);
			}

			Grey.slot(g, x, at);
			icon(r.name, false).draw(g, this.font, x + 1, at + 1);
			int half = Math.min(170, rw / 2 - 20);
			String v = r.working + " of " + r.count;
			g.text(this.font, cut(Names.of(Names.Kind.ENTITY, r.name).getString() + (surface.equals(EVERYWHERE) ? ", " + place(r.surface) : ""), half - 6 - this.font.width(v)),
					x + 21, at + 1, Grey.TEXT, false);
			right(g, v, x + 21 + half, at + 1, Grey.TEXT);
			Grey.bar(g, x + 21, at + 11, half, 6, (double) r.working / r.count, 0xFF5FBF3F);
			int cx = x + 21 + half + 8;

			for (Cause c : r.causes) {
				String n = String.format(Locale.ROOT, "%,d", c.machines);
				String s = c.item.isEmpty() && c.fluid.isEmpty() ? reason(c) + " " + n : n;
				boolean pictured = !c.item.isEmpty() || !c.fluid.isEmpty();
				int need = this.font.width(s) + (pictured ? 19 : 0) + 6;

				if (cx + need > x + rw) {
					g.text(this.font, "...", cx, at + 5, Grey.DIM, false);
					break;
				}

				if (pictured) {
					icon(c.item.isEmpty() ? c.fluid : c.item, c.item.isEmpty()).draw(g, this.font, cx, at + 1);
					cx += 18;
				}

				g.text(this.font, s, cx, at + 5, Grey.TEXT, false);
				cx += this.font.width(s) + 7;
			}

			if (hot) {
				List<Component> out = new ArrayList<>();
				out.add(Component.literal(Names.of(Names.Kind.ENTITY, r.name).getString() + " on " + place(r.surface)));
				out.add(grey(String.format(Locale.ROOT, "%,d of %,d are at work", r.working, r.count)));

				if (r.slow > 0) {
					out.add(grey(String.format(Locale.ROOT, "%,d of them slower for want of electricity", r.slow)));
				}

				r.causes.stream().limit(12).forEach(c -> out.add(grey(String.format(Locale.ROOT, "%,d: ", c.machines) + reason(c))));
				g.setTooltipForNextFrame(this.font, out, Optional.empty(), g.mouseX(), g.mouseY());
			}
		}

		if (all.size() > fit) {
			Grey.scroller(g, x + w - 6, y, fit * ROW - 1, fit, all.size(), from);
		}
	}

	// ---- input ----

	public void open(Tab t) {
		tab = t;
		rebuildWidgets();
		changed();
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		for (Tab t : Tab.values()) {
			if (event.x() >= tabAt(t) && event.x() < tabAt(t) + Grey.TAB_WIDTH && event.y() >= this.top - TAB_ROOM && event.y() < this.top) {
				if (t != tab) {
					Button.playButtonClickSound(this.minecraft.getSoundManager());
					open(t);
				}

				return true;
			}
		}

		if (super.mouseClicked(event, doubleClick)) {
			return true;
		}

		clearFocus();
		int side = sideUnder(event.x(), event.y());
		int i = side < 0 ? -1 : ((int) event.y() - listAt()) / ROW + this.scrolled[side];

		if (tab != Tab.IDLE && i >= 0 && i < shown(side).size()) {
			toggle(shown(side).get(i));
			return true;
		}

		return false;
	}

	private void toggle(Row r) {
		Set<String> mine = chosen.computeIfAbsent(tab, k -> new LinkedHashSet<>());

		if (odd(r.name) || !mine.contains(r.key()) && mine.size() >= MOST_LINES) {
			return;
		}

		if (!mine.remove(r.key())) {
			mine.add(r.key());
		}

		course();
	}

	/** Which list the mouse is over, or -1. */
	private int sideUnder(double x, double y) {
		for (int s = 0; s < Math.max(1, tab.sides()); s++) {
			if (x >= sideAt(s) && x < sideAt(s) + sideWide() && y >= listAt() && y < listAt() + fit() * ROW) {
				return s;
			}
		}

		return -1;
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		int s = sideUnder(x, y);

		if (s >= 0) {
			this.scrolled[s] -= (int) Math.signum(scrollY);
			return true;
		}

		return super.mouseScrolled(x, y, scrollX, scrollY);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (super.keyPressed(event)) {
			return true;
		}

		if (getFocused() instanceof EditBox || !dev.throughput.client.Interaction.STATISTICS.matches(event)) {
			return false;
		}

		onClose();
		return true;
	}

	/** For tests: whether the core has answered, and with a graph if one is due. */
	public boolean ready() {
		return this.told && (tab == Tab.IDLE || span == ALL || lines().isEmpty() || !this.courses.isEmpty());
	}

	/** For tests: how many lines each side has. */
	public int[] lengths() {
		return tab == Tab.IDLE ? new int[] {this.idle.size()} : new int[] {shown(0).size(), tab.sides() > 1 ? shown(1).size() : 0};
	}
}
