package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.MachinePicture;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.OpenPayload;
import dev.throughput.world.SimMenu;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.ChatFormatting;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/**
 * What every machine screen shares: on the left what one carries, on the right
 * the machine with its name, its state, its picture and then what a subclass
 * lays out in {@link #main}; one above the other where the window is too narrow
 * for both. Pages that depend only on what the core reports, such as the one for
 * circuits, are added to every screen by {@link Pages} and have a button beside
 * the name. Slots, clicks, drags, tooltips and settings are handled here. The
 * screen shows the sim as it is each tick and changes it only by asking: nothing
 * moves on screen until the sim has moved it.
 */
public abstract class SimScreen extends AbstractContainerScreen<SimMenu> implements Ui.Typed {
	/** Ten slots: what a machine's part of the screen is wide. A page that stands alone has more. */
	static final int INNER = 180;
	static final int WIDE = 216;
	/** The most a page that stands alone has. All go by what is in them, but are never lower than these. */
	private static final int HIGH = 232;
	private static final int LOW = 190;
	private static final int ALONE_LOW = 110;
	/** Name and state. */
	private static final int HEAD = 29;
	static final int WIDE_HIGH = HIGH - HEAD - 7;
	private static final int EDGE = 8;
	/** What one carries: as wide as the game's own, and the height of its slots. */
	static final int CARRIED = 176;
	static final int SLOTS = 76;
	private static final int GAP = 2;
	private static final int PLATE = INNER + 2 * EDGE + 2;
	private static final int PICTURE = 92;
	/** Behind the machine. */
	private static final int BACK = 0xFF555555;
	private static final int SHUT = 0x70C02018;
	static final int COLUMNS = INNER / 18;
	private static final List<String> COLOURS = List.of("Red", "Green", "Blue");
	private static final int FIRST_COLOUR = 0xB03A2E;

	interface Build {
		void build(Ui ui, EntityDetail d, Protos p);
	}

	/** One that stands {@code alone} hides what one carries and is {@link #WIDE}. */
	record Page(String name, Icons.Icon icon, boolean alone, Build layout) {
	}

	/** A small button beside the name that does something at once. */
	record Tool(String name, Icons.Icon icon, Runnable press) {
	}

	private record Box(int x, int y, int w, int h) {
	}

	/** Null until the first answer, and once the machine is gone. */
	protected @Nullable EntityDetail detail;
	protected final Ui ui;
	private final Pages shared = new Pages(this);
	private List<Page> pages = List.of();
	private String open = "";
	private boolean alone;
	/** The most that was on the open page so far, for the plate not to jump. */
	private int need;
	/** The machine's plate; {@code leftPos, topPos} is its corner, and the rest is relative to that. */
	private int wide;
	private int high;
	private @Nullable Box carried;
	private @Nullable Box picture;
	private Box inside = new Box(0, 0, 0, 0);
	private final List<Ui.Cell> dragged = new ArrayList<>();
	private int dragButton = -1;
	/** The cross of a chest is in hand. */
	private boolean shutting;

	SimScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title, CARRIED + GAP + PLATE, HIGH);
		this.ui = new Ui(this.font);
	}

	/** The first page. */
	protected abstract void main(Ui ui, EntityDetail d, Protos p);

	/** This class's own pages, first of all {@link #main}. */
	protected List<Page> pages(EntityDetail d, Protos p) {
		return List.of(new Page("Machine", Icons.NONE, false, this::main));
	}

	protected List<Tool> tools(EntityDetail d) {
		return List.of();
	}

	/** Puts all of these in order. */
	protected Tool sort(EntityDetail d, int... roles) {
		return new Tool("Sort", Icons.own(Items.HOPPER), () -> held(d, roles).forEach(i -> push(Action.sort(this.menu.entity, i.role()))));
	}

	protected static @Nullable Protos protos() {
		SimClient sim = ThroughputClient.sim();
		return sim == null ? null : sim.protos();
	}

	protected static void push(Action action, boolean cursor) {
		SimClient sim = ThroughputClient.sim();

		if (sim != null) {
			sim.push(action, cursor);
		}
	}

	protected static void push(Action action) {
		push(action, false);
	}

	/** Asks for the screen of another entity, which has to be in reach. */
	protected static void visit(int entity) {
		ClientPlayNetworking.send(new OpenPayload(entity));
	}

	// ---- settings ----

	/**
	 * Settings travel whole, so one change must build on the last. Changes wait
	 * here until the core reports the one before; only then is the next made, to
	 * a fresh copy of what it reports.
	 *
	 * @param now the action that would leave everything as it is
	 */
	private record Edit<T>(Function<EntityDetail, @Nullable T> read, Function<T, Action> now, Function<T, Action> change) {
		@Nullable Action apply(EntityDetail d, boolean changed) {
			T t = this.read.apply(d);

			try {
				return t == null ? null : (changed ? this.change : this.now).apply(t);
			} catch (IndexOutOfBoundsException e) {
				// The line it was for is gone.
				return null;
			}
		}
	}

	/** Ticks to wait for a change to show before taking it as refused. */
	private static final int PATIENCE = 20;
	private final Deque<Edit<?>> edits = new ArrayDeque<>();
	private @Nullable Edit<?> sent;
	private byte[] sentBytes = {};
	private int waited;

	protected <T> void edit(Function<EntityDetail, @Nullable T> read, Function<T, Action> now, Function<T, Action> change) {
		this.edits.add(new Edit<>(read, now, change));
	}

	protected <T> void edit(Part<T> part, Function<T, Action> now, Function<T, Action> change) {
		this.edits.add(new Edit<>(d -> d.part(part), now, change));
	}

	/** For settings that are changed in place. */
	protected <T> void change(Part<T> part, Function<T, Action> now, Consumer<T> change) {
		edit(part, now, t -> {
			change.accept(t);
			return now.apply(t);
		});
	}

	private void settle(EntityDetail d) {
		if (this.sent != null) {
			Action now = this.sent.apply(d, false);

			if (now == null || Arrays.equals(now.payload(), this.sentBytes) || ++this.waited > PATIENCE) {
				this.sent = null;
			}
		}

		while (this.sent == null && !this.edits.isEmpty()) {
			Edit<?> e = this.edits.poll();
			Action a = e.apply(d, true);

			if (a != null) {
				push(a);
				this.sent = e;
				this.sentBytes = a.payload();
				this.waited = 0;
			}
		}
	}

	// ---- layout ----

	private void refresh() {
		SimClient sim = ThroughputClient.sim();
		Protos p = protos();
		this.detail = sim == null ? null : sim.detail(this.menu.entity);
		this.ui.begin();

		if (this.detail == null || p == null) {
			return;
		}

		settle(this.detail);
		List<Page> all = new ArrayList<>(pages(this.detail, p));
		all.addAll(this.shared.of(this.detail));
		this.pages = all;
		Page page = all.stream().filter(k -> k.name.equals(this.open)).findFirst().orElse(all.getFirst());
		this.open = page.name;

		if (page.alone != this.alone) {
			this.alone = page.alone;
			arrange();
		}

		lay(page, p);

		if (this.ui.bottom() > this.need) {
			this.need = this.ui.bottom();
			arrange();
			this.ui.begin();
			lay(page, p);
		}

		this.ui.end(p);
	}

	private void lay(Page page, Protos p) {
		head(this.detail, page);
		this.ui.body(this.inside.x, this.inside.y, this.inside.w, this.inside.h, this.need);
		page.layout.build(this.ui, this.detail, p);

		if (page == this.pages.getFirst()) {
			rest(this.detail);
		}
	}

	/** Whatever slots the machine has and its page did not show. */
	private void rest(EntityDetail d) {
		blocks(d.inventories().stream().filter(i -> this.ui.cells.stream().noneMatch(c -> c.role() == i.role())).toList(), this.ui.bottom() == 0 ? 0 : this.ui.bottom() + 4);
	}

	/** Its name and state at the left, small buttons and the cross at the right. */
	private void head(EntityDetail d, Page now) {
		int x = this.wide - EDGE - 14;
		this.ui.area(0, 0, this.wide, this.high);
		this.ui.add(x, 7, 14, 14, "Close", (g, px, py, hot) -> Grey.cross(g, px, py, hot), b -> onClose(), Ui.tip("Close"));

		for (Page k : this.pages.subList(1, this.pages.size()).reversed()) {
			x -= 20;
			this.ui.button(x, 5, k.icon, k == now, k.name, () -> turn(k == now ? this.pages.getFirst().name : k.name));
		}

		if (now == this.pages.getFirst()) {
			for (Tool t : tools(d)) {
				x -= 20;
				this.ui.button(x, 5, t.icon, false, t.name, t.press);
			}
		}

		this.ui.fit(EDGE, 7, x - EDGE - 4, this.title.getString(), Grey.TEXT);
		State state = State.of(d);

		if (!state.text().isEmpty()) {
			this.ui.paint(EDGE, 18, 7, (g, px, py, hot) -> Grey.dot(g, px, py, state.color()));
			this.ui.fit(EDGE + 11, 18, x - EDGE - 15, state.text(), Grey.TEXT);
		}
	}

	private void turn(String page) {
		this.open = page;
		this.need = 0;
		this.ui.leave();
	}

	/** Where everything goes, for this window and the open page. */
	private void arrange() {
		this.carried = null;
		this.picture = null;

		if (this.alone) {
			this.wide = WIDE + 2 * EDGE + 2;
			boolean first = !this.pages.isEmpty() && this.open.equals(this.pages.getFirst().name);
			int tall = first && this.need > 0 ? Math.min(PICTURE, WIDE_HIGH - this.need - 4) : 0;
			int y = HEAD;

			if (tall >= 24) {
				this.picture = new Box(EDGE, HEAD, WIDE, tall);
				y += tall + 4;
			}

			this.high = Math.clamp(y + this.need + 7, ALONE_LOW, HIGH);
			this.leftPos = (this.width - this.wide) / 2;
			this.topPos = (this.height - this.high) / 2;
			this.inside = new Box(EDGE, y, WIDE, this.high - 7 - y);
		} else if (this.width >= CARRIED + GAP + PLATE) {
			this.wide = PLATE;
			this.high = Math.clamp(HEAD + PICTURE + 4 + this.need + 7, LOW, Math.max(LOW, this.height - 8));
			this.leftPos = (this.width - CARRIED - GAP - PLATE) / 2 + CARRIED + GAP;
			this.topPos = (this.height - this.high) / 2;
			this.carried = new Box(-CARRIED - GAP, 0, CARRIED, SLOTS + 25);
			int tall = this.high - HEAD - 7 - this.need - 4;
			int y = HEAD;

			if (tall >= 24) {
				this.picture = new Box(EDGE, HEAD, INNER, tall);
				y += tall + 4;
			}

			this.inside = new Box(EDGE, y, INNER, this.high - 7 - y);
		} else {
			int below = SLOTS + 14;
			this.wide = Math.min(this.width - 4, PLATE + 114);
			this.high = Math.min(HIGH, this.height - below - GAP - 2);
			this.leftPos = (this.width - this.wide) / 2;
			this.topPos = (this.height - this.high - GAP - below) / 2;
			this.carried = new Box((this.wide - CARRIED) / 2, this.high + GAP, CARRIED, below);
			int x = this.wide - EDGE - 2 - INNER;
			this.picture = new Box(EDGE, HEAD, x - EDGE - 6, this.high - HEAD - 7);
			this.inside = new Box(x, HEAD, INNER, this.high - HEAD - 7);
		}

		this.ui.screen(this.leftPos, this.topPos, this.width, this.height);
		updateSlotWidgets();
	}

	private int slotsX() {
		return this.leftPos + this.carried.x + 7;
	}

	private int slotsY() {
		return this.topPos + this.carried.y + this.carried.h - 7 - SLOTS;
	}

	@Override
	protected void updateSlotWidgets() {
		setSlotWidgets(this.carried == null ? List.of() : this.menu.slots.stream()
				.map(s -> new SlotWidget(s, this.minecraft, CARRIED, slotsX(), slotsY(), SlotWidget.defaultTooltip(this.minecraft))).toList());
	}

	@Override
	protected boolean hasClickedOutside(double x, double y) {
		return !in(new Box(0, 0, this.wide, this.high), x, y) && (this.carried == null || !in(this.carried, x, y));
	}

	private boolean in(Box b, double x, double y) {
		return x >= this.leftPos + b.x && x < this.leftPos + b.x + b.w && y >= this.topPos + b.y && y < this.topPos + b.y + b.h;
	}

	@Override
	protected void init() {
		arrange();
		refresh();
	}

	@Override
	protected void containerTick() {
		super.containerTick();
		refresh();

		SimClient sim = ThroughputClient.sim();

		if (sim == null || sim.gone(this.menu.entity)) {
			if (sim == null && !this.minecraft.hasSingleplayerServer()) {
				this.minecraft.player.sendOverlayMessage(Component.literal("As a guest you cannot see into machines yet").withStyle(ChatFormatting.GOLD));
			}

			onClose();
		}
	}

	/** Lays all of an inventory out as a grid; returns the y below it. */
	protected int grid(EntityDetail.Inventory inv, int x, int y, int columns) {
		int n = inv.slots().size();

		for (int i = 0; i < n; i++) {
			EntityDetail.Slot s = inv.slots().get(i);
			this.ui.cell(x + 1 + i % columns * 18, y + 1 + i / columns * 18, inv.role(), i, s, s.count() == 0 ? s.item() >= 0 ? s.item() : s.filter() : -1, inv.flags());
		}

		return y + Math.ceilDiv(n, columns) * 18;
	}

	/** Several with their names above, side by side as far as they fit; returns the y below them. */
	protected int blocks(List<EntityDetail.Inventory> all, int y) {
		int x = 0;
		int below = y;

		for (EntityDetail.Inventory inv : all) {
			String name = nameOf(inv);
			int w = Math.max(this.font.width(name), Math.min(COLUMNS, inv.slots().size()) * 18);

			if (inv.slots().isEmpty()) {
				continue;
			}

			if (x > 0 && x + w > INNER) {
				x = 0;
				y = below;
			}

			this.ui.text(x, y, name, Grey.DIM);
			below = Math.max(below, grid(inv, x, y + 10, COLUMNS) + 4);
			x += w + 8;
		}

		return below;
	}

	/** Those of them the machine has. */
	protected static List<EntityDetail.Inventory> held(EntityDetail d, int... roles) {
		return Arrays.stream(roles).mapToObj(d::inventory).filter(Objects::nonNull).toList();
	}

	/**
	 * The places of a chest or wagon and, after the last, the cross that shuts places to machines: pressed and then put on a place,
	 * it shuts that and all after it; pressed with some shut, it opens them all. Returns the y below.
	 */
	protected int storage(EntityDetail.Inventory inv, int y) {
		int n = inv.slots().size();
		int below = grid(inv, 0, y, COLUMNS);

		if (!inv.is(Layout.INV_SETTINGS)) {
			return below;
		}

		boolean open = inv.bar() >= n;
		this.ui.add(n % COLUMNS * 18, y + n / COLUMNS * 18, 18, 18, "Close places", (g, px, py, hot) -> {
			Grey.button(g, px, py, 18, 18, hot, this.shutting);
			Grey.shut(g, px + 1, py + 1);
		}, b -> {
			if (open) {
				this.shutting = !this.shutting;
			} else {
				push(Action.setBar(this.menu.entity, inv.role(), n));
			}
		}, open ? Ui.tip("Close places", "Machines put nothing into closed ones", "Click, then click the first place to close")
				: Ui.tip("Open all places", "Machines may fill " + inv.bar() + " of the " + n));
		return Math.max(below, y + (n / COLUMNS + 1) * 18);
	}

	/** Puts the cross down on the place under the mouse. */
	private boolean shut(double x, double y) {
		Ui.Cell c = this.shutting ? cellAt(x, y) : null;

		if (c == null || (c.flags() & Layout.INV_SETTINGS) == 0) {
			return false;
		}

		push(Action.setBar(this.menu.entity, c.role(), c.index()));
		this.shutting = false;
		return true;
	}

	// ---- drawing ----

	/** The core's word that the menu shows. */
	public @Nullable EntityDetail shown() {
		return this.detail;
	}

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		SimClient sim = ThroughputClient.sim();

		// What the core has said since the last picture goes into this one: bars and numbers of one moment.
		if (sim != null && sim.detail(this.menu.entity) != this.detail) {
			refresh();
		}

		super.extractBackground(g);
		int x = this.leftPos;
		int y = this.topPos;
		Grey.panel(g, x, y, this.wide, this.high);

		if (this.carried != null) {
			carried(g, this.font, this.playerInventoryTitle, this.menu.slots, x + this.carried.x, y + this.carried.y, this.carried.h, 0, 0);
		}

		Protos p = protos();

		if (this.detail == null || p == null) {
			return;
		}

		if (this.picture != null) {
			Grey.well(g, x + this.picture.x, y + this.picture.y, this.picture.w, this.picture.h, BACK);
			MachinePicture.show(g, x + this.picture.x + 1, y + this.picture.y + 1, this.picture.w - 2, this.picture.h - 2, p, this.detail.entity());
		}

		Ui.Cell under = this.ui.covered() ? null : cellAt(g.mouseX(), g.mouseY());
		boolean placing = this.shutting && under != null && (under.flags() & Layout.INV_SETTINGS) != 0;
		this.ui.drawBase(g, () -> this.ui.cells.forEach(c -> {
			Grey.slot(g, x + c.x() - 1, y + c.y() - 1);
			boolean held = c.slot().count() > 0;
			boolean ghost = !held && c.ghost() >= 0;
			Icons.Icon icon = held ? icon(p, c.slot().item(), c.slot().quality()) : ghost ? icon(p, c.ghost(), p.baseQuality) : Icons.NONE;
			EntityDetail.Inventory inv = (c.flags() & Layout.INV_SETTINGS) == 0 ? null : this.detail.inventory(c.role());
			boolean shut = inv != null && c.index() >= (placing && under.role() == c.role() ? under.index() : inv.bar());
			this.ui.hold(icon, x + c.x(), y + c.y(), held && icon != Icons.NONE ? count(c.slot().count()) : null, x + c.x() + 17, y + c.y() + 17,
					shut ? SHUT : ghost ? 0xB08B8B8B : 0, this.dragged.contains(c) || c == under);
		}));
	}

	/** The player's own plate: what they carry, and its name if there is room for it. {@code fromX, fromY} is what the first slot lies further than it does here. */
	static void carried(GuiGraphicsExtractor g, Font font, Component name, List<Slot> slots, int x, int y, int h, int fromX, int fromY) {
		Grey.panel(g, x, y, CARRIED, h);
		int top = h - 7 - SLOTS;
		slots.forEach(s -> Grey.slot(g, x + 7 + s.x - fromX - 1, y + top + s.y - fromY - 1));

		if (top > 9) {
			g.text(font, name, x + EDGE, y + 7, Grey.TEXT, false);
		}
	}

	@Override
	public void extractContents(GuiGraphicsExtractor g) {
		super.extractContents(g);
		Protos p = protos();

		if (this.detail != null && p != null) {
			g.nextStratum();
			this.ui.drawTop(g);

			if (!this.ui.tooltip(g) && !this.ui.covered()) {
				tooltip(g, p);
			}
		}
	}

	@Override
	protected void extractLabels(GuiGraphicsExtractor g) {
		// They are on the plates already.
	}

	private void tooltip(GuiGraphicsExtractor g, Protos p) {
		Ui.Cell c = cellAt(g.mouseX(), g.mouseY());

		if (c == null || !this.menu.getCarried().isEmpty()) {
			return;
		}

		List<Component> lines = new ArrayList<>();

		if (c.slot().count() > 0 || c.ghost() >= 0) {
			boolean held = c.slot().count() > 0;
			lines.add(Component.literal(Icons.itemName(p, held ? c.slot().item() : c.ghost(), held ? c.slot().quality() : p.baseQuality)));

			if (held) {
				lines.add(Component.literal(String.format(Locale.ROOT, "%,d", c.slot().count())).withStyle(ChatFormatting.GRAY));
			}
		}

		EntityDetail.Inventory inv = (c.flags() & Layout.INV_SETTINGS) == 0 || (c.flags() & Layout.INV_FILTERS) != 0 ? null : this.detail.inventory(c.role());

		if (inv != null && c.index() >= inv.bar()) {
			lines.add(Component.literal("Closed: machines put nothing here").withStyle(ChatFormatting.RED));
		}

		if ((c.flags() & Layout.INV_FILTERS) != 0) {
			lines.add(Component.literal("Click to choose, right-click to clear").withStyle(ChatFormatting.GRAY));
		} else if ((c.flags() & Layout.INV_SETTINGS) != 0) {
			lines.add(Component.literal(c.slot().filter() >= 0 ? "Only for " + Icons.itemName(p, c.slot().filter(), p.baseQuality)
					: "Middle-click to keep it for one item").withStyle(ChatFormatting.GRAY));
		}

		if (!lines.isEmpty()) {
			Ui.tooltip(g, this.font, lines);
		}
	}

	/** As the player's own slots show it, which have no notches for quality. */
	private static Icons.Icon icon(Protos p, int item, int quality) {
		return p.item(item) == null ? Icons.NONE : new Icons.Item(Throughput.stack(p, item, quality, 1), 0);
	}

	/** Short enough for a slot; nothing for a single item. */
	static @Nullable String count(long n) {
		return n <= 1 ? null : n < 1000 ? Long.toString(n) : n < 10_000 ? String.format(Locale.ROOT, "%.1fk", Math.floor(n / 100.0) / 10)
				: n < 1_000_000 ? n / 1000 + "k" : n / 1_000_000 + "M";
	}

	/** What it is painted, if it is, as three handles; {@code now} is 0xRRGGBB or -1. */
	protected void colour(Ui ui, int now, int y) {
		int id = this.menu.entity;
		ui.toggle(0, y, 100, "Painted", now >= 0, "In a colour of its own", () -> push(Action.setColour(id, now >= 0 ? -1 : FIRST_COLOUR)));

		if (now < 0) {
			return;
		}

		ui.paint(INNER - 18, y - 3, 16, (g, x, at, hot) -> Grey.well(g, x, at, 18, 16, 0xFF000000 | now));
		int w = INNER / 3;

		for (int i = 0; i < 3; i++) {
			int shift = 16 - 8 * i;
			ui.paint(i * w, y + 14, 2, (g, x, at, hot) -> g.fill(x, at, x + w - 2, at + 2, 0xFF303030 | 0xC0 << shift));
			ui.slider(COLOURS.get(i), i * w, y + 16, w - 2, now >> shift & 255, 0, 255, COLOURS.get(i), v -> push(Action.setColour(id, now & ~(255 << shift) | v << shift)));
		}
	}

	/** One line on what it runs on, and whether it gets enough of that. */
	static Facts.Line energy(EntityDetail d) {
		if (d.energy() == Layout.ENERGY_ELECTRIC) {
			long part = d.fact(Layout.FACT_NET_SATISFACTION, -1);
			// 60 ticks a second, millionths of a joule.
			double all = d.draw() * 60 / 1e6;
			return part < 0 ? new Facts.Line("No pole reaches it", "") : part >= 65536 ? new Facts.Line("Uses", Facts.scaled(all, "W"))
					: new Facts.Line("Gets", Facts.scaled(all * part / 65536, "W") + " of " + Facts.scaled(all, "W"));
		}

		return new Facts.Line(switch (d.energy()) {
		// What burns fuel shows it in its slots.
		case Layout.ENERGY_HEAT -> "Runs on heat";
		case Layout.ENERGY_FLUID -> "Runs on fluid";
		default -> "";
		}, "");
	}

	/** What its slots are called above them. */
	protected String nameOf(EntityDetail.Inventory inv) {
		return inv.is(Layout.INV_FILTERS) ? "Filters" : roleName(inv.role());
	}

	static String roleName(int role) {
		return switch (role) {
		case Layout.ROLE_MAIN -> "Contents";
		case Layout.ROLE_INPUT -> "Input";
		case Layout.ROLE_OUTPUT -> "Output";
		case Layout.ROLE_FUEL -> "Fuel";
		case Layout.ROLE_MODULES -> "Modules";
		case Layout.ROLE_BURNT -> "Burnt";
		case Layout.ROLE_TRASH -> "Trash";
		case Layout.ROLE_ROBOTS -> "Robots";
		case Layout.ROLE_AMMO -> "Ammunition";
		case Layout.ROLE_CARGO -> "Aboard";
		case Layout.ROLE_HAND -> "In hand";
		case Layout.ROLE_LANE -> "Left lane";
		case Layout.ROLE_LANE + 1 -> "Right lane";
		case Layout.ROLE_LANE + 2 -> "Second left";
		case Layout.ROLE_LANE + 3 -> "Second right";
		default -> "Slots";
		};
	}

	/** What a recipe is called and what goes in and out. */
	static List<Component> describe(Protos p, Protos.RecipeProto r) {
		List<Component> out = new ArrayList<>();
		out.add(Names.of(Names.Kind.RECIPE, r.name()));
		r.in().forEach(i -> out.add(Component.literal("  " + part(p, i))));
		out.add(Component.literal(String.format(Locale.ROOT, "%.1f s, makes", r.ticks() / 60.0)).withStyle(ChatFormatting.GRAY));
		r.out().forEach(i -> out.add(Component.literal("  " + part(p, i)).withStyle(ChatFormatting.YELLOW)));
		return out;
	}

	private static String part(Protos p, Protos.RecipePart i) {
		double unit = i.fluid() ? 65536 : 1;
		String amount = i.min() == i.max() ? String.format(Locale.ROOT, "%.0f", i.min() / unit)
				: String.format(Locale.ROOT, "%.0f to %.0f", i.min() / unit, i.max() / unit);
		String name = i.fluid() ? p.fluids.get(i.id()).name() : p.items.get(i.id()).name();
		return amount + " " + Names.of(i.fluid() ? Names.Kind.FLUID : Names.Kind.ITEM, name).getString() + (i.chance() < 0.999 ? String.format(Locale.ROOT, " (%.0f%%)", i.chance() * 100) : "");
	}

	// ---- input ----

	private Ui.@Nullable Cell cellAt(double mouseX, double mouseY) {
		return this.ui.cellAt(mouseX - this.leftPos, mouseY - this.topPos);
	}

	@Override
	public boolean typing() {
		return this.ui.typing();
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (this.ui.key(event)) {
			refresh();
			return true;
		}

		return super.keyPressed(event);
	}

	@Override
	public boolean charTyped(CharacterEvent event) {
		if (this.ui.typed(event)) {
			refresh();
			return true;
		}

		return super.charTyped(event);
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		if (this.ui.wheel(x - this.leftPos, y - this.topPos, scrollY)) {
			refresh();
			return true;
		}

		return super.mouseScrolled(x, y, scrollX, scrollY);
	}

	private void setFilter(Ui.Cell c, int item) {
		push(Action.setFilter(this.menu.entity, c.role(), c.index(), item));
	}

	/** Filters name items, they do not hold them: nothing is spent. */
	private void filter(Ui.Cell c, boolean clear, Protos p) {
		String name = Exchange.name(this.menu.getCarried());

		if (clear || name != null) {
			setFilter(c, clear ? -1 : p.itemId(name));
		} else {
			this.ui.open(Picker.plainItem(p, "No filter", item -> setFilter(c, item)));
		}
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		Protos p = protos();

		if (shut(event.x(), event.y()) || this.ui.click(event.x() - this.leftPos, event.y() - this.topPos, event)) {
			refresh();
			return true;
		}

		Ui.Cell c = p == null ? null : cellAt(event.x(), event.y());

		if (c == null) {
			return super.mouseClicked(event, doubleClick);
		}

		if ((c.flags() & Layout.INV_FILTERS) != 0) {
			filter(c, event.isRightMouse(), p);
			refresh();
			return true;
		} else if (event.isMiddleMouse() && (c.flags() & Layout.INV_SETTINGS) != 0) {
			filter(c, false, p);
			refresh();
			return true;
		} else if ((c.flags() & Layout.INV_READ_ONLY) != 0 || !event.isLeftMouse() && !event.isRightMouse()) {
			return true;
		}

		if (!this.menu.getCarried().isEmpty()) {
			// Like Minecraft's own slots, decided on release: it may become a drag.
			this.dragButton = event.button();
			this.dragged.clear();
			this.dragged.add(c);
		} else if (c.slot().count() > 0) {
			int n = event.isRightMouse() ? (c.slot().count() + 1) / 2 : c.slot().count();
			boolean cursor = !event.hasShiftDown();
			// The cursor holds one Minecraft stack; the rest stays put.
			n = cursor ? Math.min(n, Throughput.ITEM.getDefaultMaxStackSize()) : n;
			push(Action.takeStack(this.menu.entity, c.role(), c.index(), c.slot().item(), n), cursor);
		}

		return true;
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		if (this.ui.drag(event.x() - this.leftPos)) {
			return true;
		}

		if (this.dragButton < 0) {
			return super.mouseDragged(event, dx, dy);
		}

		Ui.Cell c = cellAt(event.x(), event.y());

		if (c != null && (c.flags() & (Layout.INV_FILTERS | Layout.INV_READ_ONLY)) == 0 && this.dragged.stream().noneMatch(o -> o.role() == c.role() && o.index() == c.index())
				&& this.dragged.size() < this.menu.getCarried().getCount()) {
			this.dragged.add(c);
		}

		return true;
	}

	@Override
	public boolean mouseReleased(MouseButtonEvent event) {
		// Drawn there with the button held down.
		if (shut(event.x(), event.y()) || this.ui.release()) {
			refresh();
			return true;
		}

		if (this.dragButton < 0) {
			return super.mouseReleased(event);
		}

		if (event.button() == this.dragButton) {
			drop(event.isRightMouse());
			this.dragButton = -1;
			this.dragged.clear();
		}

		return true;
	}

	/** Puts the carried stack into the slots dragged over: shared out, or one each. */
	private void drop(boolean single) {
		ItemStack carried = this.menu.getCarried();
		Protos p = protos();
		String name = Exchange.name(carried);
		int item = p == null || name == null ? -1 : p.itemId(name);
		int quality = p == null ? -1 : p.qualityId(carried.get(Throughput.SIM_QUALITY));

		if (item < 0 || quality < 0) {
			return;
		}

		int each = single ? 1 : carried.getCount() / this.dragged.size();

		for (Ui.Cell c : this.dragged) {
			EntityDetail.Slot s = c.slot();

			// A chest slot with something else in it: swap, as players expect.
			if (this.dragged.size() == 1 && !single && c.role() == Layout.ROLE_MAIN && s.count() > 0 && s.count() <= Throughput.ITEM.getDefaultMaxStackSize()
					&& (s.item() != item || s.quality() != quality)) {
				push(Action.takeStack(this.menu.entity, c.role(), c.index(), s.item(), s.count()), true);
			}

			push(Action.putStack(this.menu.entity, c.role(), c.index(), item, quality, each), true);
		}
	}

	/** For tests: the middle of a machine slot on screen, or null if none can be seen. */
	public double @Nullable [] slotCentre(int role, int index) {
		return this.ui.cells.stream().filter(c -> c.role() == role && c.index() == index && this.ui.cellAt(c.x() + 8, c.y() + 8) == c).findFirst()
				.map(c -> new double[] {this.leftPos + c.x() + 8, this.topPos + c.y() + 8}).orElse(null);
	}

	/** For tests: texts that are cut, or run over the edge. */
	public List<String> cuts() {
		return List.copyOf(this.ui.cuts);
	}

	/** For tests: what the small buttons open. */
	public List<String> tabs() {
		return this.pages.stream().skip(1).map(Page::name).toList();
	}

	/** For tests: how many steps the page is scrolled down. */
	public int scrolled() {
		return this.ui.scrolled();
	}

	/** For tests: the middle of the machine's part of the screen. */
	public double[] middle() {
		return new double[] {this.leftPos + this.inside.x + this.inside.w / 2.0, this.topPos + this.inside.y + this.inside.h / 2.0};
	}

	/** For tests: the middle of the button, field or icon whose name starts like this, or null. */
	public double @Nullable [] buttonCentre(String name) {
		double[] at = this.ui.centre(name);
		return at == null ? null : new double[] {this.leftPos + at[0], this.topPos + at[1]};
	}

	/** For tests: the middle of one of the player's slots on screen. */
	public double[] playerSlotCentre(int index) {
		Slot s = this.menu.slots.get(index);
		return new double[] {slotsX() + s.x + 8, slotsY() + s.y + 8};
	}
}
