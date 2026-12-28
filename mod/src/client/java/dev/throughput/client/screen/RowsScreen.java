package dev.throughput.client.screen;

import dev.throughput.CreativeTab;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.bar.Bar;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.ChatFormatting;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * All ten rows of the toolbar, and everything there is to put into them. It moves no goods: what one chooses here says what a
 * slot is for, whether one has any or not.
 */
public final class RowsScreen extends Screen {
	private static final int CELL = 18;
	private static final int EDGE = 7;
	private static final int HEAD = 18;
	/** The numbers of the rows. */
	private static final int NUMBERS = 16;
	private static final int SCROLLER = 9;
	private static final int FOOT = 24;
	private static final int PALE = 0xA08B8B8B;

	/** What it can be put into: a thing and its name to look for. */
	private record Entry(ItemStack stack, String name) {
	}

	/** Opened to choose for one place, and closed when that is done. */
	private final boolean once;
	/** The place to choose for, of all ninety; -1 for none. */
	private int chosen;
	private int quality = -1;
	private List<Entry> all = List.of();
	private List<Entry> shown = List.of();
	private String search = "";
	private int from;
	private int columns;
	private int left;
	private int top;
	private int wide;
	private int high;
	private EditBox find;
	private boolean dragging;

	/** @param place of all ninety the one to choose for, or -1 to look at them all */
	public RowsScreen(int place) {
		super(Component.translatable("screen.throughput.toolbar"));
		this.once = place >= 0;
		this.chosen = place;
	}

	private @Nullable Protos protos() {
		return ThroughputClient.any() == null ? null : ThroughputClient.any().protos();
	}

	private int rowsAt() {
		return this.left + this.wide - EDGE - Rows.WIDE * CELL;
	}

	private int listHigh() {
		return Rows.COUNT * CELL - 18;
	}

	@Override
	protected void init() {
		this.columns = Math.clamp((this.width - 8 - 2 * EDGE - SCROLLER - 6 - NUMBERS - Rows.WIDE * CELL) / CELL, 4, 9);
		this.wide = 2 * EDGE + this.columns * CELL + SCROLLER + 6 + NUMBERS + Rows.WIDE * CELL;
		this.high = HEAD + Rows.COUNT * CELL + FOOT;
		this.left = (this.width - this.wide) / 2;
		this.top = Math.max(0, (this.height - this.high) / 2);
		this.all = things();
		int listWide = this.columns * CELL + SCROLLER - 1;
		Protos p = protos();
		boolean graded = p != null && qualities(p).size() > 1;
		this.find = new EditBox(this.font, this.left + EDGE, this.top + HEAD, listWide, 14, Component.translatable("screen.throughput.toolbar.search"));
		this.find.setHint(Component.translatable("screen.throughput.toolbar.search").withStyle(EditBox.SEARCH_HINT_STYLE));
		this.find.setValue(this.search);
		this.find.setResponder(s -> {
			this.search = s;
			this.from = 0;
			look();
		});
		addRenderableWidget(this.find);

		if (this.once) {
			setInitialFocus(this.find);
		}

		int foot = this.top + HEAD + Rows.COUNT * CELL + 4;
		boolean two = Bar.rows().above() >= 0;
		addRenderableWidget(Button.builder(Component.translatable(two ? "screen.throughput.toolbar.two" : "screen.throughput.toolbar.one"),
				b -> Bar.ask(Toolbar.ABOVE, Bar.rows().above() >= 0 ? -1 : (Bar.rows().hand() + 1) % Rows.COUNT)).bounds(rowsAt(), foot, Rows.WIDE * CELL, 15).build());

		if (graded) {
			if (this.quality < 0) {
				this.quality = p.baseQuality;
			}

			addRenderableWidget(Button.builder(Component.translatable("screen.throughput.toolbar.quality", Names.of(Names.Kind.QUALITY, p.qualities.get(this.quality).name())), b -> {
				List<Integer> known = qualities(p);
				this.quality = known.get((known.indexOf(this.quality) + 1) % known.size());
				rebuildWidgets();
			}).bounds(this.left + EDGE, foot, listWide, 15).build());
		}

		look();
	}

	private static List<Integer> qualities(Protos p) {
		List<Integer> out = new ArrayList<>();

		for (int i = 0; i < p.qualities.size(); i++) {
			if (!p.qualities.get(i).name().contains("unknown")) {
				out.add(i);
			}
		}

		out.sort(java.util.Comparator.comparingInt(i -> p.qualities.get(i).level()));
		return out;
	}

	/** The factory's first, then all that Minecraft shows in its Creative menu. */
	private List<Entry> things() {
		List<ItemStack> out = new ArrayList<>();
		Protos p = protos();

		if (p != null) {
			int q = this.quality < 0 ? p.baseQuality : this.quality;
			CreativeTab.items(p).forEach(i -> out.add(Throughput.stack(p, i, q, 1)));
		}

		if (this.minecraft.player != null) {
			CreativeModeTabs.tryRebuildTabContents(this.minecraft.player.connection.enabledFeatures(), this.minecraft.options.operatorItemsTab().get(), this.minecraft.player.registryAccess());
			CreativeModeTabs.searchTab().getDisplayItems().stream().filter(s -> !s.is(Throughput.ITEM)).forEach(out::add);
		}

		return out.stream().map(s -> new Entry(s, s.getHoverName().getString().toLowerCase(Locale.ROOT))).toList();
	}

	private void look() {
		String[] words = this.search.strip().toLowerCase(Locale.ROOT).split(" +");
		this.shown = this.all.stream().filter(e -> Arrays.stream(words).allMatch(e.name::contains)).toList();
		this.from = Math.clamp(this.from, 0, most());
	}

	private int fit() {
		return listHigh() / CELL;
	}

	private int most() {
		return Math.max(0, (this.shown.size() + this.columns - 1) / this.columns - fit());
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	@Override
	public boolean isInGameUi() {
		return true;
	}

	private int above = -1;

	@Override
	public void tick() {
		super.tick();

		// The server has answered.
		if (this.above != Bar.rows().above()) {
			this.above = Bar.rows().above();
			rebuildWidgets();
		}
	}

	// ---- what is where ----

	/** The place under the mouse, of all ninety, or -1. */
	private int placeAt(double x, double y) {
		int c = (int) Math.floor((x - rowsAt()) / CELL);
		int r = (int) Math.floor((y - this.top - HEAD) / CELL);
		return c >= 0 && c < Rows.WIDE && r >= 0 && r < Rows.COUNT ? r * Rows.WIDE + c : -1;
	}

	/** The row whose number is under the mouse, or -1. */
	private int numberAt(double x, double y) {
		int r = (int) Math.floor((y - this.top - HEAD) / CELL);
		return x >= rowsAt() - NUMBERS && x < rowsAt() && r >= 0 && r < Rows.COUNT ? r : -1;
	}

	private @Nullable Entry entryAt(double x, double y) {
		int c = (int) Math.floor((x - this.left - EDGE) / CELL);
		int r = (int) Math.floor((y - this.top - HEAD - 18) / CELL);
		int i = (this.from + r) * this.columns + c;
		return c >= 0 && c < this.columns && r >= 0 && r < fit() && i < this.shown.size() ? this.shown.get(i) : null;
	}

	private boolean overScroller(double x, double y) {
		int sx = this.left + EDGE + this.columns * CELL + 2;
		return x >= sx && x < sx + 6 && y >= this.top + HEAD + 18 && y < this.top + HEAD + 18 + listHigh();
	}

	/** For tests: the middle of a place, of a row's number (from -1 down) or of the first thing shown, in this screen's pixels. */
	public int[] middle(int what) {
		return what >= 0 ? new int[] {rowsAt() + what % Rows.WIDE * CELL + 9, this.top + HEAD + what / Rows.WIDE * CELL + 9}
				: new int[] {rowsAt() - NUMBERS / 2, this.top + HEAD + (-1 - what) * CELL + 9};
	}

	public int[] first() {
		return new int[] {this.left + EDGE + 9, this.top + HEAD + 18 + 9};
	}

	/** For tests: the names of what is shown. */
	public List<String> names() {
		return this.shown.stream().map(Entry::name).toList();
	}

	// ---- mouse and keys ----

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean twice) {
		double x = event.x();
		double y = event.y();
		int place = placeAt(x, y);
		int row = numberAt(x, y);
		Entry e = entryAt(x, y);

		if (!event.isLeftMouse() && !event.isRightMouse() && !event.isMiddleMouse()) {
			return super.mouseClicked(event, twice);
		} else if (place >= 0) {
			boolean clear = event.isRightMouse() || event.isMiddleMouse();

			if (clear) {
				Bar.set(place, null);
			}

			this.chosen = clear || this.chosen == place ? -1 : place;
			return true;
		} else if (row >= 0) {
			Bar.ask(event.isRightMouse() ? Toolbar.ABOVE : Toolbar.ROW, event.isRightMouse() && Bar.rows().above() == row ? -1 : row);
			return true;
		} else if (e != null) {
			if (this.chosen >= 0 && event.isLeftMouse()) {
				Bar.set(this.chosen, e.stack);

				if (this.once) {
					onClose();
				}
			}

			return true;
		} else if (overScroller(x, y)) {
			this.dragging = true;
			drag(y);
			return true;
		}

		return super.mouseClicked(event, twice);
	}

	private void drag(double y) {
		this.from = Math.clamp(Math.round((y - this.top - HEAD - 18 - 6) / (listHigh() - 12) * most()), 0, most());
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		if (this.dragging) {
			drag(event.y());
			return true;
		}

		return super.mouseDragged(event, dx, dy);
	}

	@Override
	public boolean mouseReleased(MouseButtonEvent event) {
		this.dragging = false;
		return super.mouseReleased(event);
	}

	@Override
	public boolean mouseScrolled(double x, double y, double across, double up) {
		if (x < rowsAt() - NUMBERS) {
			this.from = Math.clamp(this.from - (int) Math.signum(up), 0, most());
			return true;
		}

		return super.mouseScrolled(x, y, across, up);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (super.keyPressed(event)) {
			return true;
		}

		if (!this.find.isFocused() && (Bar.ALL.matches(event) || this.minecraft.options.keyInventory.matches(event))) {
			onClose();
			return true;
		}

		return false;
	}

	// ---- drawing ----

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);
		Rows rows = Bar.rows();
		int at = this.top + HEAD;
		int right = rowsAt();
		Grey.panel(g, this.left, this.top, this.wide, this.high);
		g.text(this.font, this.title, this.left + EDGE + 1, this.top + 6, Grey.TEXT, false);
		Component hint = Component.translatable(this.chosen >= 0 ? "screen.throughput.toolbar.choose" : "screen.throughput.toolbar.hint");
		g.text(this.font, hint, right + Rows.WIDE * CELL - this.font.width(hint), this.top + 6, Grey.DIM, false);

		for (int i = 0; i < fit() * this.columns; i++) {
			int n = this.from * this.columns + i;
			int x = this.left + EDGE + i % this.columns * CELL;
			int y = at + 18 + i / this.columns * CELL;
			Grey.slot(g, x, y);

			if (n < this.shown.size()) {
				g.fakeItem(this.shown.get(n).stack, x + 1, y + 1);
			}
		}

		Grey.scroller(g, this.left + EDGE + this.columns * CELL + 2, at + 18, listHigh(), fit(), Math.max(fit(), most() + fit()), this.from);

		for (int r = 0; r < Rows.COUNT; r++) {
			drawRow(g, rows, r, right, at + r * CELL);
		}

		point(g);
	}

	private void drawRow(GuiGraphicsExtractor g, Rows rows, int r, int x0, int y) {
		boolean hand = r == rows.hand();
		boolean over = r == rows.above();
		String n = Integer.toString(r + 1);

		if (hand || over) {
			Grey.well(g, x0 - NUMBERS, y, NUMBERS - 1, CELL, hand ? 0xFF373737 : 0xFF8B8B8B);
		}

		g.text(this.font, n, x0 - NUMBERS / 2 - this.font.width(n) / 2, y + 5, hand || over ? 0xFFFFFFFF : Grey.TEXT, false);
		List<Rows.@Nullable Place> places = rows.row(r);

		for (int s = 0; s < Rows.WIDE; s++) {
			int x = x0 + s * CELL;
			Rows.Place p = places.get(s);
			ItemStack there = hand ? this.minecraft.player.getInventory().getItem(s) : ItemStack.EMPTY;
			Grey.slot(g, x, y);

			if (!there.isEmpty()) {
				g.item(there, x + 1, y + 1);
				g.itemDecorations(this.font, there, x + 1, y + 1, Bar.number(there));
			} else if (p != null) {
				int n1 = Bar.carried(this.minecraft.player, p);
				Bar.thing(g, p.thing().create(), x + 1, y + 1, n1, n1 == 0, PALE);
			}

			if (p != null && p.set()) {
				Bar.mark(g, x + 1, y + 1);
			}

			if (this.chosen == r * Rows.WIDE + s) {
				g.fill(x, y, x + 18, y + 1, 0xFFFFFFFF);
				g.fill(x, y + 17, x + 18, y + 18, 0xFFFFFFFF);
				g.fill(x, y, x + 1, y + 18, 0xFFFFFFFF);
				g.fill(x + 17, y, x + 18, y + 18, 0xFFFFFFFF);
				g.fill(x + 1, y + 1, x + 17, y + 17, 0x40FFFFFF);
			}
		}
	}

	/** What the mouse is on. */
	private void point(GuiGraphicsExtractor g) {
		int place = placeAt(g.mouseX(), g.mouseY());
		int row = numberAt(g.mouseX(), g.mouseY());
		Entry e = entryAt(g.mouseX(), g.mouseY());

		if (e != null) {
			int i = this.shown.indexOf(e) - this.from * this.columns;
			glow(g, this.left + EDGE + i % this.columns * CELL, this.top + HEAD + 18 + i / this.columns * CELL);
			g.setTooltipForNextFrame(this.font, e.stack, g.mouseX(), g.mouseY());
		} else if (place >= 0) {
			glow(g, rowsAt() + place % Rows.WIDE * CELL, this.top + HEAD + place / Rows.WIDE * CELL);
			Rows rows = Bar.rows();
			Rows.Place p = rows.place(place / Rows.WIDE, place % Rows.WIDE);
			ItemStack there = place / Rows.WIDE == rows.hand() ? this.minecraft.player.getInventory().getItem(place % Rows.WIDE) : ItemStack.EMPTY;
			List<Component> lines = new ArrayList<>();

			if (!there.isEmpty() || p != null) {
				lines.add((there.isEmpty() ? p.thing().create() : there).getHoverName());
			}

			if (p != null) {
				lines.add(Component.translatable("screen.throughput.toolbar.carried", Bar.carried(this.minecraft.player, p)).withStyle(ChatFormatting.GRAY));
				lines.add(Component.translatable(p.set() ? "screen.throughput.toolbar.set" : "screen.throughput.toolbar.was").withStyle(ChatFormatting.GRAY));
			}

			if (!lines.isEmpty()) {
				g.setComponentTooltipForNextFrame(this.font, lines, g.mouseX(), g.mouseY());
			}
		} else if (row >= 0) {
			g.setComponentTooltipForNextFrame(this.font, List.of(Component.translatable("screen.throughput.toolbar.row", row + 1),
					Component.translatable("screen.throughput.toolbar.row.take").withStyle(ChatFormatting.GRAY),
					Component.translatable("screen.throughput.toolbar.row.above").withStyle(ChatFormatting.GRAY)), g.mouseX(), g.mouseY());
		}
	}

	private static void glow(GuiGraphicsExtractor g, int x, int y) {
		g.fill(x + 1, y + 1, x + 17, y + 17, 0x60FFFFFF);
	}
}
