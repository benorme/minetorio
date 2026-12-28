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
import dev.throughput.sim.HandsPayload;
import dev.throughput.sim.Handiwork;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.screen.v1.Screens;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.ImageButton;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/** Making things by hand: what one knows how to make, what one has enough for, and what is being made. */
public final class HandScreen extends Screen {
	private static final int WIDTH = 238;
	private static final int HEIGHT = 218;
	private static final int LEFT = 10;
	private static final int INNER = WIDTH - 2 * LEFT;
	private static final int COLUMNS = 11;
	private static final int ROWS = 6;
	/** Kept from one time to the next. */
	private static final Map<String, String> TYPED = new HashMap<>();
	private static boolean all = true;

	private final Ui ui = new Ui(this.font);
	private Map<Integer, Integer> stock = Map.of();
	private Set<Integer> known = Set.of();
	/** Of what is known, what there is enough for. */
	private final Set<Integer> can = new HashSet<>();
	private int x;
	private int y;

	public HandScreen() {
		super(Component.literal("Make by hand"));
	}

	@Override
	protected void init() {
		this.x = (this.width - WIDTH) / 2;
		this.y = (this.height - HEIGHT) / 2;
		refresh();
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	@Override
	public void tick() {
		refresh();
	}

	private void refresh() {
		SimClient sim = ThroughputClient.any();
		Protos p = sim == null ? null : sim.protos();
		this.ui.begin();

		if (p == null || this.minecraft.player == null) {
			return;
		}

		ForceDetail f = sim.force(Hands.now().force());
		Map<Integer, Integer> now = Hands.stock(p, this.minecraft.player.getInventory());

		// Dear, so only when it may have changed.
		if (f != null && !(now.equals(this.stock) && f.byHand().equals(this.known))) {
			this.stock = now;
			this.known = f.byHand();
			this.can.clear();
			Handiwork.Book book = Handiwork.Book.of(p, this.known);
			this.known.stream().filter(r -> Handiwork.plan(book, r, 1, now) != null).forEach(this.can::add);
		}

		build(p, f);
		this.ui.end(p);
	}

	// ---- layout ----

	private static String name(Protos p, int recipe) {
		return Names.of(Names.Kind.RECIPE, p.recipes.get(recipe).name()).getString();
	}

	private void build(Protos p, @Nullable ForceDetail f) {
		this.ui.search("hands", LEFT, 22, 108, TYPED);
		this.ui.toggle(LEFT + 116, 23, INNER - 116, "What I lack too", all, "Also show what there are not enough parts for", () -> all = !all);

		if (f == null) {
			this.ui.text(LEFT, 44, "One moment", Style.DIM);
			return;
		}

		String wanted = TYPED.getOrDefault("hands", "").strip().toLowerCase(Locale.ROOT);
		// As the machines' own list has them: things that belong together are beside each other.
		List<Integer> list = this.known.stream().filter(r -> !p.recipes.get(r).hidden() && (all || this.can.contains(r)) && name(p, r).toLowerCase(Locale.ROOT).contains(wanted))
				.sorted().toList();

		if (list.isEmpty()) {
			this.ui.text(LEFT, 44, wanted.isEmpty() ? "There is nothing you have the parts for" : "Nothing here is called that", Style.DIM);
		}

		Handiwork.Book book = Handiwork.Book.of(p, this.known);
		this.ui.rows("hands", LEFT, 38, INNER, ROWS * 18, 18, (list.size() + COLUMNS - 1) / COLUMNS, (row, at) -> {
			for (int i = row * COLUMNS; i < Math.min(list.size(), (row + 1) * COLUMNS); i++) {
				int recipe = list.get(i);
				boolean enough = this.can.contains(recipe);
				Icons.Icon icon = Icons.recipe(p, recipe);
				int made = (int) p.recipes.get(recipe).out().getFirst().min();
				this.ui.add(LEFT + i % COLUMNS * 18, at, 18, 18, name(p, recipe), (g, px, py, hot) -> {
					Style.slot(g, px + 1, py + 1);
					this.ui.hold(icon, px + 1, py + 1, SimScreen.count(made), px + 18, py + 18, enough ? 0 : 0xB0343634, hot);
				}, b -> make(book, recipe, b), tip(p, book, recipe));
			}
		});

		this.ui.line(LEFT, 150, INNER);
		jobs(p);
		next(p, f);
	}

	private static void make(Handiwork.Book book, int recipe, int button) {
		int each = (int) book.recipes().get(recipe).out().getFirst().min();
		boolean lots = Minecraft.getInstance().hasShiftDown();
		Hands.ask(HandPayload.MAKE, recipe, lots ? Handiwork.MOST : button == 1 ? Math.max(1, 5 / Math.max(1, each)) : 1);
	}

	private List<Component> tip(Protos p, Handiwork.Book book, int recipe) {
		Protos.RecipeProto r = p.recipes.get(recipe);
		List<Component> out = new ArrayList<>();
		out.add(Component.literal(name(p, recipe) + (r.out().getFirst().min() > 1 ? ", " + r.out().getFirst().min() + " at a time" : "")));

		for (Protos.RecipePart i : r.in()) {
			int have = this.stock.getOrDefault(i.id(), 0);
			boolean made = have < i.min() && this.can.contains(recipe);
			out.add(Component.literal("  " + i.min() + " " + called(p, i.id()) + (made ? " (made on the way)" : have < i.min() ? " (you have " + have + ")" : ""))
					.withColor(made ? Style.AMBER : have < i.min() ? Style.RED : Style.TEXT));
		}

		Handiwork.Plan plan = Handiwork.plan(book, recipe, 1, this.stock);
		out.add(Component.literal(String.format(Locale.ROOT, "%.1f s", (plan == null ? r.ticks() : plan.ticks(book)) / 60.0)).withColor(Style.DIM));

		if (plan != null) {
			out.add(Component.literal("Click for one, right-click for five, Shift for all you can").withColor(Style.DIM));
		}

		return out;
	}

	private void jobs(Protos p) {
		HandsPayload now = Hands.now();

		if (now.jobs().isEmpty()) {
			this.ui.text(LEFT, 159, "Your hands are free", Style.DIM);
			return;
		}

		for (int i = 0; i < Math.min(COLUMNS, now.jobs().size()); i++) {
			Handiwork.Shown j = now.jobs().get(i);
			int job = i;
			this.ui.icon(LEFT + i * 18, 154, Icons.recipe(p, j.recipe()), SimScreen.count(j.left()), Ui.tip(name(p, j.recipe()) + ", " + j.left() + " to go",
					"Click to leave it; you get back what is not used up"), b -> Hands.ask(HandPayload.DROP, job, 0));
		}

		this.ui.bar(LEFT, 174, INNER, 7, now.jobs().getFirst().done() / 65536.0, 0xFFB07A24);
	}

	/** Before there is a lab, new things come with what one does. */
	private void next(Protos p, ForceDetail f) {
		if (f.research() == null) {
			return;
		}

		int n = Math.min(p.techs.size(), f.research().techs().size());
		int[] open = IntStream.range(0, n).filter(t -> !p.techs.get(t).deed().lab() && f.research().techs().get(t).level() == 0
				&& p.techs.get(t).needs().stream().allMatch(o -> f.research().techs().get(o).level() > 0)).limit(2).toArray();

		if (open.length == 0 && f.research().current() < 0) {
			this.ui.text(LEFT, 186, "New things come out of a lab now:", Style.TEXT);
			this.ui.text(LEFT, 197, "put science in and choose one there", Style.TEXT);
		}

		if (open.length > 0 && Hands.now().jobs().isEmpty()) {
			this.ui.text(LEFT, 174, "What opens new things:", Style.DIM);
		}

		for (int i = 0; i < open.length; i++) {
			Protos.Deed d = p.techs.get(open[i]).deed();
			Part.TechState s = f.research().techs().get(open[i]);
			// The core counts, and of a single thing there is nothing to count.
			String what = d.count() > 1 && d.kind() == Layout.TRIGGER_MAKE ? s.done() * s.units() / 65536 + " of " + d.count() + " " + things(p, d) : deed(p, d);
			this.ui.fit(LEFT, 186 + i * 11, INNER, what + ": " + Icons.techName(p, open[i]), Style.TEXT);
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
		Style.panel(g, this.x, this.y, WIDTH, HEIGHT);
		g.text(this.font, this.title.getString(), this.x + LEFT, this.y + 8, Style.TEXT, false);
		this.ui.drawBase(g, this.x, this.y);
		this.ui.finish(g);
		this.ui.tooltip(g, this.x, this.y);
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		if (this.ui.click(event.x() - this.x, event.y() - this.y, event)) {
			refresh();
			return true;
		}

		return super.mouseClicked(event, doubleClick);
	}

	@Override
	public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) {
		if (this.ui.wheel(mouseX - this.x, mouseY - this.y, scrollY)) {
			refresh();
			return true;
		}

		return super.mouseScrolled(mouseX, mouseY, scrollX, scrollY);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (this.ui.key(event)) {
			refresh();
			return true;
		}

		if (Hands.OPEN.matches(event) || this.minecraft.options.keyInventory.matches(event)) {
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
		double[] at = this.ui.centre(name);
		return at == null ? null : new double[] {this.x + at[0], this.y + at[1]};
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
			Style.plate(g, getX(), getY(), getWidth(), getHeight());
			ItemStack gear = new ItemStack(Throughput.ITEM);
			gear.set(Throughput.SIM_ITEM, "iron-gear-wheel");
			g.item(gear, getX() + 2, getY() + 1);

			if (isHovered()) {
				g.outline(getX(), getY(), getWidth(), getHeight(), Style.AMBER);
			}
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
