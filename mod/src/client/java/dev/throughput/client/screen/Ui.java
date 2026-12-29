package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.Consumer;
import java.util.function.DoubleSupplier;
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import java.util.stream.Stream;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.util.FormattedCharSequence;
import org.jspecify.annotations.Nullable;

/**
 * The widgets of a screen. They are laid out afresh every tick from what the
 * core reports, so a widget never holds state of the factory: it shows a value
 * and says what to do when pressed. All that is kept here is what belongs to the
 * player: how far a list is scrolled, the text being typed and what lies over it all.
 *
 * <p>Positions are relative to the area set with {@link #area}, and that to the plate's corner.
 */
final class Ui {
	/** What a list needs beside it when there is more than fits. */
	static final int SCROLLER = 6;
	/** The scroller of a whole page, and how far one step of it is. */
	private static final String BODY = "page";
	private static final int STEP = 18;
	/** Higher things may be cut by the edge of the page. */
	private static final int MOST_LEFT_OUT = 20;
	/** Its pictures are {@code tooltip/opaque_background} and {@code tooltip/opaque_frame} among the sprites. */
	private static final Identifier TOOLTIP = Throughput.id("opaque");

	/** What lies over the rest of a screen until it is closed, and takes all clicks. */
	interface Overlay {
		void build(Ui ui, Protos p);

		boolean covers(double x, double y);

		/** Enter was pressed in a field that is handed over as it goes. */
		default void first() {
		}
	}

	interface Paint {
		/** {@code x, y} on screen; {@code hot} under the mouse. */
		void at(GuiGraphicsExtractor g, int x, int y, boolean hot);
	}

	/** {@code button} is 0 for left, 1 for right, 2 for middle. */
	interface Press {
		void by(int button);
	}

	/** {@code name} is what tests find it by. */
	private record Widget(int x, int y, int w, int h, String name, Paint paint, @Nullable Press press, List<Component> tip, boolean inBody) {
		String title() {
			return this.tip.isEmpty() ? "" : this.tip.getFirst().getString();
		}

		boolean over(double px, double py) {
			return px >= this.x && px < this.x + this.w && py >= this.y && py < this.y + this.h;
		}
	}

	/** One of the machine's slots; {@code ghost} is shown faintly while it is empty, or -1. */
	record Cell(int x, int y, int role, int index, EntityDetail.Slot slot, int ghost, int flags) {
	}

	/** An icon that waits until the wells of all slots are drawn. {@code cover} goes over it, 0 for nothing; {@code lit} if the mouse is on it. */
	private record Held(Icons.Icon icon, int x, int y, @Nullable String count, int right, int bottom, int cover, boolean lit) {
	}

	private record Scroller(int x, int y, int w, int h, String id, int most) {
	}

	/** Text being typed. */
	private static final class Typing {
		final String id;
		String text;
		final int most;
		final boolean live;
		Consumer<String> done;
		boolean seen;

		Typing(String id, String text, int most, boolean live, Consumer<String> done) {
			this.id = id;
			this.text = text;
			this.most = most;
			this.live = live;
			this.done = done;
		}
	}

	final Font font;
	final List<Cell> cells = new ArrayList<>();
	/** For tests: texts that do not fit where they stand. */
	final Set<String> cuts = new TreeSet<>();
	private final List<Widget> base = new ArrayList<>();
	private final List<Widget> over = new ArrayList<>();
	private final List<Scroller> scrollers = new ArrayList<>();
	private List<Widget> layer = this.base;
	private final Map<String, Integer> scrolled = new HashMap<>();
	private final Map<String, IntConsumer> slides = new HashMap<>();
	private final List<Held> held = new ArrayList<>();
	private @Nullable Typing typing;
	private @Nullable Overlay overlay;
	private @Nullable Sliding sliding;
	/** Where widgets are laid now, and how much room there is. */
	private int x;
	private int y;
	int w;
	int h;
	/** The part of the plate that scrolls when there is more in it than fits, and how high all of it is. */
	private int bodyTop;
	private int bodyHigh;
	/** What is seen of it: nothing at its edges is cut in two. */
	private int seenFrom;
	private int seenTo;
	private int bottom;
	private boolean inBody;
	/** The plate's corner on screen, and the screen's size. */
	private int left;
	private int top;
	int screenWide;
	int screenHigh;
	/** The left edge of the widget last clicked, and where it was. */
	private int pressed;
	private double pressedAt;

	/** A handle being dragged. */
	private static final class Sliding {
		final String id;
		final int x;
		final int w;
		final int least;
		final int most;
		int value;

		Sliding(String id, int x, int w, int least, int most) {
			this.id = id;
			this.x = x;
			this.w = w;
			this.least = least;
			this.most = most;
		}

		void to(double at) {
			this.value = this.least + (int) Math.round(Math.clamp((at - this.x - 4) / (this.w - 8), 0, 1) * (this.most - this.least));
		}
	}

	Ui(Font font) {
		this.font = font;
	}

	void screen(int left, int top, int wide, int high) {
		this.left = left;
		this.top = top;
		this.screenWide = wide;
		this.screenHigh = high;
	}

	/** Lays out what follows in this part of the plate. */
	void area(int x, int y, int w, int h) {
		this.x = x;
		this.y = y;
		this.w = w;
		this.h = h;
	}

	/** The rest of the layout goes here, however long it is; {@code high} is what it came to the last time. */
	void body(int x, int y, int w, int h, int high) {
		int most = Math.ceilDiv(Math.max(0, high - h), STEP);
		int from = Math.clamp(this.scrolled.getOrDefault(BODY, 0), 0, most);
		this.scrolled.put(BODY, from);
		this.bodyTop = y;
		this.bodyHigh = h;

		if (most > 0) {
			area(x, y, w, h);
			this.scrollers.add(new Scroller(x, y, w + SCROLLER, h, BODY, most));
			paint(w, 0, h, (g, px, py, hot) -> Grey.scroller(g, px, py, h, h, high, Math.min(from * STEP, high - h)));
		}

		area(x, y - Math.clamp(from * STEP, 0, Math.max(0, high - h)), w, h);
		this.inBody = true;
		this.bottom = 0;
	}

	/** How high all that was laid in the body is. */
	int bottom() {
		return this.bottom;
	}

	private boolean seen(double y) {
		return y >= this.seenFrom && y < this.seenTo;
	}

	/** Leaves out what the edges of the body would cut, unless that is much. */
	private void trim() {
		this.seenFrom = this.bodyTop;
		this.seenTo = this.bodyTop + this.bodyHigh;
		List<int[]> all = Stream.concat(this.base.stream().filter(w -> w.inBody).map(w -> new int[] {w.y, w.y + w.h}),
				this.cells.stream().map(c -> new int[] {c.y - 1, c.y + 17})).filter(o -> o[1] - o[0] <= MOST_LEFT_OUT).toList();

		for (int[] o : all.stream().sorted(Comparator.comparingInt(o -> o[0])).toList()) {
			this.seenFrom = o[0] < this.seenFrom ? Math.max(this.seenFrom, o[1]) : this.seenFrom;
		}

		for (int[] o : all.stream().sorted(Comparator.comparingInt(o -> -o[1])).toList()) {
			this.seenTo = o[1] > this.seenTo ? Math.min(this.seenTo, o[0]) : this.seenTo;
		}
	}

	// ---- one layout ----

	void begin() {
		area(0, 0, 0, 0);
		this.cells.clear();
		this.cuts.clear();
		this.base.clear();
		this.over.clear();
		this.scrollers.clear();
		this.layer = this.base;
		this.inBody = false;

		if (this.typing != null) {
			this.typing.seen = false;
		}
	}

	void end(Protos p) {
		trim();

		if (this.overlay != null) {
			this.layer = this.over;
			this.inBody = false;
			this.scrollers.clear();
			// It is laid out on the whole screen.
			area(-this.left, -this.top, this.screenWide, this.screenHigh);
			this.overlay.build(this, p);
		}

		// What it belonged to is gone.
		if (this.typing != null && !this.typing.seen) {
			this.typing = null;
		}
	}

	void open(Overlay o) {
		commit();
		this.overlay = o;

		if (o instanceof Picker) {
			this.scrolled.remove(Picker.SCROLL);
			type(Picker.SEARCH, "", 40, true, s -> {
			});
		}
	}

	void close() {
		this.overlay = null;
		this.typing = null;
	}

	boolean covered() {
		return this.overlay != null;
	}

	/** Forgets what was typed or opened on another page. */
	void leave() {
		close();
		this.scrolled.clear();
	}

	// ---- widgets ----

	void add(int x, int y, int w, int h, String name, Paint paint, @Nullable Press press, List<Component> tip) {
		this.layer.add(new Widget(this.x + x, this.y + y, w, h, name, paint, press, tip, this.inBody));
		this.bottom = Math.max(this.bottom, y + h);
	}

	/** Something only to look at. */
	void paint(int x, int y, int h, Paint paint) {
		add(x, y, 0, h, "", paint, null, List.of());
	}

	void cell(int x, int y, int role, int index, EntityDetail.Slot slot, int ghost, int flags) {
		this.cells.add(new Cell(this.x + x, this.y + y, role, index, slot, ghost, flags));
		this.bottom = Math.max(this.bottom, y + 17);
	}

	void text(int x, int y, String s, int color) {
		if (x < 0 || x + this.font.width(s) > this.w) {
			this.cuts.add(s);
		}

		paint(x, y, 9, (g, px, py, hot) -> g.text(this.font, s, px, py, color, false));
	}

	/** Ends at {@code x}. */
	void right(int x, int y, String s, int color) {
		text(x - this.font.width(s), y, s, color);
	}

	String cut(String s, int w) {
		String shown = shorten(s, w);

		if (!shown.equals(s)) {
			this.cuts.add(s);
		}

		return shown;
	}

	private String shorten(String s, int w) {
		return this.font.width(s) <= w ? s : this.font.plainSubstrByWidth(s, w - this.font.width("..")) + "..";
	}

	/** Cut to fit; the whole of it is in the tooltip then. */
	void fit(int x, int y, int w, String s, int color) {
		String shown = cut(s, w);
		add(x, y, w, 9, s, (g, px, py, hot) -> g.text(this.font, shown, px, py, color, false), null,
				shown.equals(s) ? List.of() : List.of(Component.literal(s)));
	}

	/** On one line, or on two if it is too long for that; {@code y} is the middle. */
	void name(int x, int y, int w, String s, int color) {
		List<FormattedCharSequence> lines = this.font.split(Component.literal(s), w);

		if (lines.size() < 2) {
			text(x, y - 4, s, color);
			return;
		}

		paint(x, y - 9, 18, (g, px, py, hot) -> {
			for (int i = 0; i < 2; i++) {
				g.text(this.font, lines.get(i), px, py + i * 9, color, false);
			}
		});
	}

	/** A label on the left and its value at the right edge. */
	void fact(int x, int y, int w, String label, String value) {
		text(x, y, label, Grey.DIM);
		String v = cut(value, Math.max(20, w - this.font.width(label) - 6));
		right(x + w, y, v, Grey.TEXT);
	}

	static List<Component> tip(String... lines) {
		List<Component> out = new ArrayList<>();

		for (String s : lines) {
			out.add(out.isEmpty() ? Component.literal(s) : Component.literal(s).withStyle(ChatFormatting.GRAY));
		}

		return out;
	}

	private static Press left(Runnable r) {
		return b -> {
			if (b == 0) {
				r.run();
			}
		};
	}

	static final int BUTTON = 14;

	private void label(GuiGraphicsExtractor g, String s, int x, int y, int w, boolean hot) {
		g.text(this.font, s, x + (w - this.font.width(s)) / 2, y + 3, hot ? 0xFFFFFFA0 : 0xFFFFFFFF, true);
	}

	void button(int x, int y, int w, String label, String tip, Runnable press) {
		String shown = cut(label, w - 4);
		add(x, y, w, BUTTON, label, (g, px, py, hot) -> {
			Grey.button(g, px, py, w, BUTTON, hot, false);
			label(g, shown, px, py, w, hot);
		}, left(press), tip.isEmpty() ? List.of() : tip(tip));
	}

	/** Takes the line it stands in away. */
	void remove(int x, int y, String tip, Runnable press) {
		add(x, y, 14, 14, tip, (g, px, py, hot) -> Grey.cross(g, px, py, hot), left(press), tip(tip));
	}

	void remove(int x, int y, String tip, String more, Runnable press) {
		add(x, y, 14, 14, tip, (g, px, py, hot) -> Grey.cross(g, px, py, hot), left(press), tip(tip, more));
	}

	/** A small button with a picture on it, 18 pixels square; {@code down} while what it opens is open. */
	void button(int x, int y, Icons.Icon icon, boolean down, String name, Runnable press) {
		add(x, y, 18, 18, "tab:" + name, (g, px, py, hot) -> {
			Grey.button(g, px, py, 18, 18, hot, down);
			hold(icon, px + 1, py + 1, null, 0, 0, 0, false);
		}, left(press), tip(name));
	}

	/** A box to tick, 11 pixels high, with a label if there is room for one. */
	void toggle(int x, int y, int w, String label, boolean on, String tip, Runnable press) {
		String shown = w < 20 ? "" : cut(label, w - 14);
		add(x, y, w, 11, label, (g, px, py, hot) -> {
			Grey.tick(g, px, py, on, hot);
			g.text(this.font, shown, px + 14, py + 2, Grey.TEXT, false);
		}, left(press), tip.isEmpty() ? shown.equals(label) ? List.of() : tip(label) : tip(tip));
	}

	/** One of a few, all to be seen: the chosen one is pressed in. */
	void either(int x, int y, int w, List<String> options, int value, List<String> tips, IntConsumer set) {
		int each = w / options.size();

		for (int i = 0; i < options.size(); i++) {
			String shown = cut(options.get(i), each - 4);
			int k = i;
			add(x + i * each, y, each, BUTTON, options.get(i), (g, px, py, hot) -> {
				Grey.button(g, px, py, each, BUTTON, hot, k == value);
				label(g, shown, px, py, each, k == value);
			}, left(() -> {
				if (k != value) {
					set.accept(k);
				}
			}), tip(tips.get(i)));
		}
	}

	/** Steps through some options, backwards with the right button. */
	void choice(int x, int y, int w, List<String> options, int value, String tip, IntConsumer set) {
		List<String> shorter = options.stream().map(o -> cut(o, w - 4)).toList();
		String shown = value >= 0 && value < options.size() ? shorter.get(value) : "?";
		add(x, y, w, BUTTON, tip, (g, px, py, hot) -> {
			Grey.button(g, px, py, w, BUTTON, hot, false);
			label(g, shown, px, py, w, hot);
		}, b -> set.accept(Math.floorMod(value + (b == 1 ? -1 : 1), options.size())), tip(tip));
	}

	/** Sets a number by dragging; it is handed over when the mouse is let go. */
	void slider(String id, int x, int y, int w, int value, int least, int most, String tip, IntConsumer set) {
		boolean mine = this.sliding != null && this.sliding.id.equals(id);
		int now = mine ? this.sliding.value : value;
		this.slides.put(id, set);
		add(x, y, w, BUTTON, id, (g, px, py, hot) -> {
			Grey.slider(g, px, py, w, BUTTON, most == least ? 0 : (now - least) / (double) (most - least), hot || mine);
			label(g, Integer.toString(now), px, py, w, hot || mine);
		}, b -> {
			this.sliding = new Sliding(id, this.pressed, w, least, most);
			this.sliding.to(this.pressedAt);
		}, tip.isEmpty() ? List.of() : tip(tip));
	}

	/** An icon in a well, 18 pixels square with its edge. */
	void icon(int x, int y, Icons.Icon icon, @Nullable String count, List<Component> tip, @Nullable Press press) {
		icon(x, y, icon, count, true, tip, press);
	}

	/** On red ground, as in the game's book of recipes, if there is not {@code enough} for it. */
	void icon(int x, int y, Icons.Icon icon, @Nullable String count, boolean enough, List<Component> tip, @Nullable Press press) {
		add(x, y, 18, 18, tip.isEmpty() ? "" : tip.getFirst().getString(), (g, px, py, hot) -> {
			if (enough) {
				Grey.slot(g, px, py);
			} else {
				Grey.well(g, px, py, 18, 18, Grey.LACKS);
			}

			hold(icon, px + 1, py + 1, count, px + 18, py + 18, 0, hot && press != null);
		}, press, tip);
	}

	/**
	 * An icon of 16 by 16 pixels and what belongs to it, drawn by {@link #finish}. The game puts into one draw what follows each other and
	 * wants the same texture, so a well, an icon and a count in turns were three draws to a slot; all of a kind together are one for all slots.
	 */
	void hold(Icons.Icon icon, int x, int y, @Nullable String count, int right, int bottom, int cover, boolean lit) {
		this.held.add(new Held(icon, x, y, count, right, bottom, cover, lit));
	}

	/** Draws the icons that wait: all of them, then all that lies over them. */
	private void finish(GuiGraphicsExtractor g) {
		if (this.held.isEmpty()) {
			return;
		}

		g.nextStratum();

		for (Held h : this.held) {
			if (h.lit) {
				Grey.lit(g, h.x, h.y, false);
			}
		}

		for (Held h : this.held) {
			h.icon.draw(g, this.font, h.x, h.y);
		}

		g.nextStratum();

		for (Held h : this.held) {
			h.icon.over(g, h.x, h.y);

			if (h.cover != 0) {
				g.fill(h.x, h.y, h.x + 16, h.y + 16, h.cover);
			}
		}

		for (Held h : this.held) {
			if (h.count != null) {
				count(g, this.font, h.count, h.right, h.bottom);
			}
		}

		for (Held h : this.held) {
			if (h.lit) {
				Grey.lit(g, h.x, h.y, true);
			}
		}

		this.held.clear();
	}

	/** As large as whole pixels of the screen allow, and all of a kind the same. Ends a pixel before {@code x, y}, which is the edge of the slot. */
	private static void count(GuiGraphicsExtractor g, Font font, String count, int x, int y) {
		int scale = Math.max(1, Minecraft.getInstance().getWindow().getGuiScale());
		int step = scale <= 2 ? scale : scale * 3 / 4;

		while (step > 1 && font.width(count) * step > 18 * scale) {
			step--;
		}

		float size = scale == 1 ? Math.min(1, 17f / font.width(count)) : (float) step / scale;
		g.pose().pushMatrix();
		g.pose().translate(x - 1 - (font.width(count) - 1) * size, y - 1 - 7 * size);
		g.pose().scale(size, size);
		g.text(font, count, 0, 0, 0xFFFFFFFF, true);
		g.pose().popMatrix();
	}

	void bar(int x, int y, int w, int h, double full, int color) {
		bar(x, y, w, h, () -> full, color);
	}

	/** One that moves with every picture. */
	void bar(int x, int y, int w, int h, DoubleSupplier full, int color) {
		paint(x, y, h, (g, px, py, hot) -> Grey.bar(g, px, py, w, h, full.getAsDouble(), color));
	}

	void line(int x, int y, int w) {
		paint(x, y, 2, (g, px, py, hot) -> {
			g.fill(px, py, px + w, py + 1, 0xFF8B8B8B);
			g.fill(px, py + 1, px + w, py + 2, 0xFFFFFFFF);
		});
	}

	// ---- text entry ----

	private void type(String id, String text, int most, boolean live, Consumer<String> done) {
		this.typing = new Typing(id, text, most, live, done);
		this.typing.seen = true;
	}

	/** Shows {@code value}; what is typed is handed over with Enter or on clicking elsewhere. */
	void field(String id, int x, int y, int w, String value, int most, String tip, Consumer<String> done) {
		boolean mine = this.typing != null && this.typing.id.equals(id);

		if (mine) {
			this.typing.seen = true;
			this.typing.done = done;
		}

		add(x, y, w, BUTTON, id, (g, px, py, hot) -> {
			boolean busy = this.typing != null && this.typing.id.equals(id);
			String s = busy ? this.typing.text : value;
			Grey.field(g, px, py, w, BUTTON, hot || busy);

			// While typing, the end is what matters.
			while (busy && this.font.width(s) > w - 8) {
				s = s.substring(1);
			}

			s = busy ? s : shorten(s, w - 6);
			g.text(this.font, s, px + 4, py + 3, 0xFFE0E0E0, true);

			if (busy && System.nanoTime() / 500_000_000L % 2 == 0) {
				int end = px + 4 + this.font.width(s);
				g.fill(end, py + 2, end + 1, py + 11, 0xFFD0D0D0);
			}
		}, b -> type(id, b == 1 ? "" : value, most, id.equals(Picker.SEARCH), done), tip.isEmpty() ? List.of() : tip(tip, "Enter to set, Escape to leave it"));
	}

	/** What has been typed into a field that is handed over as it goes, or nothing. */
	String typed(String id) {
		return this.typing != null && this.typing.id.equals(id) ? this.typing.text : "";
	}

	/** A field whose text only narrows what is shown. {@code hold} keeps it across layouts. */
	void search(String id, int x, int y, int w, Map<String, String> hold) {
		if (this.typing != null && this.typing.id.equals(id)) {
			hold.put(id, this.typing.text);
		}

		String now = hold.getOrDefault(id, "");
		field(id, x, y, w, now, 40, "Search", s -> hold.put(id, s));

		if (now.isEmpty() && (this.typing == null || !this.typing.id.equals(id))) {
			text(x + 4, y + 3, "Search", 0xFF8B8B8B);
		}
	}

	/** Reads 1200, 1.2k, -5 and 3M. Null for anything else. */
	static @Nullable Long parse(String s) {
		String t = s.strip().replace(",", "").toLowerCase(java.util.Locale.ROOT);
		double unit = t.endsWith("k") ? 1e3 : t.endsWith("m") ? 1e6 : t.endsWith("g") ? 1e9 : 1;

		try {
			double v = Double.parseDouble(unit == 1 ? t : t.substring(0, t.length() - 1)) * unit;
			return Double.isFinite(v) && Math.abs(v) < 1e15 ? Math.round(v) : null;
		} catch (NumberFormatException e) {
			return null;
		}
	}

	void number(String id, int x, int y, int w, long value, long least, long most, String tip, LongConsumer set) {
		field(id, x, y, w, Long.toString(value), 14, tip, s -> {
			Long v = parse(s);

			if (v != null && v != value) {
				set.accept(Math.clamp(v, least, most));
			}
		});
	}

	private void commit() {
		Typing t = this.typing;
		this.typing = null;

		if (t != null && !t.live) {
			t.done.accept(t.text);
		}
	}

	// ---- lists ----

	interface Row {
		void at(int i, int y);
	}

	/** Rows of one height, as many as fit; the scroller stands right of them when there are more. */
	void rows(String id, int x, int y, int w, int h, int height, int count, Row row) {
		int fit = Math.max(1, h / height);
		int most = Math.max(0, count - fit);
		int from = Math.clamp(this.scrolled.getOrDefault(id, 0), 0, most);
		this.scrolled.put(id, from);
		this.scrollers.add(new Scroller(this.x + x, this.y + y, w + SCROLLER, h, id, most));

		for (int i = from; i < Math.min(count, from + fit); i++) {
			row.at(i, y + (i - from) * height);
		}

		if (most > 0) {
			paint(x + w, y, h, (g, px, py, hot) -> Grey.scroller(g, px, py, h, fit, count, from));
		}
	}

	void scrollUp(String id) {
		this.scrolled.remove(id);
	}

	/** For tests: how far the page is scrolled. */
	int scrolled() {
		return this.scrolled.getOrDefault(BODY, 0);
	}

	boolean wheel(double x, double y, double by) {
		for (Scroller s : this.scrollers.reversed()) {
			if (x >= s.x && x < s.x + s.w && y >= s.y && y < s.y + s.h) {
				// A trackpad sends many small parts of a row.
				this.wheel = Math.signum(by) == Math.signum(this.wheel) ? this.wheel + by : by;
				int rows = (int) this.wheel;
				this.wheel -= rows;
				this.scrolled.merge(s.id, -rows, (a, b) -> Math.clamp(a + b, 0, s.most));
				return true;
			}
		}

		return false;
	}

	// ---- drawing ----

	private double wheel;

	private boolean over(Widget w, double x, double y) {
		return w.over(x, y) && (!w.inBody || seen(y));
	}

	private void draw(List<Widget> list, GuiGraphicsExtractor g, boolean live) {
		for (Widget w : list) {
			w.paint.at(g, this.left + w.x, this.top + w.y, live && this.sliding == null && over(w, g.mouseX() - this.left, g.mouseY() - this.top));
		}
	}

	/** {@code slots} are drawn with the body they are in. */
	void drawBase(GuiGraphicsExtractor g, Runnable slots) {
		boolean live = this.overlay == null;
		boolean cut = this.scrollers.stream().anyMatch(s -> s.id.equals(BODY));
		draw(this.base.stream().filter(w -> !w.inBody).toList(), g, live);

		if (cut) {
			finish(g);
			g.enableScissor(0, this.top + this.seenFrom, this.screenWide, this.top + this.seenTo);
		}

		draw(this.base.stream().filter(w -> w.inBody).toList(), g, live);
		slots.run();
		finish(g);

		if (cut) {
			g.disableScissor();
		}
	}

	void drawTop(GuiGraphicsExtractor g) {
		draw(this.over, g, true);
		finish(g);
	}

	/** At the mouse, on a ground that lets nothing through. */
	static void tooltip(GuiGraphicsExtractor g, Font font, List<Component> lines) {
		g.setTooltipForNextFrame(font, lines, Optional.empty(), g.mouseX(), g.mouseY(), TOOLTIP);
	}

	/** True if a widget here had something to say. */
	boolean tooltip(GuiGraphicsExtractor g) {
		for (Widget w : (this.overlay == null ? this.base : this.over).reversed()) {
			if (!w.tip.isEmpty() && over(w, g.mouseX() - this.left, g.mouseY() - this.top)) {
				// It would lie over what is being typed.
				if (this.typing == null || !this.typing.id.equals(w.name)) {
					tooltip(g, this.font, w.tip);
				}

				return true;
			}
		}

		return false;
	}

	// ---- input, relative to the panel ----

	/** True if the click was for a widget. What lies over the screen takes them all. */
	boolean click(double x, double y, MouseButtonEvent e) {
		int button = e.isLeftMouse() ? 0 : e.isRightMouse() ? 1 : 2;
		Widget hit = null;

		for (Widget w : this.overlay == null ? this.base : this.over) {
			hit = w.press != null && over(w, x, y) ? w : hit;
		}

		this.pressed = hit == null ? 0 : hit.x;
		this.pressedAt = x;
		boolean lies = this.overlay != null;

		if (lies && this.typing != null && this.typing.live && hit == null) {
			if (!this.overlay.covers(x + this.left, y + this.top)) {
				close();
			}

			return true;
		}

		// First, for the press may depend on it.
		if (this.typing != null && !this.typing.live) {
			commit();
		}

		if (hit != null) {
			hit.press.by(button);
		} else if (lies && !this.overlay.covers(x + this.left, y + this.top)) {
			close();
		}

		return lies || hit != null;
	}

	/** True while a handle is held. */
	boolean drag(double x) {
		if (this.sliding != null) {
			this.sliding.to(x);
		}

		return this.sliding != null;
	}

	boolean release() {
		Sliding s = this.sliding;
		this.sliding = null;

		if (s != null && this.slides.containsKey(s.id)) {
			this.slides.get(s.id).accept(s.value);
		}

		return s != null;
	}

	/** A screen with fields in it. */
	interface Typed {
		/** Whether the keys go into one now, and no letter means anything else. */
		boolean typing();
	}

	boolean typing() {
		return this.typing != null;
	}

	/** True if the key was for a field or for what lies over the screen. */
	boolean key(KeyEvent e) {
		if (this.typing == null) {
			if (this.overlay != null && e.isEscape()) {
				close();
				return true;
			}

			return this.overlay != null;
		}

		if (e.isEscape()) {
			this.typing = null;
			this.overlay = null;
		} else if (e.isConfirmation() && this.overlay != null && this.typing.live) {
			this.overlay.first();
		} else if (e.isConfirmation()) {
			commit();
		} else if (e.isPaste()) {
			insert(Minecraft.getInstance().keyboardHandler.getClipboard());
		} else if (e.key() == com.mojang.blaze3d.platform.InputConstants.KEY_BACKSPACE && !this.typing.text.isEmpty()) {
			this.typing.text = this.typing.text.substring(0, this.typing.text.offsetByCodePoints(this.typing.text.length(), -1));
		}

		return true;
	}

	private void insert(String s) {
		for (int i = 0; i < s.length() && this.typing.text.length() < this.typing.most; i++) {
			if (!Character.isISOControl(s.charAt(i))) {
				this.typing.text += s.charAt(i);
			}
		}
	}

	boolean typed(CharacterEvent e) {
		if (this.typing != null && e.isAllowedChatCharacter()) {
			insert(e.codepointAsString());
		}

		return this.typing != null;
	}

	/** The slot at this place of the plate. */
	@Nullable Cell cellAt(double x, double y) {
		return seen(y) ? this.cells.stream().filter(c -> x >= c.x - 1 && x < c.x + 17 && y >= c.y - 1 && y < c.y + 17).findFirst().orElse(null) : null;
	}

	/** For tests: the middle of the widget whose name or tooltip is this, or else starts like it, relative to the panel. */
	double @Nullable [] centre(String name) {
		List<Widget> all = (this.overlay == null ? this.base : this.over).reversed().stream().filter(w -> w.press != null && !name.isEmpty() && (!w.inBody || seen(w.y + w.h / 2.0))).toList();
		return all.stream().filter(w -> w.name.equals(name) || w.title().equals(name)).findFirst()
				.or(() -> all.stream().filter(w -> w.name.startsWith(name) || w.title().startsWith(name)).findFirst())
				.map(w -> new double[] {w.x + w.w / 2.0, w.y + w.h / 2.0}).orElse(null);
	}
}
