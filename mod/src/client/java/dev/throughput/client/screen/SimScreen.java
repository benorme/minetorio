package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * What every machine screen shares. Subclasses say what goes where in
 * {@link #arrange}; the machine's slots, clicks, drags and tooltips are handled
 * here. The screen shows the sim as it is each tick and changes it only by
 * asking: nothing moves on screen until the sim has moved it.
 */
public abstract class SimScreen extends AbstractContainerScreen<SimMenu> {
	/** Machine area, relative to the panel. */
	static final int LEFT = 10;
	static final int TOP = 24;
	static final int INNER = SimMenu.WIDTH - 2 * LEFT;

	/**
	 * One of the machine's slots. {@code ghost} is an item shown faintly while it
	 * is empty, or -1.
	 */
	record Cell(int x, int y, int role, int index, EntityDetail.Slot slot, int ghost, int flags) {
	}

	/** Something to click that is not a slot. */
	record Button(int x, int y, int w, int h, Runnable press, List<Component> tooltip) {
	}

	/** Null until the first answer, and once the machine is gone. */
	protected @Nullable EntityDetail detail;
	protected final List<Cell> cells = new ArrayList<>();
	protected final List<Button> buttons = new ArrayList<>();
	private final List<Cell> dragged = new ArrayList<>();
	private int dragButton = -1;

	SimScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title, SimMenu.WIDTH, SimMenu.HEIGHT);
	}

	/** Fills {@link #cells} and {@link #buttons} from {@link #detail}. */
	protected abstract void arrange(EntityDetail d, Protos protos);

	/** Everything but slots; {@code x, y} is the panel's corner. */
	protected abstract void draw(GuiGraphicsExtractor g, EntityDetail d, Protos protos, int x, int y);

	/** Drawn over everything, for pop-ups. */
	protected void drawOver(GuiGraphicsExtractor g, EntityDetail d, Protos protos, int x, int y) {
	}

	protected @Nullable Protos protos() {
		SimClient sim = ThroughputClient.sim();
		return sim == null ? null : sim.protos();
	}

	protected void push(Action action, boolean cursor) {
		SimClient sim = ThroughputClient.sim();

		if (sim != null) {
			sim.push(action, cursor);
		}
	}

	private void refresh() {
		SimClient sim = ThroughputClient.sim();
		this.detail = sim == null ? null : sim.detail(this.menu.entity);
		this.cells.clear();
		this.buttons.clear();

		if (this.detail != null && protos() != null) {
			arrange(this.detail, protos());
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
			this.cells.add(new Cell(x + 1 + at % columns * 18, y + 1 + at / columns * 18, inv.role(), i, s,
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
		Style.panel(g, x, y, this.imageWidth, SimMenu.INVENTORY_Y - 16);
		Style.panel(g, x + SimMenu.INVENTORY_X - 10, y + SimMenu.INVENTORY_Y - 15, 9 * 18 + 19, this.imageHeight - SimMenu.INVENTORY_Y + 15);
		this.menu.slots.forEach(s -> Style.slot(g, x + s.x, y + s.y));
		Protos p = protos();

		if (this.detail == null || p == null) {
			return;
		}

		Style.lamp(g, x + 11, y + 9, Style.stateColor(this.detail));
		draw(g, this.detail, p, x, y);

		for (Cell c : this.cells) {
			Style.slot(g, x + c.x, y + c.y);

			if (c.slot.count() > 0) {
				item(g, p, c.slot.item(), c.slot.quality(), x + c.x, y + c.y, count(c.slot.count()));
			} else if (c.ghost >= 0) {
				item(g, p, c.ghost, p.baseQuality, x + c.x, y + c.y, null);
				g.nextStratum();
				g.fill(x + c.x, y + c.y, x + c.x + 16, y + c.y + 16, 0xB0343634);
			}

			if (this.dragged.contains(c) || c == cellAt(g.mouseX(), g.mouseY())) {
				g.nextStratum();
				g.fill(x + c.x, y + c.y, x + c.x + 16, y + c.y + 16, 0x50E0A030);
			}
		}
	}

	@Override
	public void extractContents(GuiGraphicsExtractor g) {
		super.extractContents(g);
		Protos p = protos();

		if (this.detail != null && p != null) {
			g.nextStratum();
			drawOver(g, this.detail, p, this.leftPos, this.topPos);
			tooltip(g, p);
		}
	}

	@Override
	protected void extractLabels(GuiGraphicsExtractor g) {
		g.text(this.font, this.title, 21, 8, Style.TEXT, false);
		g.text(this.font, this.playerInventoryTitle, SimMenu.INVENTORY_X, SimMenu.INVENTORY_Y - 11, Style.DIM, false);
	}

	private void tooltip(GuiGraphicsExtractor g, Protos p) {
		Button b = buttonAt(g.mouseX(), g.mouseY());
		Cell c = b != null || covered(g.mouseX(), g.mouseY()) ? null : cellAt(g.mouseX(), g.mouseY());

		if (b != null && !b.tooltip.isEmpty()) {
			g.setTooltipForNextFrame(this.font, b.tooltip, Optional.empty(), g.mouseX(), g.mouseY());
		} else if (c != null && this.menu.getCarried().isEmpty() && (c.slot.count() > 0 || c.ghost >= 0)) {
			int item = c.slot.count() > 0 ? c.slot.item() : c.ghost;
			List<Component> lines = new ArrayList<>();
			lines.add(Throughput.stack(p, item, c.slot.count() > 0 ? c.slot.quality() : p.baseQuality, 1).getHoverName());

			if (c.slot.count() > 0) {
				lines.add(Component.literal(String.format(Locale.ROOT, "%,d", c.slot.count())).withColor(Style.DIM));
			}

			g.setTooltipForNextFrame(this.font, lines, Optional.empty(), g.mouseX(), g.mouseY());
		}
	}

	protected void item(GuiGraphicsExtractor g, Protos p, int item, int quality, int x, int y, @Nullable String count) {
		if (p.item(item) != null) {
			ItemStack stack = Throughput.stack(p, item, quality, 1);
			g.item(stack, x, y);

			if (count != null) {
				g.itemDecorations(this.font, stack, x, y, count);
			}
		}
	}

	/** Short enough for a slot; nothing for a single item. */
	static @Nullable String count(long n) {
		return n <= 1 ? null : n < 1000 ? Long.toString(n) : n < 10_000 ? String.format(Locale.ROOT, "%.1fk", Math.floor(n / 100.0) / 10)
				: n < 1_000_000 ? n / 1000 + "k" : n / 1_000_000 + "M";
	}

	protected void text(GuiGraphicsExtractor g, String s, int x, int y, int color) {
		g.text(this.font, s, x, y, color, false);
	}

	/** One line on where its energy comes from and whether that suffices. */
	protected String energy(EntityDetail d) {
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

	/** True where a pop-up hides the slots beneath. */
	protected boolean covered(double mouseX, double mouseY) {
		return false;
	}

	private @Nullable Cell cellAt(double mouseX, double mouseY) {
		double x = mouseX - this.leftPos;
		double y = mouseY - this.topPos;

		for (Cell c : this.cells) {
			if (x >= c.x - 1 && x < c.x + 17 && y >= c.y - 1 && y < c.y + 17) {
				return c;
			}
		}

		return null;
	}

	private @Nullable Button buttonAt(double mouseX, double mouseY) {
		double x = mouseX - this.leftPos;
		double y = mouseY - this.topPos;

		// Later ones lie on top.
		for (Button b : this.buttons.reversed()) {
			if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) {
				return b;
			}
		}

		return null;
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		Button b = event.isLeftMouse() ? buttonAt(event.x(), event.y()) : null;

		if (b != null) {
			b.press.run();
			return true;
		} else if (covered(event.x(), event.y())) {
			return true;
		}

		Cell c = event.isLeftMouse() || event.isRightMouse() ? cellAt(event.x(), event.y()) : null;

		if (c == null) {
			return super.mouseClicked(event, doubleClick);
		}

		if ((c.flags & Layout.INV_FILTERS) != 0) {
			// Filters name items, they do not hold them: nothing is spent.
			String name = this.menu.getCarried().get(Throughput.SIM_ITEM);
			int item = event.isRightMouse() || name == null || protos() == null ? -1 : protos().itemId(name);
			push(Action.setFilter(this.menu.entity, c.role, c.index, item), false);
			return true;
		} else if ((c.flags & Layout.INV_READ_ONLY) != 0) {
			return true;
		}

		if (!this.menu.getCarried().isEmpty()) {
			// Like Minecraft's own slots, decided on release: it may become a drag.
			this.dragButton = event.button();
			this.dragged.clear();
			this.dragged.add(c);
		} else if (c.slot.count() > 0) {
			int n = event.isRightMouse() ? (c.slot.count() + 1) / 2 : c.slot.count();
			boolean cursor = !event.hasShiftDown();
			// The cursor holds one Minecraft stack; the rest stays put.
			n = cursor ? Math.min(n, Throughput.ITEM.getDefaultMaxStackSize()) : n;
			push(Action.takeStack(this.menu.entity, c.role, c.index, c.slot.item(), n), cursor);
		}

		return true;
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		if (this.dragButton < 0) {
			return super.mouseDragged(event, dx, dy);
		}

		Cell c = cellAt(event.x(), event.y());

		if (c != null && (c.flags & (Layout.INV_FILTERS | Layout.INV_READ_ONLY)) == 0 && this.dragged.stream().noneMatch(o -> o.role == c.role && o.index == c.index)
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
		String name = carried.get(Throughput.SIM_ITEM);
		int item = p == null || name == null ? -1 : p.itemId(name);
		int quality = p == null ? -1 : p.qualityId(carried.get(Throughput.SIM_QUALITY));

		if (item < 0 || quality < 0) {
			return;
		}

		int each = single ? 1 : carried.getCount() / this.dragged.size();

		for (Cell c : this.dragged) {
			EntityDetail.Slot s = c.slot;

			// A chest slot with something else in it: swap, as players expect.
			if (this.dragged.size() == 1 && !single && c.role == Layout.ROLE_MAIN && s.count() > 0 && s.count() <= Throughput.ITEM.getDefaultMaxStackSize()
					&& (s.item() != item || s.quality() != quality)) {
				push(Action.takeStack(this.menu.entity, c.role, c.index, s.item(), s.count()), true);
			}

			push(Action.putStack(this.menu.entity, c.role, c.index, item, quality, each), true);
		}
	}

	/** For tests: the middle of a machine slot on screen, or null. */
	public double @Nullable [] slotCentre(int role, int index) {
		return this.cells.stream().filter(c -> c.role == role && c.index == index).findFirst()
				.map(c -> new double[] {this.leftPos + c.x + 8, this.topPos + c.y + 8}).orElse(null);
	}

	/** For tests: the middle of the button whose tooltip starts like this, or null. */
	public double @Nullable [] buttonCentre(String tooltip) {
		return this.buttons.reversed().stream().filter(b -> !b.tooltip.isEmpty() && b.tooltip.getFirst().getString().startsWith(tooltip)).findFirst()
				.map(b -> new double[] {this.leftPos + b.x + b.w / 2.0, this.topPos + b.y + b.h / 2.0}).orElse(null);
	}

	/** For tests: the middle of one of the player's slots on screen. */
	public double[] playerSlotCentre(int index) {
		Slot s = this.menu.slots.get(index);
		return new double[] {this.leftPos + s.x + 8, this.topPos + s.y + 8};
	}
}
