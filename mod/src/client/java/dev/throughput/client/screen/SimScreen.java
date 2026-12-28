package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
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
import java.util.function.Consumer;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * What every machine screen shares. A subclass says in {@link #main} what goes
 * on its first page; pages that depend only on what the core reports, such as
 * the one for circuits, are added to every screen by {@link Pages}. Slots,
 * clicks, drags, tooltips and settings are handled here. The screen shows the
 * sim as it is each tick and changes it only by asking: nothing moves on screen
 * until the sim has moved it.
 */
public abstract class SimScreen extends AbstractContainerScreen<SimMenu> {
	/** Machine area, relative to the panel. */
	static final int LEFT = 10;
	static final int TOP = 24;
	static final int INNER = SimMenu.WIDTH - 2 * LEFT;
	/** Where the first page has to end, for the player's inventory is below. */
	static final int BOTTOM = SimMenu.INVENTORY_Y - 20;
	/** Where a page without the inventory ends. */
	static final int FULL_BOTTOM = SimMenu.HEIGHT - 8;

	interface Build {
		void build(Ui ui, EntityDetail d, Protos p);
	}

	/** {@code full} pages take the inventory's place too. */
	record Page(String name, boolean full, Build layout) {
	}

	/** Null until the first answer, and once the machine is gone. */
	protected @Nullable EntityDetail detail;
	protected final Ui ui;
	private final Pages shared = new Pages(this);
	private List<Page> pages = List.of();
	private String open = "";
	private boolean full;
	private final List<Ui.Cell> dragged = new ArrayList<>();
	private int dragButton = -1;

	SimScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title, SimMenu.WIDTH, SimMenu.HEIGHT);
		this.ui = new Ui(this.font);
	}

	/** The first page. */
	protected abstract void main(Ui ui, EntityDetail d, Protos p);

	/** This class's own pages, first of all {@link #main}. */
	protected List<Page> pages(EntityDetail d, Protos p) {
		return List.of(new Page("Machine", false, this::main));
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
	private record Edit<T>(Part<T> part, Function<T, Action> now, Function<T, Action> change) {
		@Nullable Action apply(EntityDetail d, boolean changed) {
			T t = d.part(this.part);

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

	protected <T> void edit(Part<T> part, Function<T, Action> now, Function<T, Action> change) {
		this.edits.add(new Edit<>(part, now, change));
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

		if (page.full != this.full) {
			this.full = page.full;
			updateSlotWidgets();
		}

		if (all.size() > 1) {
			tabs(page);
		}

		page.layout.build(this.ui, this.detail, p);
		this.ui.end(p);
	}

	/** Down the left side, outside the panel. */
	private void tabs(Page now) {
		int w = this.pages.stream().mapToInt(k -> this.font.width(k.name)).max().orElse(0) + 12;
		int y = 6;

		for (Page k : this.pages) {
			this.ui.add(-w, y, w + 1, 16, "tab:" + k.name, (g, px, py, hot) -> {
				Style.plate(g, px, py, w, 16);
				g.text(this.font, k.name, px + 6, py + 4, k == now ? Style.AMBER : hot ? Style.TEXT : Style.DIM, false);
			}, b -> {
				this.open = k.name;
				this.ui.leave();
			}, List.of());
			y += 18;
		}
	}

	@Override
	protected void updateSlotWidgets() {
		if (this.full) {
			setSlotWidgets(List.of());
		} else {
			super.updateSlotWidgets();
		}
	}

	@Override
	protected void init() {
		super.init();
		refresh();
	}

	@Override
	protected void containerTick() {
		super.containerTick();
		refresh();

		SimClient sim = ThroughputClient.sim();

		if (sim == null || sim.gone(this.menu.entity)) {
			onClose();
		}
	}

	/** Lays an inventory out as a grid; returns the y below it. */
	protected int grid(EntityDetail.Inventory inv, int x, int y, int columns, int firstRow, int rows) {
		int n = inv.slots().size();

		for (int i = firstRow * columns; i < Math.min(n, (firstRow + rows) * columns); i++) {
			int at = i - firstRow * columns;
			EntityDetail.Slot s = inv.slots().get(i);
			this.ui.cells.add(new Ui.Cell(x + 1 + at % columns * 18, y + 1 + at / columns * 18, inv.role(), i, s,
					s.count() == 0 ? s.item() >= 0 ? s.item() : s.filter() : -1, inv.flags()));
		}

		return y + Math.min(rows, (n + columns - 1) / columns - firstRow) * 18;
	}

	// ---- drawing ----

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);
		int x = this.leftPos;
		int y = this.topPos;

		if (this.full) {
			Style.panel(g, x, y, this.imageWidth, this.imageHeight);
		} else {
			Style.panel(g, x, y, this.imageWidth, SimMenu.INVENTORY_Y - 16);
			Style.panel(g, x + SimMenu.INVENTORY_X - 10, y + SimMenu.INVENTORY_Y - 15, 9 * 18 + 19, this.imageHeight - SimMenu.INVENTORY_Y + 15);
			this.menu.slots.forEach(s -> Style.slot(g, x + s.x, y + s.y));
		}

		Protos p = protos();

		if (this.detail == null || p == null) {
			return;
		}

		Style.lamp(g, x + 11, y + 9, Style.stateColor(this.detail));
		this.ui.drawBase(g, x, y);

		Ui.Cell under = this.ui.picking() ? null : cellAt(g.mouseX(), g.mouseY());

		for (Ui.Cell c : this.ui.cells) {
			Style.slot(g, x + c.x(), y + c.y());

			boolean held = c.slot().count() > 0;
			boolean ghost = !held && c.ghost() >= 0;
			Icons.Icon icon = held ? icon(p, c.slot().item(), c.slot().quality()) : ghost ? icon(p, c.ghost(), p.baseQuality) : Icons.NONE;
			this.ui.hold(icon, x + c.x(), y + c.y(), held && icon != Icons.NONE ? count(c.slot().count()) : null, x + c.x() + 17, y + c.y() + 17,
					ghost ? 0xB0343634 : 0, this.dragged.contains(c) || c == under);
		}

		this.ui.finish(g);
	}

	@Override
	public void extractContents(GuiGraphicsExtractor g) {
		super.extractContents(g);
		Protos p = protos();

		if (this.detail != null && p != null) {
			g.nextStratum();
			this.ui.drawTop(g, this.leftPos, this.topPos);
			this.ui.finish(g);

			if (!this.ui.tooltip(g, this.leftPos, this.topPos) && !this.ui.picking()) {
				tooltip(g, p);
			}
		}
	}

	@Override
	protected void extractLabels(GuiGraphicsExtractor g) {
		g.text(this.font, this.font.plainSubstrByWidth(this.title.getString(), INNER - 80), 21, 8, Style.TEXT, false);

		if (!this.full) {
			g.text(this.font, this.playerInventoryTitle, SimMenu.INVENTORY_X, SimMenu.INVENTORY_Y - 11, Style.DIM, false);
		}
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
				lines.add(Component.literal(String.format(Locale.ROOT, "%,d", c.slot().count())).withColor(Style.DIM));
			}
		}

		if ((c.flags() & Layout.INV_FILTERS) != 0) {
			lines.add(Component.literal("Click to choose, right-click to clear").withColor(Style.DIM));
		} else if ((c.flags() & Layout.INV_SETTINGS) != 0) {
			lines.add(Component.literal(c.slot().filter() >= 0 ? "Only for " + Icons.itemName(p, c.slot().filter(), p.baseQuality)
					: "Middle-click to keep it for one item").withColor(Style.DIM));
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

	/** One line on where its energy comes from and whether that suffices. */
	static String energy(EntityDetail d) {
		return switch (d.energy()) {
		// 60 ticks a second, millionths of a joule.
		case Layout.ENERGY_ELECTRIC -> Facts.scaled(d.draw() * 60 / 1e6, "W") + ", network at " + d.clockRate() * 100 / 65535 + "%";
		case Layout.ENERGY_BURNER -> "Burns fuel";
		case Layout.ENERGY_HEAT -> "Runs on heat";
		case Layout.ENERGY_FLUID -> "Runs on fluid";
		default -> "Needs no power";
		};
	}

	static String inventoryName(EntityDetail.Inventory inv) {
		return inv.is(Layout.INV_FILTERS) ? "Filters" : roleName(inv.role());
	}

	static String roleName(int role) {
		return switch (role) {
		case Layout.ROLE_MAIN -> "Contents";
		case Layout.ROLE_INPUT -> "Input";
		case Layout.ROLE_OUTPUT -> "Output";
		case Layout.ROLE_FUEL -> "Fuel";
		case Layout.ROLE_MODULES -> "Modules";
		case Layout.ROLE_BURNT -> "Spent";
		case Layout.ROLE_TRASH -> "To be taken away";
		case Layout.ROLE_ROBOTS -> "Robots";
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
		r.in().forEach(i -> out.add(Component.literal("  " + part(p, i)).withColor(Style.TEXT)));
		out.add(Component.literal(String.format(Locale.ROOT, "%.1f s, makes", r.ticks() / 60.0)).withColor(Style.DIM));
		r.out().forEach(i -> out.add(Component.literal("  " + part(p, i)).withColor(Style.AMBER)));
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
		double x = mouseX - this.leftPos;
		double y = mouseY - this.topPos;

		for (Ui.Cell c : this.ui.cells) {
			if (x >= c.x() - 1 && x < c.x() + 17 && y >= c.y() - 1 && y < c.y() + 17) {
				return c;
			}
		}

		return null;
	}

	/** Whether the keys go into a field now, and no letter means anything else. */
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

		if (this.ui.click(event.x() - this.leftPos, event.y() - this.topPos, event)) {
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

	/** For tests: the middle of a machine slot on screen, or null. */
	public double @Nullable [] slotCentre(int role, int index) {
		return this.ui.cells.stream().filter(c -> c.role() == role && c.index() == index).findFirst()
				.map(c -> new double[] {this.leftPos + c.x() + 8, this.topPos + c.y() + 8}).orElse(null);
	}

	/** For tests: the middle of the button, field or icon whose name starts like this, or null. */
	public double @Nullable [] buttonCentre(String name) {
		double[] at = this.ui.centre(name);
		return at == null ? null : new double[] {this.leftPos + at[0], this.topPos + at[1]};
	}

	/** For tests: the middle of one of the player's slots on screen. */
	public double[] playerSlotCentre(int index) {
		Slot s = this.menu.slots.get(index);
		return new double[] {this.leftPos + s.x + 8, this.topPos + s.y + 8};
	}
}
