package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Consumer;
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/**
 * The widgets of a screen. They are laid out afresh every tick from what the
 * core reports, so a widget never holds state of the factory: it shows a value
 * and says what to do when pressed. All that is kept here is what belongs to the
 * player: how far a list is scrolled, the text being typed and the open picker.
 *
 * <p>Positions are relative to the panel's corner.
 */
final class Ui {
	static final int ROW = 14;
	/** Its pictures are {@code tooltip/opaque_background} and {@code tooltip/opaque_frame} among the sprites. */
	private static final Identifier TOOLTIP = Throughput.id("opaque");

	interface Paint {
		/** {@code x, y} on screen; {@code hot} under the mouse. */
		void at(GuiGraphicsExtractor g, int x, int y, boolean hot);
	}

	/** {@code button} is 0 for left, 1 for right, 2 for middle. */
	interface Press {
		void by(int button);
	}

	/** {@code name} is what tests find it by. */
	private record Widget(int x, int y, int w, int h, String name, Paint paint, @Nullable Press press, List<Component> tip) {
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

	/** An icon that waits until the wells of all slots are drawn. {@code cover} goes over it, {@code lit} over its count as well; 0 for neither. */
	private record Held(Icons.Icon icon, int x, int y, @Nullable String count, int right, int bottom, int cover, int lit) {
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
	private final List<Widget> base = new ArrayList<>();
	private final List<Widget> top = new ArrayList<>();
	private final List<Scroller> scrollers = new ArrayList<>();
	private List<Widget> layer = this.base;
	private final Map<String, Integer> scrolled = new HashMap<>();
	private final List<Held> held = new ArrayList<>();
	private @Nullable Typing typing;

	/** Whether the keys go into a field now. */
	boolean typing() {
		return this.typing != null;
	}
	private @Nullable Picker picker;

	Ui(Font font) {
		this.font = font;
	}

	// ---- one layout ----

	void begin() {
		this.cells.clear();
		this.base.clear();
		this.top.clear();
		this.scrollers.clear();
		this.layer = this.base;

		if (this.typing != null) {
			this.typing.seen = false;
		}
	}

	void end(Protos p) {
		if (this.picker != null) {
			this.layer = this.top;
			this.scrollers.clear();
			this.picker.build(this, p);
		}

		// What it belonged to is gone.
		if (this.typing != null && !this.typing.seen) {
			this.typing = null;
		}
	}

	void open(Picker p) {
		commit();
		this.picker = p;
		this.scrolled.remove(Picker.SCROLL);
		type(Picker.SEARCH, "", 40, true, s -> {
		});
	}

	void closePicker() {
		this.picker = null;
		this.typing = null;
	}

	boolean picking() {
		return this.picker != null;
	}

	/** Forgets what was typed or opened on another page. */
	void leave() {
		closePicker();
		this.scrolled.clear();
	}

	// ---- widgets ----

	void add(int x, int y, int w, int h, String name, Paint paint, @Nullable Press press, List<Component> tip) {
		this.layer.add(new Widget(x, y, w, h, name, paint, press, tip));
	}

	/** Something only to look at. */
	void paint(int x, int y, Paint paint) {
		add(x, y, 0, 0, "", paint, null, List.of());
	}

	void text(int x, int y, String s, int color) {
		paint(x, y, (g, px, py, hot) -> g.text(this.font, s, px, py, color, false));
	}

	/** Ends at {@code x}. */
	void right(int x, int y, String s, int color) {
		text(x - this.font.width(s), y, s, color);
	}

	private String cut(String s, int w) {
		return this.font.width(s) <= w ? s : this.font.plainSubstrByWidth(s, w - this.font.width("..")) + "..";
	}

	/** Cut to fit; the whole of it is in the tooltip then. */
	void fit(int x, int y, int w, String s, int color) {
		String shown = cut(s, w);
		add(x, y, w, 9, s, (g, px, py, hot) -> g.text(this.font, shown, px, py, color, false), null,
				shown.equals(s) ? List.of() : List.of(Component.literal(s)));
	}

	/** A label on the left and its value at the right edge. */
	void fact(int x, int y, int w, String label, String value) {
		text(x, y, label, Style.DIM);
		String v = cut(value, Math.max(20, w - this.font.width(label) - 6));
		right(x + w, y, v, Style.TEXT);
	}

	static List<Component> tip(String... lines) {
		List<Component> out = new ArrayList<>();

		for (String s : lines) {
			out.add(out.isEmpty() ? Component.literal(s) : Component.literal(s).withColor(Style.DIM));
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

	void button(int x, int y, int w, String label, String tip, Runnable press) {
		String shown = cut(label, w - 4);
		add(x, y, w, 12, label, (g, px, py, hot) -> {
			Style.plate(g, px, py, w, 12);
			g.text(this.font, shown, px + (w - this.font.width(shown)) / 2, py + 2, hot ? Style.AMBER : Style.TEXT, false);
		}, left(press), tip.isEmpty() ? List.of() : tip(tip));
	}

	/** A lamp that is lit while it holds, with a label if there is room for one. */
	void toggle(int x, int y, int w, String label, boolean on, String tip, Runnable press) {
		String shown = w < 20 ? "" : cut(label, w - 11);
		add(x, y, w, 10, label, (g, px, py, hot) -> {
			Style.lamp(g, px, py + 1, on ? Style.AMBER : 0xFF1A1B1B);
			g.text(this.font, shown, px + 10, py, hot ? Style.AMBER : on ? Style.TEXT : Style.DIM, false);
		}, left(press), tip.isEmpty() ? shown.equals(label) ? List.of() : tip(label) : tip(tip));
	}

	/** Steps through some options, backwards with the right button. */
	void choice(int x, int y, int w, List<String> options, int value, String tip, IntConsumer set) {
		String shown = cut(value >= 0 && value < options.size() ? options.get(value) : "?", w - 4);
		add(x, y, w, 12, tip, (g, px, py, hot) -> {
			Style.plate(g, px, py, w, 12);
			g.text(this.font, shown, px + (w - this.font.width(shown)) / 2, py + 2, hot ? Style.TEXT : Style.AMBER, false);
		}, b -> set.accept(Math.floorMod(value + (b == 1 ? -1 : 1), options.size())), tip(tip));
	}

	/** An icon in a well, 18 pixels square with its edge. */
	void icon(int x, int y, Icons.Icon icon, @Nullable String count, List<Component> tip, @Nullable Press press) {
		add(x, y, 18, 18, tip.isEmpty() ? "" : tip.getFirst().getString(), (g, px, py, hot) -> {
			Style.slot(g, px + 1, py + 1);
			hold(icon, px + 1, py + 1, count, px + 18, py + 18, 0, hot && press != null);
		}, press, tip);
	}

	/**
	 * An icon of 16 by 16 pixels and what belongs to it, drawn by {@link #finish}. The game puts into one draw what follows each other and
	 * wants the same texture, so a well, an icon and a count in turns were three draws to a slot; all of a kind together are one for all slots.
	 */
	void hold(Icons.Icon icon, int x, int y, @Nullable String count, int right, int bottom, int cover, boolean lit) {
		this.held.add(new Held(icon, x, y, count, right, bottom, cover, lit ? 0x50E0A030 : 0));
	}

	/** Draws the icons that wait: all of them, then all that lies over them. */
	void finish(GuiGraphicsExtractor g) {
		if (this.held.isEmpty()) {
			return;
		}

		g.nextStratum();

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
			if (h.lit != 0) {
				g.fill(h.x, h.y, h.x + 16, h.y + 16, h.lit);
			}
		}

		this.held.clear();
	}

	/** Small, to leave the picture alone; long ones shrink rather than run into the next slot. Ends at {@code x, y}. */
	private static void count(GuiGraphicsExtractor g, Font font, String count, int x, int y) {
		float size = Math.min(0.75f, 17f / font.width(count));
		g.pose().pushMatrix();
		g.pose().translate(x - font.width(count) * size, y - 8 * size);
		g.pose().scale(size, size);
		g.text(font, count, 0, 0, 0xFFFFFFFF, true);
		g.pose().popMatrix();
	}

	void bar(int x, int y, int w, int h, double full, int color) {
		paint(x, y, (g, px, py, hot) -> Style.bar(g, px, py, w, h, (float) full, color));
	}

	void line(int x, int y, int w) {
		paint(x, y, (g, px, py, hot) -> g.fill(px, py, px + w, py + 1, 0xFF4A4A47));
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

		add(x, y, w, 12, id, (g, px, py, hot) -> {
			boolean busy = this.typing != null && this.typing.id.equals(id);
			String s = busy ? this.typing.text : value;
			Style.well(g, px, py, w, 12);

			if (hot || busy) {
				g.outline(px, py, w, 12, busy ? Style.AMBER : Style.DIM);
			}

			// While typing, the end is what matters.
			while (busy && this.font.width(s) > w - 8) {
				s = s.substring(1);
			}

			s = busy ? s : cut(s, w - 6);
			g.text(this.font, s, px + 3, py + 2, busy ? 0xFFFFFFFF : Style.TEXT, false);

			if (busy && System.nanoTime() / 500_000_000L % 2 == 0) {
				int end = px + 3 + this.font.width(s);
				g.fill(end, py + 2, end + 1, py + 10, Style.AMBER);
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
			text(x + 4, y + 2, "Search", Style.DIM);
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

	/** Rows of one height, as many as fit, with a gauge at the right when there are more. */
	void rows(String id, int x, int y, int w, int h, int height, int count, Row row) {
		int fit = Math.max(1, h / height);
		int most = Math.max(0, count - fit);
		int from = Math.clamp(this.scrolled.getOrDefault(id, 0), 0, most);
		this.scrolled.put(id, from);
		this.scrollers.add(new Scroller(x, y, w, h, id, most));

		for (int i = from; i < Math.min(count, from + fit); i++) {
			row.at(i, y + (i - from) * height);
		}

		if (most > 0) {
			paint(x + w - 4, y, (g, px, py, hot) -> {
				Style.well(g, px, py, 4, h);
				int size = Math.max(6, (h - 2) * fit / count);
				int at = (h - 2 - size) * from / most;
				g.fill(px + 1, py + 1 + at, px + 3, py + 1 + at + size, Style.AMBER);
			});
		}
	}

	boolean wheel(double x, double y, double by) {
		for (Scroller s : this.scrollers.reversed()) {
			if (x >= s.x && x < s.x + s.w && y >= s.y && y < s.y + s.h) {
				this.scrolled.merge(s.id, -(int) Math.signum(by), (a, b) -> Math.clamp(a + b, 0, s.most));
				return true;
			}
		}

		return false;
	}

	// ---- drawing ----

	private static void draw(List<Widget> list, GuiGraphicsExtractor g, int x, int y, boolean live) {
		for (Widget w : list) {
			w.paint.at(g, x + w.x, y + w.y, live && w.over(g.mouseX() - x, g.mouseY() - y));
		}
	}

	void drawBase(GuiGraphicsExtractor g, int x, int y) {
		draw(this.base, g, x, y, this.picker == null);
	}

	void drawTop(GuiGraphicsExtractor g, int x, int y) {
		draw(this.top, g, x, y, true);
	}

	/** At the mouse, on a ground that lets nothing through. */
	static void tooltip(GuiGraphicsExtractor g, Font font, List<Component> lines) {
		g.setTooltipForNextFrame(font, lines, Optional.empty(), g.mouseX(), g.mouseY(), TOOLTIP);
	}

	/** True if a widget here had something to say. */
	boolean tooltip(GuiGraphicsExtractor g, int x, int y) {
		for (Widget w : (this.picker == null ? this.base : this.top).reversed()) {
			if (!w.tip.isEmpty() && w.over(g.mouseX() - x, g.mouseY() - y)) {
				tooltip(g, this.font, w.tip);
				return true;
			}
		}

		return false;
	}

	// ---- input, relative to the panel ----

	/** True if the click was for a widget. An open picker takes them all. */
	boolean click(double x, double y, MouseButtonEvent e) {
		int button = e.isLeftMouse() ? 0 : e.isRightMouse() ? 1 : 2;
		Widget hit = null;

		for (Widget w : this.picker == null ? this.base : this.top) {
			hit = w.press != null && w.over(x, y) ? w : hit;
		}

		if (this.picker != null) {
			if (hit != null) {
				hit.press.by(button);
			} else if (!this.picker.covers(x, y)) {
				closePicker();
			}

			return true;
		}

		// First, for the press may depend on it.
		commit();

		if (hit != null) {
			hit.press.by(button);
		}

		return hit != null;
	}

	/** True if the key was for a field or a picker. */
	boolean key(KeyEvent e) {
		if (this.typing == null) {
			if (this.picker != null && e.isEscape()) {
				closePicker();
				return true;
			}

			return this.picker != null;
		}

		if (e.isEscape()) {
			this.typing = null;
			this.picker = null;
		} else if (e.isConfirmation() && this.picker != null && this.typing.live) {
			this.picker.first();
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

	/** For tests: the middle of the widget whose name or tooltip is this, or else starts like it, relative to the panel. */
	double @Nullable [] centre(String name) {
		List<Widget> all = (this.picker == null ? this.base : this.top).reversed().stream().filter(w -> w.press != null && !name.isEmpty()).toList();
		return all.stream().filter(w -> w.name.equals(name) || w.title().equals(name)).findFirst()
				.or(() -> all.stream().filter(w -> w.name.startsWith(name) || w.title().startsWith(name)).findFirst())
				.map(w -> new double[] {w.x + w.w / 2.0, w.y + w.h / 2.0}).orElse(null);
	}
}
