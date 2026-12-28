package dev.throughput.client.screen;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.Window;
import com.mojang.blaze3d.platform.cursor.CursorTypes;
import dev.throughput.Names;
import dev.throughput.client.Interaction;
import dev.throughput.mixin.client.GuiGraphicsAccessor;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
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
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.screen.v1.ScreenEvents;
import net.fabricmc.fabric.api.client.screen.v1.ScreenKeyboardEvents;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.client.MouseHandler;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.util.FormattedCharSequence;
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
	/** Above the graphs. */
	private static final int HEAD = 52;
	/** For the line of help below the lists. */
	private static final int BOTTOM = 14;
	/** Rows of a list there should be room for; for them the panel gets smaller than the rest of the menu. */
	private static final int ROWS = 8;
	/** Every two of them told apart by all kinds of colour vision on the black of the graph: at least 10 apart (OKLab x 100) with one missing, 18 with none. */
	private static final int[] LINES = {0xFFC79A00, 0xFF14A2FD, 0xFF03DE85, 0xFFFFEC00, 0xFFF057B4, 0xFF258662, 0xFFD7B9FF, 0xFFDE3609, 0xFF8B58E9, 0xFF85FFFF};
	private static final int PLAIN_BAR = 0xFF9A9A9A;
	private static final List<String> SPANS = List.of("5s", "1m", "10m", "1h", "10h", "50h", "250h", "1000h", "all");
	private static final List<String> SPAN_NAMES = List.of("5 s", "1 min", "10 min", "1 h", "10 h", "50 h", "250 h", "1000 h", "All");
	private static final double[] TICKS = {300, 3600, 36_000, 216_000, 2_160_000, 10_800_000, 54_000_000, 216_000_000};
	private static final int ALL = 8;
	/** That the core keeps of a span. */
	private static final int POINTS = 300;
	private static final String EVERYWHERE = "all";

	/** {@code left} and {@code right} are what the core calls its two sides; {@code made} and {@code used} what we call them. */
	public enum Tab {
		ITEMS("items", "Items", "made", "Production", "used", "Consumption"),
		FLUIDS("fluids", "Fluids", "made", "Production", "used", "Consumption"),
		MACHINES("machines", "Buildings", "built", "Built", "removed", "Removed"),
		POLLUTION("pollution", "Pollution", "given_off", "Given off by", "taken_in", "Taken in by"),
		KILLS("kills", "Kills", "killed", "Killed", "lost", "Lost"),
		POWER("power", "Electricity", "used", "Consumption", "given", "Production"),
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
	private record Cause(String text, String item, String fluid, int machines, int x, int z) {
	}

	private record Idle(String name, String surface, int count, int working, int slow, List<Cause> causes) {
	}

	private record Net(int id, String surface, int x, int z, int consumers, int suppliers, JsonObject now) {
		private double get(String k) {
			return this.now.get(k).getAsDouble();
		}

		private boolean wants() {
			return get("wanted_w") > 0 && get("satisfaction") < 0.995;
		}
	}

	// What was chosen stays for the next time.
	private static Tab tab = Tab.ITEMS;
	private static int span = 2;
	private static String surface = EVERYWHERE;
	/** The planet the player stood on when it was last opened: another one is shown first when they have moved on. */
	private static String stood = "";
	private static String quality = "sum";
	private static final Map<Tab, Set<String>> chosen = new EnumMap<>(Tab.class);
	/** The last colour of every line there has been. */
	private static final Map<Tab, Map<String, Integer>> painted = new EnumMap<>(Tab.class);

	/** The only network looked at, or -1. */
	private int net = -1;
	private String search = "";
	/** What it was opened over, and goes back to. */
	private @Nullable AbstractContainerScreen<?> over;
	/** Those that get less than they want, as of when all were looked at, the worst off first. */
	private List<Integer> wanting = List.of();

	/** How much smaller than the menu's all this is drawn, and the room there is, in our own pixels. */
	private float scale = 1;
	private int roomWide;
	private int roomHigh;
	/** What the game draws with: for what is not ours, such as the box beside the pointer. */
	private @Nullable GuiGraphicsExtractor game;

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
	private final Graph[] graphs = {new Graph(), new Graph()};
	/** Ticks from edge to edge of the graphs, and whether there was a world before that. */
	private double across = 1;
	private boolean before;
	/** Ticks of the span that there are figures for. */
	private double known;
	/** Of a line in the graph, by its row. */
	private Map<String, Integer> colors = Map.of();
	private boolean drawn;
	private boolean told;
	private String trouble = "";
	/** Answers to questions of before the last change are passed over. */
	private int round;
	private int waiting;
	private int clock;
	private final int[] scrolled = new int[2];
	private List<Dropdown<?>> choices = List.of();
	private final Map<AbstractWidget, String> tips = new HashMap<>();
	/** The row under the mouse as of the last frame. */
	private String pointed = "";

	public StatisticsScreen() {
		super(Component.literal("Statistics"));
	}

	/** The key opens them from our own menus too, and closing them leads back there. */
	static void register() {
		ScreenEvents.AFTER_INIT.register((mc, screen, w, h) -> {
			if (screen instanceof AbstractContainerScreen<?> s && screen instanceof Ui.Typed typed) {
				ScreenKeyboardEvents.allowKeyPress(screen).register((x, key) -> {
					if (!Interaction.STATISTICS.matches(key) || typed.typing() || !answered()) {
						return true;
					}

					StatisticsScreen over = new StatisticsScreen();
					over.over = s;
					mc.gui.setScreen(over);
					return false;
				});
			}
		});
	}

	@Override
	public void onClose() {
		// The machine may be gone by now, and its menu with it.
		boolean back = this.over != null && this.minecraft.player != null && this.minecraft.player.containerMenu == this.over.getMenu();
		this.minecraft.gui.setScreen(back ? this.over : null);
	}

	/** Whether the server this player is on has a factory to ask. */
	public static boolean answered() {
		return Asking.possible();
	}

	/** Opens on a page of its own choice, whatever was looked at last. */
	public static StatisticsScreen at(Tab which) {
		tab = which;
		return new StatisticsScreen();
	}

	/** The electricity of one network alone. */
	public static StatisticsScreen network(int net) {
		StatisticsScreen s = at(Tab.POWER);
		s.net = net;
		return s;
	}

	/** On a page with only what is called {@code words} in it, as if they had been typed into the search. */
	public static StatisticsScreen find(Tab which, String words) {
		StatisticsScreen s = at(which);
		s.search = words;
		return s;
	}

	/** Shows it in place of whatever is open; a machine's own screen is closed as the game wants it. */
	public void show() {
		Minecraft mc = Minecraft.getInstance();

		if (mc.gui.screen() instanceof AbstractContainerScreen<?> && mc.player != null) {
			mc.player.closeContainer();
		}

		mc.gui.setScreen(this);
	}

	// ---- asking ----

	private static String word(String s) {
		return URLEncoder.encode(s, StandardCharsets.UTF_8);
	}

	private String question() {
		return "kind=" + tab.kind + "&span=" + SPANS.get(span) + "&surface=" + word(alone() ? EVERYWHERE : surface) + (alone() ? "&net=" + this.net : "") + (tab == Tab.ITEMS ? "&quality=" + word(quality) : "");
	}

	private boolean alone() {
		return tab == Tab.POWER && this.net >= 0;
	}

	private void changed() {
		this.round++;
		this.waiting = 0;
		this.rows = List.of();
		this.idle = List.of();
		this.nets = List.of();
		this.colors = Map.of();
		this.drawn = false;
		this.graphs[0].clear();
		this.graphs[1].clear();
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

		if (lines.isEmpty()) {
			this.drawn = true;
			this.graphs[0].clear();
			this.graphs[1].clear();
			this.colors = Map.of();
			return;
		}

		int mine = this.round;
		this.waiting++;
		String names = lines.stream().map(k -> k.substring(0, k.lastIndexOf('/'))).distinct().map(StatisticsScreen::word).collect(Collectors.joining(","));
		Asking.ask(question() + "&points=1&names=" + names, (told, why) -> {
			if (mine != this.round) {
				return;
			}

			this.waiting--;

			if (told != null) {
				draw(told, lines);
			}
		});
	}

	private void draw(JsonObject told, List<String> lines) {
		double step = told.get("point_ticks").getAsDouble();
		double first = told.get("first_point_ticks").getAsDouble();
		double last = told.get("last_point_ticks").getAsDouble();
		this.across = span == ALL ? Math.max(1, Math.min(told.get("tick").getAsDouble(), POINTS * step)) : TICKS[span];
		this.before = told.get("age_before").getAsDouble() > 0;
		Map<String, JsonObject> points = new HashMap<>();
		Map<String, Integer> colors = new HashMap<>();

		for (JsonElement e : told.getAsJsonArray("rows")) {
			JsonObject o = e.getAsJsonObject();

			if (o.has("points")) {
				points.put(text(o, "name") + "/" + text(o, "quality"), o.getAsJsonObject("points"));
			}
		}

		// A line keeps its colour while others come and go, and has it again the next time.
		Map<String, Integer> had = painted.computeIfAbsent(tab, t -> new HashMap<>());
		lines.stream().filter(this.colors::containsKey).forEach(k -> colors.put(k, this.colors.get(k)));
		lines.forEach(k -> {
			Integer c = had.get(k);

			if (c != null && !colors.containsKey(k) && !colors.containsValue(c)) {
				colors.put(k, c);
			}
		});
		// One that nobody had yet, if there is such a one.
		lines.forEach(k -> colors.computeIfAbsent(k, x -> Arrays.stream(LINES).filter(c -> !had.containsValue(c) && !colors.containsValue(c)).findFirst()
				.orElseGet(() -> Arrays.stream(LINES).filter(c -> !colors.containsValue(c)).findFirst().orElse(LINES[0]))));
		had.putAll(colors);

		for (int s = 0; s < tab.sides(); s++) {
			List<Graph.Line> all = new ArrayList<>();

			for (Row r : shown(s)) {
				JsonObject p = colors.containsKey(r.key()) ? points.get(r.key()) : null;

				if (p != null && p.has(tab.side[s])) {
					all.add(new Graph.Line(colors.get(r.key()), r.label, rates(p.getAsJsonArray(tab.side[s]), tab == Tab.POWER ? 60 : 3600, first, step, last)));
				}
			}

			this.graphs[s].set(told.get("tick").getAsDouble(), step, last, this.across, step < 12 ? 30 : step < 120 ? 8 : 1, all);
		}

		this.colors = colors;
		this.drawn = true;
	}

	/** Things that are not prototypes. */
	private static boolean odd(String name) {
		return tab == Tab.POLLUTION && Set.of("tiles", "trees", "nests").contains(name) || tab == Tab.POWER && name.equals("accumulators");
	}

	/** What went on in each point, by the time that it really stands for; a point alone is the last. */
	static double[] rates(JsonArray a, double unit, double first, double step, double last) {
		double[] v = new double[a.size()];

		for (int i = 0; i < v.length; i++) {
			v[i] = a.get(i).getAsDouble() * unit / (i == v.length - 1 ? last : i == 0 ? first : step);
		}

		return v;
	}

	/** What the left edge of the graph stands for. */
	private String since() {
		if (span != ALL) {
			return "-" + SPAN_NAMES.get(span);
		}

		double s = this.across / 60;
		String ago = s < 100 ? String.format(Locale.ROOT, "-%.0f s", s) : s < 6000 ? String.format(Locale.ROOT, "-%.0f min", s / 60) : String.format(Locale.ROOT, "-%.0f h", s / 3600);
		return ago + (this.before ? ", when it was imported" : ", the beginning");
	}

	private static String text(JsonObject o, String k) {
		return o.has(k) ? o.get(k).getAsString() : "";
	}

	private static double number(JsonObject o, String k) {
		return o.has(k) && !o.get(k).isJsonNull() ? o.get(k).getAsDouble() : 0;
	}

	private void read(JsonObject told) {
		this.told = true;

		if (tab == Tab.IDLE) {
			this.idle = told.getAsJsonArray("rows").asList().stream().map(e -> idle(e.getAsJsonObject())).toList();
			return;
		}

		this.known = told.get("ticks").getAsDouble();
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
					Scale.block(o.getAsJsonArray("example").get(0).getAsInt()), Scale.block(o.getAsJsonArray("example").get(1).getAsInt()),
					o.get("consumers").getAsInt(), o.get("suppliers").getAsInt(), o.getAsJsonObject("now"))).toList();

			if (!alone()) {
				this.wanting = this.nets.stream().filter(Net::wants).sorted(Comparator.comparingDouble((Net n) -> n.get("used_w") - n.get("wanted_w")).thenComparing(Net::id)).map(Net::id).toList();
			}
		}
	}

	private static Idle idle(JsonObject o) {
		List<Cause> causes = o.getAsJsonArray("idle").asList().stream().map(JsonElement::getAsJsonObject)
				.map(c -> new Cause(text(c, "cause"), text(c, "item"), text(c, "fluid"), c.get("machines").getAsInt(),
						Scale.block(c.getAsJsonArray("example").get(0).getAsInt()), Scale.block(c.getAsJsonArray("example").get(1).getAsInt()))).toList();
		return new Idle(text(o, "name"), text(o, "surface"), o.get("count").getAsInt(), o.get("working").getAsInt(), o.get("short_of_power").getAsInt(), causes);
	}

	// ---- names and pictures ----

	private String place(String s) {
		if (s.equals(EVERYWHERE)) {
			return "All planets";
		}

		String name = Names.surface(s).getString();
		// One of the game's worlds may have machines at several heights, each with a surface of its own.
		return !height(s).isEmpty() && this.surfaces.stream().anyMatch(o -> !o.equals(s) && world(o).equals(world(s))) ? name + ", y " + height(s) : name;
	}

	/** Of a surface in one of the game's own worlds that world, else nothing. */
	private static String world(String surface) {
		int at = surface.lastIndexOf('@');
		return at >= 0 ? surface.substring(0, at) : surface.indexOf(':') >= 0 ? surface : "";
	}

	/** Nothing for a planet, and for a world that is a surface as it is: there it is as high as the ground. */
	private static String height(String surface) {
		int at = surface.lastIndexOf('@');
		return at < 0 ? "" : surface.substring(at + 1);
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

	private static Icons.Icon icon(String name) {
		if (odd(name) || tab == Tab.SCIENCE) {
			return new Icons.Item(new ItemStack(switch (name) {
			case "tiles" -> Items.GRASS_BLOCK;
			case "trees" -> Items.OAK_SAPLING;
			case "nests" -> Items.SPAWNER;
			case "accumulators" -> Items.REDSTONE_BLOCK;
			default -> Items.EXPERIENCE_BOTTLE;
			}), 0);
		}

		return Icons.named(name);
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

	/** Of what happens one by one, how many there were says more than how many a minute. */
	private static boolean counted() {
		return tab == Tab.MACHINES || tab == Tab.KILLS;
	}

	/** Since the beginning one wants to know how much, else how fast. */
	private static String shown(Row r, int side) {
		return span == ALL ? whole(r.total[side]) : counted() ? amount(r.sum[side]) : rate(r.rate[side]);
	}

	private static String whole(double v) {
		return tab == Tab.POWER ? Facts.scaled(v, "J") : amount(v);
	}

	private static String rate(double v) {
		return tab == Tab.POWER ? amount(v) : amount(v) + "/min";
	}

	// ---- layout ----

	@Override
	protected void init() {
		measure();
		this.wide = Math.min(this.roomWide - 16, Math.max(420, Math.min(720, this.roomWide * 5 / 6)));
		this.high = highOf(this.roomHigh);
		this.left = (this.roomWide - this.wide) / 2;
		this.top = (this.roomHigh - this.high - TAB_ROOM) / 2 + TAB_ROOM;
		int right = this.left + this.wide - EDGE;
		this.tips.clear();
		this.tips.put(addRenderableWidget(Button.builder(Component.literal("x"), b -> onClose()).bounds(right - 14, this.top + 5, 14, 14).build()), "Close");
		EditBox find = new EditBox(this.font, right - 14 - 4 - 90, this.top + 5, 90, 14, Component.literal("Search"));
		find.setHint(Component.literal("Search...").withStyle(EditBox.SEARCH_HINT_STYLE));
		find.setValue(this.search);
		find.setResponder(s -> {
			this.search = s;
			this.scrolled[0] = this.scrolled[1] = 0;
		});
		addRenderableWidget(find);
		int x = this.left + EDGE;

		if (tab != Tab.IDLE) {
			for (int i = 0; i < SPANS.size(); i++) {
				int k = i;
				int w = this.font.width(SPANS.get(i)) + 8;
				Button b = Button.builder(Component.literal(i == ALL ? "All" : SPANS.get(i)), p -> {
					span = k;
					rebuildWidgets();
					changed();
				}).bounds(x, this.top + 23, w, 14).build();
				this.tips.put(b, i == ALL ? "Since the beginning" : "The last " + SPAN_NAMES.get(i));
				b.active = i != span;
				addRenderableWidget(b);
				x += w + 1;
			}
		}

		List<Dropdown<?>> all = new ArrayList<>();
		int room = right - x - 5;
		int each = Math.min(110, tab == Tab.ITEMS ? (room - 3) / 2 : room);
		String here = this.surfaces.contains(surface) ? surface : EVERYWHERE;
		all.add(new Dropdown<>(right - each, this.top + 23, each, 14, "Which planet or platform", this.surfaces, here, this::place, s -> {
			surface = s;
			this.net = -1;
			rebuildWidgets();
			changed();
		}));

		if (tab == Tab.ITEMS) {
			String now = this.qualities.contains(quality) ? quality : "sum";
			all.add(new Dropdown<>(right - 2 * each - 3, this.top + 23, each, 14, "Which quality", this.qualities, now,
					q -> q.equals("sum") ? "All qualities" : q.equals("each") ? "Each by itself" : Names.of(Names.Kind.QUALITY, q).getString(), q -> {
						quality = q;
						rebuildWidgets();
						changed();
					}));
		}

		this.choices = all;
		all.forEach(d -> this.tips.put(addRenderableWidget(d.button), d.tip));
	}

	/** The largest scale at which the lists are long enough, but none at which the writing is hard to read. */
	private void measure() {
		Window window = this.minecraft.getWindow();
		int all = Math.max(1, window.getGuiScale());
		int least = Math.max(window.getPixelDensity() > 1.5f ? 3 : 2, Math.round(window.getHeight() / 450f));
		int own = all;

		while (own > least && rowsOf(highOf(this.height * all / own)) < ROWS) {
			own--;
		}

		this.scale = (float) own / all;
		this.roomWide = this.width * all / own;
		this.roomHigh = this.height * all / own;
	}

	/** Of a panel in a room so high: four fifths of it, or more if the lists need that. */
	private static int highOf(int room) {
		return Math.min(room - TAB_ROOM - 12, Math.max(360, Math.min(560, room * 4 / 5)));
	}

	private static int rowsOf(int high) {
		return (high - HEAD - graphOf(high) - 11 - BOTTOM) / ROW;
	}

	/** What the lists leave of the height, but never less than a good fourth nor more than a good third. */
	private static int graphOf(int high) {
		return Math.max(40, Math.clamp(high - HEAD - 11 - BOTTOM - ROWS * ROW, high * 28 / 100, high * 38 / 100));
	}

	private int graphAt() {
		return this.top + HEAD + (tab == Tab.POWER ? 18 : 0);
	}

	private int graphHigh() {
		int h = graphOf(this.high);
		// What is left over below the last whole row.
		return h + Math.max(0, this.top + this.high - BOTTOM - graphAt() - h - 11) % ROW;
	}

	private int listAt() {
		return tab == Tab.IDLE ? this.top + 42 : graphAt() + graphHigh() + 11;
	}

	private int fit() {
		return Math.max(1, (this.top + this.high - BOTTOM - listAt()) / ROW);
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
				List<String> known = told.getAsJsonArray("surfaces").asList().stream().map(JsonElement::getAsString).toList();
				this.surfaces = Stream.concat(Stream.of(EVERYWHERE), known.stream()).distinct().toList();
				this.qualities = Stream.concat(Stream.of("sum", "each"), told.getAsJsonArray("qualities").asList().stream().map(JsonElement::getAsString)
						.filter(q -> !q.contains("unknown"))).toList();
				int at = this.minecraft.level == null ? -1 : Surfaces.of(this.minecraft.level);
				String here = at >= 0 && at < known.size() ? known.get(at) : "";

				if (!here.isEmpty() && !here.equals(stood)) {
					surface = here;
				}

				stood = here;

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

	/** As many as one can follow in a graph of this size. */
	private int mostLines() {
		return graphHigh() * this.scale * this.minecraft.getWindow().getGuiScale() < 250 ? 6 : LINES.length;
	}

	/** Those the player chose, or else the largest of each side. */
	private List<String> lines() {
		Set<String> mine = chosen.getOrDefault(tab, Set.of());

		if (!mine.isEmpty()) {
			return mine.stream().filter(k -> this.rows.stream().anyMatch(r -> r.key().equals(k))).toList();
		}

		// By turns, for a side with few lines leaves its room to the other.
		Set<String> out = new LinkedHashSet<>();
		List<List<Row>> all = IntStream.range(0, tab.sides()).mapToObj(this::shown).toList();
		int most = mostLines();

		for (int i = 0; i < most; i++) {
			for (List<Row> side : all) {
				if (i < side.size() && out.size() < most) {
					out.add(side.get(i).key());
				}
			}
		}

		return List.copyOf(out);
	}

	private List<Row> shown(int side) {
		String wanted = this.search.strip().toLowerCase(Locale.ROOT);
		return this.rows.stream().filter(r -> r.sum[side] > 0 && r.label.toLowerCase(Locale.ROOT).contains(wanted))
				.sorted(Comparator.comparingDouble((Row r) -> -r.sum[side]).thenComparing(Row::key)).toList();
	}

	private List<Idle> shownIdle() {
		String wanted = this.search.strip().toLowerCase(Locale.ROOT);
		return this.idle.stream().filter(i -> Names.of(Names.Kind.ENTITY, i.name).getString().toLowerCase(Locale.ROOT).contains(wanted)).toList();
	}

	// ---- drawing ----

	@Override
	public void extractBackground(GuiGraphicsExtractor all) {
		super.extractBackground(all);
		GuiGraphicsExtractor g = own(all);

		for (Tab t : Tab.values()) {
			if (t != tab) {
				Grey.tab(g, tabAt(t), this.top - TAB_ROOM, t.ordinal(), false, t.icon());
			}
		}

		Grey.panel(g, this.left, this.top, this.wide, this.high);
		Grey.tab(g, tabAt(tab), this.top - TAB_ROOM, tab.ordinal(), true, tab.icon());
		g.text(this.font, tab.title, this.left + EDGE, this.top + 9, Grey.TEXT, false);

		if (alone()) {
			drawLink(g, only(), onlyAt(), "Back to all networks");
		}

		if (!next().isEmpty()) {
			drawLink(g, next(), nextAt(), alone() ? "The next network that gets less than it wants" : "Look at them one by one, the worst off first");
		}

		for (Tab t : Tab.values()) {
			if (over(g, tabAt(t), this.top - TAB_ROOM, Grey.TAB_WIDTH, TAB_ROOM)) {
				tip(List.of(Component.literal(t.title)));
			}
		}

		if (tab == Tab.IDLE) {
			drawIdle(g);
			return;
		}

		if (tab == Tab.POWER) {
			drawGauges(g);
		}

		String now = "";

		for (int s = 0; s < tab.sides(); s++) {
			String hot = drawSide(g, s);
			now = hot.isEmpty() ? now : hot;
		}

		this.pointed = now;

		if (!this.colors.isEmpty()) {
			String hint = alone() && !this.nets.isEmpty() ? where(this.nets.getFirst()) : chosen.getOrDefault(tab, Set.of()).isEmpty() ? "Click a row: only its line. Right click: all but its line." : "Click a row: add its line or take it off.";
			Graph.small(g, this.font, hint, this.left + EDGE, this.top + this.high - 12, Grey.DIM, false);
		}
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor all) {
		GuiGraphicsExtractor g = own(all);
		super.extractRenderState(g);
		this.choices.forEach(d -> d.draw(g));

		for (GuiEventListener c : children()) {
			if (c instanceof AbstractWidget w && w.isHovered() && !covered()) {
				all.requestCursor(w instanceof EditBox ? CursorTypes.IBEAM : w.active ? CursorTypes.POINTING_HAND : CursorTypes.ARROW);
				String tip = this.tips.get(w);

				if (tip != null) {
					tip(List.of(Component.literal(tip)));
				}
			}
		}
	}

	/** Draws in our pixels, with the mouse where it is in them. */
	private GuiGraphicsExtractor own(GuiGraphicsExtractor all) {
		this.game = all;
		MouseHandler mouse = this.minecraft.mouseHandler;
		Window window = this.minecraft.getWindow();
		GuiGraphicsExtractor g = new GuiGraphicsExtractor(this.minecraft, ((GuiGraphicsAccessor) all).throughput$state(),
				(int) Math.floor(mouse.getScaledXPos(window) / this.scale), (int) Math.floor(mouse.getScaledYPos(window) / this.scale));
		g.pose().scale(this.scale, this.scale);
		return g;
	}

	/** The box beside the pointer, in the game's own size. */
	private void tip(List<Component> lines) {
		this.game.setTooltipForNextFrame(this.font, lines, Optional.empty(), this.game.mouseX(), this.game.mouseY());
	}

	private MouseButtonEvent own(MouseButtonEvent e) {
		return new MouseButtonEvent(e.x() / this.scale, e.y() / this.scale, e.buttonInfo());
	}

	@Override
	public boolean mouseReleased(MouseButtonEvent event) {
		return super.mouseReleased(own(event));
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		return super.mouseDragged(own(event), dx / this.scale, dy / this.scale);
	}

	/** No row or graph answers to the mouse while a list lies over it. */
	private boolean covered() {
		return this.choices.stream().anyMatch(Dropdown::isOpen);
	}

	/** Red words beside the title that can be clicked. */
	private void drawLink(GuiGraphicsExtractor g, String s, int x, String tip) {
		boolean on = onLink(s, x, g.mouseX(), g.mouseY()) && !covered();
		g.text(this.font, s, x, this.top + 9, on ? 0xFFE04040 : Grey.RED, false);

		if (on) {
			tip(List.of(Component.literal(tip)));
		}
	}

	private boolean onLink(String s, int x, double mx, double my) {
		return mx >= x && mx < x + this.font.width(s) && my >= this.top + 5 && my < this.top + 19;
	}

	private String only() {
		return "This network only  x";
	}

	private int onlyAt() {
		return this.left + EDGE + this.font.width(tab.title) + 8;
	}

	/** Leads to the networks that get less than they want, one after the other; empty if there is none to go to. */
	private String next() {
		int n = this.wanting.size();

		if (tab != Tab.POWER || n == 0) {
			return "";
		}

		if (!alone()) {
			return n == 1 ? "1 network lacks electricity  >" : String.format(Locale.ROOT, "%,d networks lack electricity  >", n);
		}

		int at = this.wanting.indexOf(this.net);
		return at < 0 || n == 1 ? "" : String.format(Locale.ROOT, "%,d of %,d  >", at + 1, n);
	}

	private int nextAt() {
		return alone() ? onlyAt() + this.font.width(only()) + 12 : onlyAt();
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

	/** Gives the row that the mouse is on, there or in the graph. */
	private String drawSide(GuiGraphicsExtractor g, int side) {
		int x = sideAt(side);
		int w = sideWide();
		List<Row> all = shown(side);
		double sum = all.stream().mapToDouble(r -> span == ALL ? r.total[side] : counted() ? r.sum[side] : r.rate[side]).sum();
		Set<String> mine = chosen.getOrDefault(tab, Set.of());
		int head = graphAt() - 11;
		g.text(this.font, tab.label[side], x, head, Grey.TEXT, false);

		if (side == tab.sides() - 1 && !mine.isEmpty()) {
			right(g, mine.size() + " chosen  x", x + w, head, over(g, x + w - 70, head - 1, 70, 11) ? 0xFFE04040 : Grey.RED);
		} else if (!all.isEmpty() && tab != Tab.FLUIDS && tab != Tab.ITEMS) {
			right(g, span == ALL ? whole(sum) + " in all" : counted() ? amount(sum) + " in all" : "mean " + rate(sum), x + w, head, Grey.DIM);
		}

		String hot = drawGraph(g, side, x, graphAt(), w, graphHigh());
		int y = listAt();
		int fit = fit();
		int from = this.scrolled[side] = Math.clamp(this.scrolled[side], 0, Math.max(0, all.size() - fit));
		boolean more = all.size() > fit;
		int rw = more ? w - 8 : w;
		double most = all.isEmpty() ? 1 : all.getFirst().rate[side];

		if (all.isEmpty()) {
			String none = !this.trouble.isEmpty() ? this.trouble : !this.told ? "..." : tab == Tab.POWER && this.free.contains(surface) ? "Free here, and not measured" : span == ALL ? "Nothing yet" : "Nothing in this time";
			Net n = alone() && this.told && this.trouble.isEmpty() && !this.nets.isEmpty() ? this.nets.getFirst() : null;

			// One comes here to find out what is wrong with it.
			if (n != null && n.suppliers == 0) {
				String machines = count(n.consumers, "machine");
				boolean one = n.consumers == 1;
				none = side == 1 ? "Nothing on this network gives electricity."
						: n.get("wanted_w") <= 0 ? String.format(Locale.ROOT, "%s here %s nothing now. %s", machines, one ? "wants" : "want", where(n))
						: String.format(Locale.ROOT, "%s here %s %s and %s none. %s", machines, one ? "wants" : "want", Facts.scaled(n.get("wanted_w"), "W"), one ? "gets" : "get", where(n));
			}

			for (FormattedCharSequence line : this.font.split(Component.literal(none), w - 4)) {
				g.text(this.font, line, x + 2, y + 4, this.trouble.isEmpty() ? Grey.DIM : Grey.RED, false);
				y += 11;
			}
		}

		for (int i = from; i < Math.min(all.size(), from + fit); i++) {
			Row r = all.get(i);
			int at = y + (i - from) * ROW;
			boolean on = !covered() && over(g, x, at, rw, ROW);

			if (on || r.key().equals(this.pointed)) {
				g.fill(x, at, x + rw, at + ROW - 1, 0x60FFFFFF);
			}

			Grey.slot(g, x, at);
			icon(r.name).draw(g, this.font, x + 1, at + 1);
			String v = shown(r, side);
			g.text(this.font, cut(r.label, rw - 26 - this.font.width(v)), x + 21, at + 1, Grey.TEXT, false);
			right(g, v, x + rw - 1, at + 1, Grey.TEXT);
			Grey.bar(g, x + 21, at + 11, rw - 22, 6, r.rate[side] / most, this.colors.getOrDefault(r.key(), PLAIN_BAR));

			if (on) {
				hot = r.key();
				tooltip(g, r, side);
			}
		}

		if (more) {
			Grey.scroller(g, x + w - 6, y, fit * ROW - 1, fit, all.size(), from);
		}

		return hot;
	}

	private void tooltip(GuiGraphicsExtractor g, Row r, int side) {
		List<Component> out = new ArrayList<>();
		out.add(Component.literal(r.label));

		for (int i = 0; i < tab.sides(); i++) {
			if (r.sum[i] > 0 || r.total[i] > 0) {
				String v = tab.label[i].replace(" by", "") + " " + shown(r, i);

				if (tab == Tab.POWER && r.most[i] > r.rate[i] * 1.005) {
					v += (i == 0 ? ", wants " : ", could give ") + amount(r.most[i]);
				}

				v += span == ALL ? " in all, " + rate(r.rate[i]) + " on average" : ", " + whole(r.total[i]) + " in all";
				out.add(grey(v));
			}
		}

		double t = r.trend[side];

		// Of a time that has hardly begun, or of a few pieces, it would say nothing.
		if (!Double.isNaN(t) && span != ALL && this.known >= TICKS[span] * 0.9 && (tab == Tab.POWER || r.sum[side] >= 40)) {
			out.add(grey(t > 0.98 && t < 1.02 ? "Steady" : String.format(Locale.ROOT, "%.0f%% %s now than %s ago", Math.abs(t - 1) * 100, t < 1 ? "less" : "more", SPAN_NAMES.get(span))));
		}

		tip(out);
	}

	private static Component grey(String s) {
		return Component.literal(s).withStyle(ChatFormatting.GRAY);
	}

	/** Gives the row whose line the mouse is on. */
	private String drawGraph(GuiGraphicsExtractor g, int side, int x, int y, int w, int h) {
		Grey.well(g, x, y, w, h, 0xFF101010);
		Graph graph = this.graphs[side];

		List<Row> drawn = shown(side).stream().filter(r -> this.colors.containsKey(r.key())).toList();
		int at = -1;

		for (int i = 0; i < drawn.size(); i++) {
			at = drawn.get(i).key().equals(this.pointed) ? i : at;
		}

		int under = covered() ? -1 : graph.under(g, this.font, x + 1, y + 1, w - 2, h - 2);
		graph.draw(g, this.font, x + 1, y + 1, w - 2, h - 2, tab == Tab.POWER ? Graph.Unit.WATT : Graph.Unit.PER_MINUTE, 0xFF2C2C2C, under >= 0 ? under : at);

		Graph.small(g, this.font, since(), x + 1 + Graph.beside(g, this.font), y + h + 2, Grey.DIM, false);
		Graph.small(g, this.font, "now", x + w - Graph.smallWidth(g, this.font, "now"), y + h + 2, Grey.DIM, false);
		List<Component> told = covered() ? null : graph.told(g, this.font, x + 1, y + 1, w - 2, h - 2, StatisticsScreen::rate);

		if (told != null) {
			tip(told);
		}

		return under >= 0 && under < drawn.size() ? drawn.get(under).key() : "";
	}

	/** The largest network: what it gets, how much more there could be, and what is stored. */
	private void drawGauges(GuiGraphicsExtractor g) {
		int y = this.top + 42;
		Net n = this.nets.isEmpty() ? null : this.nets.getFirst();

		boolean gift = !alone() && this.free.contains(surface);

		if (n == null || gift) {
			g.text(this.font, gift ? "Electricity on " + place(surface) + " is free, as it was imported, and not measured" : this.told ? "No electric network here" : "",
					this.left + EDGE, y + 2, Grey.DIM, false);
			return;
		}

		int w = (this.wide - 2 * EDGE - 12) / 3;
		double met = n.get("satisfaction");
		double could = n.get("could_give_w");
		double given = n.get("solar_w") + n.get("generated_w");
		double room = n.get("capacity_j");
		boolean asked = n.get("wanted_w") > 0;
		gauge(g, 0, w, "Satisfaction", asked ? met : 0, asked ? String.format(Locale.ROOT, "%.0f%%", met * 100) : "no demand",
				met > 0.999 ? 0xFF5FBF3F : met > 0.5 ? 0xFFE0A030 : 0xFFC03028,
				asked ? "It gets " + Facts.scaled(n.get("used_w"), "W") + " of the " + Facts.scaled(n.get("wanted_w"), "W") + " it wants" : "Nothing in it wants electricity now", n);
		gauge(g, 1, w, "Capacity in use", could == 0 ? 0 : given / could, Facts.scaled(given, "W") + " now", 0xFF56B4E9,
				"Its generators give " + Facts.scaled(given, "W") + " and could give " + Facts.scaled(could, "W"), n);
		gauge(g, 2, w, "Accumulators", room == 0 ? 0 : n.get("stored_j") / room, room == 0 ? "none" : Facts.scaled(n.get("stored_j"), "J"), 0xFFE69F00,
				room == 0 ? "It has no accumulators" : "Its accumulators hold " + Facts.scaled(n.get("stored_j"), "J") + " of " + Facts.scaled(room, "J"), n);
	}

	private void gauge(GuiGraphicsExtractor g, int i, int w, String label, double full, String value, int color, String tip, Net n) {
		int x = this.left + EDGE + i * (w + 6);
		int y = this.top + 41;
		g.text(this.font, label, x, y, Grey.TEXT, false);
		right(g, value, x + w, y, Grey.TEXT);
		Grey.bar(g, x, y + 9, w, 6, full, color);

		if (over(g, x, y, w, 16)) {
			tip(List.of(Component.literal(tip), grey((alone() ? "This network, on " : surface.equals(EVERYWHERE) ? "The largest of all networks, on " : "The largest network on ") + place(n.surface)),
					grey(String.format(Locale.ROOT, "%,d machines use it, %,d feed it", n.consumers, n.suppliers)), grey(where(n))));
		}
	}

	private static String count(int n, String one) {
		return String.format(Locale.ROOT, "%,d %s%s", n, one, n == 1 ? "" : "s");
	}

	/** How to get to a network: from where the player stands, if that is the same planet. */
	private String where(Net n) {
		String world = world(n.surface);
		String there = String.format(Locale.ROOT, "%s stands at x %d, %sz %d", n.consumers + n.suppliers == 1 ? "It" : "One of them", n.x, height(n.surface).isEmpty() ? "" : "y " + height(n.surface) + ", ", n.z);

		if (this.minecraft.player == null || !(world.isEmpty() ? n.surface.equals(stood) : world.equals(this.minecraft.player.level().dimension().identifier().toString()))) {
			return there + (world.isEmpty() ? " on " : " in ") + Names.surface(n.surface).getString();
		}

		double dx = n.x - this.minecraft.player.getX();
		double dz = n.z - this.minecraft.player.getZ();
		String[] ways = {"south", "south-west", "west", "north-west", "north", "north-east", "east", "south-east"};
		String way = ways[(int) Math.round(Math.toDegrees(Math.atan2(-dx, dz)) / 45) & 7];
		return there + String.format(Locale.ROOT, ", %,.0f blocks %s of you", Math.hypot(dx, dz), way);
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
			boolean hot = !covered() && over(g, x, at, rw, ROW);

			if (hot) {
				g.fill(x, at, x + rw, at + ROW - 1, 0x60FFFFFF);
			}

			Grey.slot(g, x, at);
			icon(r.name).draw(g, this.font, x + 1, at + 1);
			int half = Math.min(170, rw / 2 - 20);
			String where = surface.equals(EVERYWHERE) ? place(r.surface) : "";
			String count = String.format(Locale.ROOT, "%,d of %,d", r.working, r.count);
			String name = Names.of(Names.Kind.ENTITY, r.name).getString();
			g.text(this.font, cut(name, half), x + 21, at + 1, Grey.TEXT, false);
			int left = half - this.font.width(name) - 6;

			if (Graph.smallWidth(g, this.font, where) <= left) {
				Graph.small(g, this.font, where, x + 21 + half - Graph.smallWidth(g, this.font, where), at + 2, Grey.DIM, false);
			}

			int bar = half - 4 - Graph.smallWidth(g, this.font, "00,000 of 00,000");
			Grey.bar(g, x + 21, at + 11, bar, 6, (double) r.working / r.count, 0xFF5FBF3F);
			Graph.small(g, this.font, count, x + 21 + bar + 4, at + 11, Grey.TEXT, false);
			int cx = x + 21 + half + 8;

			for (int k = 0; k < r.causes.size(); k++) {
				Cause c = r.causes.get(k);
				int rest = r.causes.size() - k;
				String n = String.format(Locale.ROOT, "%,d", c.machines);
				String s = c.item.isEmpty() && c.fluid.isEmpty() ? reason(c) + " " + n : n;
				boolean pictured = !c.item.isEmpty() || !c.fluid.isEmpty();
				int need = this.font.width(s) + (pictured ? 19 : 0) + 6;

				if (cx + need + (rest > 1 ? 16 : 0) > x + rw) {
					g.text(this.font, "+" + rest, cx, at + 5, Grey.DIM, false);
					break;
				}

				if (pictured) {
					icon(c.item.isEmpty() ? c.fluid : c.item).draw(g, this.font, cx, at + 1);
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
				tip(out);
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
	public boolean mouseClicked(MouseButtonEvent all, boolean doubleClick) {
		MouseButtonEvent event = own(all);

		if (this.choices.stream().anyMatch(d -> d.click(event.x(), event.y()))) {
			return true;
		}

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
			toggle(shown(side).get(i), event.button() == InputConstants.MOUSE_BUTTON_RIGHT);
			return true;
		}

		if (!next().isEmpty() && onLink(next(), nextAt(), event.x(), event.y())) {
			this.net = this.wanting.get((this.wanting.indexOf(this.net) + 1) % this.wanting.size());
			Button.playButtonClickSound(this.minecraft.getSoundManager());
			changed();
			return true;
		}

		if (alone() && onLink(only(), onlyAt(), event.x(), event.y())) {
			this.net = -1;
			Button.playButtonClickSound(this.minecraft.getSoundManager());
			changed();
			return true;
		}

		int end = sideAt(Math.max(0, tab.sides() - 1)) + sideWide();

		if (!chosen.getOrDefault(tab, Set.of()).isEmpty() && event.x() >= end - 70 && event.x() < end && Math.abs(event.y() - graphAt() + 6) < 6) {
			chosen.remove(tab);
			Button.playButtonClickSound(this.minecraft.getSoundManager());
			course();
			return true;
		}

		return false;
	}

	/** What is chosen is all that is in the graph; without a choice it is the largest. */
	private void toggle(Row r, boolean out) {
		Set<String> mine = new LinkedHashSet<>(chosen.getOrDefault(tab, Set.of()));

		if (out && mine.isEmpty()) {
			mine.addAll(lines());
			mine.remove(r.key());
		} else if (!mine.remove(r.key()) && !out && mine.size() < LINES.length) {
			mine.add(r.key());
		}

		chosen.put(tab, mine);
		Button.playButtonClickSound(this.minecraft.getSoundManager());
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
	public boolean mouseScrolled(double allX, double allY, double scrollX, double scrollY) {
		double x = allX / this.scale;
		double y = allY / this.scale;

		if (this.choices.stream().anyMatch(d -> d.scroll(scrollY))) {
			return true;
		}

		int s = sideUnder(x, y);

		if (s >= 0) {
			this.scrolled[s] -= (int) Math.signum(scrollY);
			return true;
		}

		return super.mouseScrolled(x, y, scrollX, scrollY);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (event.isEscape() && Dropdown.closeAll(this.choices)) {
			return true;
		}

		if (super.keyPressed(event)) {
			return true;
		}

		if (getFocused() instanceof EditBox || !Interaction.STATISTICS.matches(event)) {
			return false;
		}

		onClose();
		return true;
	}

	/** For tests: whether the core has answered, and with a graph if one is due. */
	public boolean ready() {
		return this.told && (tab == Tab.IDLE || this.drawn);
	}

	/** For tests: how many lines each side has. */
	public int[] lengths() {
		return tab == Tab.IDLE ? new int[] {this.idle.size()} : new int[] {shown(0).size(), tab.sides() > 1 ? shown(1).size() : 0};
	}

	/** For tests: how many rows of a list are to be seen. */
	public int rows() {
		return fit();
	}

	/** For tests: our pixels in those of the menu. */
	public float scale() {
		return this.scale;
	}

	/** For tests: the middle of a row, in our pixels. */
	public int[] rowAt(int side, int i) {
		return new int[] {sideAt(side) + 40, listAt() + i * ROW + ROW / 2};
	}

	/** For tests: the middle of a graph, in our pixels. */
	public int[] graphAt(int side) {
		return new int[] {sideAt(side) + sideWide() / 2, graphAt() + graphHigh() / 2};
	}

	/** For tests: the button that opens the list of planets, in our pixels. */
	public int[] planets() {
		Button b = this.choices.getFirst().button;
		return new int[] {b.getX() + b.getWidth() / 2, b.getY() + b.getHeight() / 2};
	}

	/** For tests: the networks answered for, the largest first. */
	public List<Integer> networks() {
		return this.nets.stream().map(Net::id).toList();
	}

	/** For tests: the words that lead to a network that gets less than it wants, in our pixels; null if there are none. */
	public int @Nullable [] wanting() {
		return next().isEmpty() ? null : new int[] {nextAt() + this.font.width(next()) / 2, this.top + 12};
	}

	/** For tests: what a row says, its name and its figure. */
	public List<String> figures(int side) {
		return shown(side).stream().map(r -> r.label() + ": " + shown(r, side)).toList();
	}

	/** For tests: how fast it goes with the first row, and the highest point of the graph above it. */
	public double[] first(int side) {
		return new double[] {shown(side).getFirst().rate[side], this.graphs[side].most()};
	}

	/** For tests: another span, by its place among the buttons. */
	public void over(int s) {
		span = s;
		rebuildWidgets();
		changed();
	}

	/** For tests: what the list of planets offers. */
	public List<String> places() {
		return this.surfaces.stream().map(this::place).toList();
	}

	/** For tests: the names in a list. */
	public List<String> names(int side) {
		return shown(side).stream().map(Row::label).toList();
	}

	/** For tests: the lines now in the graphs. */
	public int drawn() {
		return this.colors.size();
	}
}
