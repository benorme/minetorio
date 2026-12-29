package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Hands;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.HandPayload;
import dev.throughput.sim.Handiwork;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.screen.v1.Screens;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.ImageButton;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/**
 * Making things by hand: what one carries at the left, under it what is being made, and at the right all one knows how to make,
 * with how many of it there is enough for. In a narrow window the first two stand under the third.
 */
public final class HandScreen extends AbstractContainerScreen<InventoryMenu> implements Ui.Typed {
	private static final int GAP = 2;
	private static final int EDGE = 8;
	/** The least there is of the plate with what is being made. */
	private static final int LEAST = 100;
	/** Where the first of the slots shown lies in the game's own inventory. */
	private static final int SLOTS_X = 7;
	private static final int SLOTS_Y = 83;
	/** What one tick may spend on counting what there is enough for. */
	private static final long PATIENCE = 1_000_000;
	/** Kept from one time to the next. */
	private static final Map<String, String> TYPED = new HashMap<>();
	private static int group = -1;

	private record Box(int x, int y, int w, int h) {
	}

	/** What was found out about a recipe with the stock of a certain count. */
	private record Seen(int stock, Picker.Look look) {
	}

	private final Ui ui;
	private final List<Slot> slots;
	private Map<Integer, Integer> stock = Map.of();
	private Set<Integer> known = Set.of();
	private Handiwork.@Nullable Book book;
	private @Nullable Picker recipes;
	/** Goes up when the stock or what is known changes. */
	private int count;
	private final Map<Integer, Seen> seen = new HashMap<>();
	/** When this tick has spent enough. */
	private long until;
	/** How high all of what is being made was the last time. */
	private int need;
	private Box bag = new Box(0, 0, 0, 0);
	private Box work = this.bag;
	private Box right = this.bag;

	public HandScreen(Player player) {
		super(player.inventoryMenu, player.getInventory(), Component.literal("Make by hand"));
		this.ui = new Ui(this.font);
		this.slots = this.menu.slots.subList(InventoryMenu.INV_SLOT_START, InventoryMenu.USE_ROW_SLOT_END);
	}

	// ---- layout ----

	@Override
	protected void init() {
		int wide = SimScreen.CARRIED + GAP + Picker.WIDE;
		boolean beside = this.width >= wide;
		int below = SimScreen.SLOTS + 14;
		int high = Math.min(Picker.HIGH, this.height - 4 - Picker.OUT - (beside ? 0 : below + GAP));
		int y = (this.height - high - (beside ? 0 : below + GAP) + Picker.OUT) / 2;

		if (beside) {
			int x = (this.width - wide) / 2;
			int tall = SimScreen.SLOTS + 25;
			this.bag = new Box(x, y, SimScreen.CARRIED, tall);
			this.work = new Box(x, y + tall + GAP, SimScreen.CARRIED, high - tall - GAP);
			this.right = new Box(x + SimScreen.CARRIED + GAP, y, Picker.WIDE, high);
		} else {
			int w = Math.clamp(this.width - 4 - SimScreen.CARRIED - GAP, LEAST, SimScreen.CARRIED);
			int x = (this.width - SimScreen.CARRIED - GAP - w) / 2;
			this.bag = new Box(x, y + high + GAP, SimScreen.CARRIED, below);
			this.work = new Box(x + SimScreen.CARRIED + GAP, y + high + GAP, w, below);
			this.right = new Box((this.width - Picker.WIDE) / 2, y, Picker.WIDE, high);
		}

		this.ui.screen(0, 0, this.width, this.height);
		updateSlotWidgets();
		refresh();
	}

	@Override
	protected void updateSlotWidgets() {
		int x = this.bag.x + 7 - SLOTS_X;
		int y = this.bag.y + this.bag.h - 7 - SimScreen.SLOTS - SLOTS_Y;
		setSlotWidgets(this.slots.stream().map(s -> new SlotWidget(s, this.minecraft, SimScreen.CARRIED, x, y, SlotWidget.defaultTooltip(this.minecraft))).toList());
	}

	private static boolean in(Box b, double x, double y) {
		return x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h;
	}

	@Override
	protected boolean hasClickedOutside(double x, double y) {
		return !in(this.bag, x, y) && !in(this.work, x, y) && !in(this.right, x, y);
	}

	@Override
	protected void containerTick() {
		super.containerTick();
		refresh();
	}

	private void refresh() {
		SimClient sim = ThroughputClient.any();
		Protos p = sim == null ? null : sim.protos();
		ForceDetail f = sim == null ? null : sim.force(Hands.now().force());
		this.ui.begin();

		if (p == null || this.minecraft.player == null) {
			return;
		}

		if (f != null) {
			look(p, f);
		}

		lay(p, f);

		if (this.ui.bottom() != this.need) {
			this.need = this.ui.bottom();
			this.ui.begin();
			lay(p, f);
		}

		this.ui.end(p);
	}

	private void look(Protos p, ForceDetail f) {
		Map<Integer, Integer> now = Hands.stock(p, this.minecraft.player.getInventory());
		this.until = System.nanoTime() + PATIENCE;

		if (this.recipes == null || !f.byHand().equals(this.known)) {
			this.known = f.byHand();
			this.book = Handiwork.Book.of(p, this.known);
			this.recipes = Picker.hands(p, this.known, group, r -> look(p, r), this::make);
			this.count++;
		}

		if (!now.equals(this.stock)) {
			this.stock = now;
			this.count++;
		}
	}

	private void lay(Protos p, @Nullable ForceDetail f) {
		this.ui.area(0, 0, this.width, this.height);

		if (this.recipes == null) {
			this.ui.paint(this.right.x, this.right.y, this.right.h, (g, x, y, hot) -> Grey.panel(g, x, y, this.right.w, this.right.h));
			this.ui.text(this.right.x + EDGE, this.right.y + 7, "One moment", Grey.DIM);
		} else {
			group = this.recipes.part(this.ui, this.right.x, this.right.y, this.right.h, TYPED, this::onClose);
		}

		int w = this.work.w - 2 * EDGE - 2;
		this.ui.body(this.work.x + EDGE, this.work.y + 7, w, this.work.h - 14, this.need);
		int y = jobs(p, w);

		if (f != null && f.research() != null) {
			next(p, f, w, y);
		}
	}

	private static String name(Protos p, int recipe) {
		return Names.of(Names.Kind.RECIPE, p.recipes.get(recipe).name()).getString();
	}

	private static int made(Protos.RecipeProto r) {
		return (int) r.out().getFirst().min();
	}

	private void make(int recipe, int button) {
		Hands.ask(HandPayload.MAKE, recipe, this.minecraft.hasShiftDown() ? Handiwork.MOST : button == 1 ? 5 : 1);
	}

	/** Found out anew when the stock changes, but only so many a tick: until its turn comes a recipe shows what it did before. */
	private Picker.Look look(Protos p, int recipe) {
		Seen was = this.seen.get(recipe);

		if ((was == null || was.stock != this.count) && System.nanoTime() < this.until) {
			was = new Seen(this.count, look(p, recipe, Handiwork.most(this.book, recipe, this.stock, Handiwork.MOST)));
			this.seen.put(recipe, was);
		}

		return was == null ? new Picker.Look(null, true, Ui.tip(name(p, recipe))) : was.look;
	}

	private Picker.Look look(Protos p, int recipe, int most) {
		Protos.RecipeProto r = p.recipes.get(recipe);
		List<Component> tip = new ArrayList<>();
		tip.add(Component.literal(name(p, recipe)));

		for (Protos.RecipePart i : r.in()) {
			int have = this.stock.getOrDefault(i.id(), 0);
			boolean lacks = have < i.min();
			tip.add(Component.literal("  " + i.min() + " " + called(p, i.id()) + (!lacks ? "" : most > 0 ? " (made on the way)" : " (you have " + have + ")"))
					.withStyle(!lacks ? ChatFormatting.WHITE : most > 0 ? ChatFormatting.GOLD : ChatFormatting.RED));
		}

		Handiwork.Plan plan = most > 0 ? Handiwork.plan(this.book, recipe, 1, this.stock) : null;
		tip.add(Component.literal(String.format(Locale.ROOT, "%.1f s", (plan == null ? r.ticks() : plan.ticks(this.book)) / 60.0) + (made(r) > 1 ? ", makes " + made(r) : ""))
				.withStyle(ChatFormatting.GRAY));

		if (most > 0) {
			tip.add(Component.literal("Click for one, right-click for five").withStyle(ChatFormatting.GRAY));
			tip.add(Component.literal("Shift-click for all you can").withStyle(ChatFormatting.GRAY));
		}

		int pieces = most * made(r);
		return new Picker.Look(pieces == 0 ? null : pieces == 1 ? "1" : SimScreen.count(pieces), most > 0, tip);
	}

	/** What is being made, in turn; returns the y below. */
	private int jobs(Protos p, int w) {
		List<Handiwork.Shown> jobs = Hands.now().jobs();

		if (jobs.isEmpty()) {
			this.ui.text(0, 0, "Your hands are free", Grey.DIM);
			return 14;
		}

		int columns = w / 18;
		this.ui.text(0, 0, "Being made", Grey.TEXT);
		this.ui.bar(0, 11, w, 7, jobs.getFirst().done() / 65536.0, Grey.DONE);

		for (int i = 0; i < jobs.size(); i++) {
			Handiwork.Shown j = jobs.get(i);
			int job = i;
			this.ui.icon(i % columns * 18, 20 + i / columns * 18, Icons.recipe(p, j.recipe()), SimScreen.count((long) j.left() * made(p.recipes.get(j.recipe()))),
					Ui.tip(name(p, j.recipe()) + ", " + j.left() * made(p.recipes.get(j.recipe())) + " to go", "Click: one less, right-click: five less, Shift-click: none of it", "You get back what is not used up"),
					b -> Hands.ask(HandPayload.DROP, job, this.minecraft.hasShiftDown() ? 0 : b == 1 ? 5 : 1));
		}

		return 24 + Math.ceilDiv(jobs.size(), columns) * 18;
	}

	/** Before there is a lab, new things come with what one does. */
	private void next(Protos p, ForceDetail f, int w, int y) {
		int n = Math.min(p.techs.size(), f.research().techs().size());
		int[] open = IntStream.range(0, n).filter(t -> !p.techs.get(t).deed().lab() && f.research().techs().get(t).level() == 0
				&& p.techs.get(t).needs().stream().allMatch(o -> f.research().techs().get(o).level() > 0)).limit(Hands.now().jobs().isEmpty() ? 2 : 1).toArray();

		if (open.length == 0 && f.research().current() < 0) {
			this.ui.text(0, y + 4, "New things come out of a lab now:", Grey.TEXT);
			this.ui.text(0, y + 15, "put science in and choose one there", Grey.TEXT);
		}

		if (open.length > 0) {
			this.ui.text(0, y + 4, "What opens new things:", Grey.DIM);
			y += 13;
		}

		for (int t : open) {
			Protos.Deed d = p.techs.get(t).deed();
			Part.TechState s = f.research().techs().get(t);
			// The core counts, and of a single thing there is nothing to count.
			String what = d.count() > 1 && d.kind() == Layout.TRIGGER_MAKE ? s.done() * s.units() / 65536 + " of " + d.count() + " " + things(p, d) : deed(p, d);
			int half = this.font.width(what) > w ? 9 : 4;
			this.ui.name(0, y + half, w, what, Grey.TEXT);
			y += half == 9 ? 18 : 9;
			this.ui.fit(0, y, w, "for " + Icons.techName(p, t), Grey.DIM);
			y += 13;
		}
	}

	/** What the factory calls something, and what it is called in the bag if that is another name. */
	private static String called(Protos p, int item) {
		String ours = Icons.itemName(p, item, p.baseQuality);
		int land = Surfaces.of(Minecraft.getInstance().level);
		// In a factory brought over from elsewhere the bag has the factory's own.
		Item minecraft = land < 0 || FactoryLand.wild(land) ? Exchange.minecraft(p.item(item).name()) : null;
		String theirs = minecraft == null ? ours : minecraft == Items.OAK_LOG ? "any log" : new ItemStack(minecraft).getHoverName().getString();
		return theirs.equals(ours) ? ours : ours + " (" + theirs + ")";
	}

	private static String things(Protos p, Protos.Deed d) {
		return d.what().stream().limit(3).map(i -> d.kind() == Layout.TRIGGER_MAKE ? Icons.itemName(p, i, p.baseQuality)
				: Names.of(Names.Kind.ENTITY, p.entities.get(i).name()).getString()).collect(Collectors.joining(" or "));
	}

	/** What a technology is given for that no lab does. */
	static String deed(Protos p, Protos.Deed d) {
		String things = things(p, d);
		String ores = d.ores().stream().map(o -> Names.of(Names.Kind.ENTITY, p.resources.get(o).name()).getString()).collect(Collectors.joining(" or "));
		return switch (d.kind()) {
		case Layout.TRIGGER_MAKE -> "Make " + d.count() + " " + things;
		case Layout.TRIGGER_MINE -> "Mine " + (ores.isEmpty() ? things : ores);
		case Layout.TRIGGER_BUILD -> "Build " + things;
		case Layout.TRIGGER_PLATFORM -> "Build a space platform";
		default -> "Not done in a lab";
		};
	}

	// ---- drawing and input ----

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);
		SimScreen.carried(g, this.font, this.playerInventoryTitle, this.slots, this.bag.x, this.bag.y, this.bag.h, SLOTS_X, SLOTS_Y);
		Grey.panel(g, this.work.x, this.work.y, this.work.w, this.work.h);
		this.ui.drawBase(g, () -> {
		});
	}

	@Override
	public void extractContents(GuiGraphicsExtractor g) {
		super.extractContents(g);

		if (this.menu.getCarried().isEmpty()) {
			this.ui.tooltip(g);
		}
	}

	@Override
	protected void extractLabels(GuiGraphicsExtractor g) {
		// They are on the plates already.
	}

	@Override
	public boolean typing() {
		return this.ui.typing();
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		if (this.ui.click(event.x(), event.y(), event)) {
			refresh();
			return true;
		}

		return super.mouseClicked(event, doubleClick);
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		if (this.ui.wheel(x, y, scrollY)) {
			refresh();
			return true;
		}

		return super.mouseScrolled(x, y, scrollX, scrollY);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (this.ui.key(event)) {
			refresh();
			return true;
		}

		if (Hands.OPEN.matches(event)) {
			onClose();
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

	/** For tests: the middle of the button or icon whose name starts like this, or null. */
	public double @Nullable [] buttonCentre(String name) {
		return this.ui.centre(name);
	}

	/** For tests: what stands in the search. */
	public String typed() {
		return this.ui.typed(Picker.SCROLL);
	}

	/** For tests: texts that are cut, or run over the edge. */
	public List<String> cuts() {
		return List.copyOf(this.ui.cuts);
	}

	/** Leads here from Minecraft's own inventory, beside the book of recipes. */
	public static final class Door extends AbstractWidget {
		private final @Nullable AbstractWidget beside;

		private Door(@Nullable AbstractWidget beside) {
			super(0, 0, 20, 18, Component.literal("Make by hand"));
			this.beside = beside;
			setTooltip(Tooltip.create(Component.literal("Make by hand, by the factory's recipes (").append(Hands.OPEN.getTranslatedKeyMessage()).append(")")));
		}

		public static void into(Screen screen) {
			if (screen instanceof InventoryScreen && ThroughputClient.any() != null) {
				List<AbstractWidget> widgets = Screens.getWidgets(screen);
				AbstractWidget book = widgets.stream().filter(w -> w instanceof ImageButton).findFirst().orElse(null);

				if (book != null) {
					widgets.add(new Door(book));
				}
			}
		}

		@Override
		protected void extractWidgetRenderState(GuiGraphicsExtractor g) {
			// The book moves aside when it is opened.
			setPosition(this.beside.getX() + this.beside.getWidth() + 2, this.beside.getY());
			Grey.button(g, getX(), getY(), getWidth(), getHeight(), isHovered(), false);
			ItemStack gear = new ItemStack(Throughput.ITEM);
			gear.set(Throughput.SIM_ITEM, "iron-gear-wheel");
			g.item(gear, getX() + 2, getY() + 1);
		}

		@Override
		public void onClick(MouseButtonEvent event, boolean doubleClick) {
			Hands.open();
		}

		@Override
		protected void updateWidgetNarration(NarrationElementOutput out) {
			defaultButtonNarrationText(out);
		}
	}
}
