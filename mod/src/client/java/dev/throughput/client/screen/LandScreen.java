package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.nat.Land;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.SimChunkGenerator;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.ScrollableLayout;
import net.minecraft.client.gui.components.StringWidget;
import net.minecraft.client.gui.layouts.GridLayout;
import net.minecraft.client.gui.layouts.HeaderAndFooterLayout;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.PresetEditor;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/** How much of what there is to be in a flat factory world, before it is made. */
public final class LandScreen extends Screen {
	/** Of 256, as a {@link Land.Dial} has it. 0 is none at all. */
	private static final List<Integer> STEPS = List.of(64, 128, 192, 256, 320, 384, 512, 640, 768, 1024, 1280);
	private static final int NAME = 90;
	private static final int BUTTON = 70;
	private static final int ROW = 20;

	/** What can be set, and which of the three there are for it. */
	private enum Row {
		IRON(true), COPPER(true), COAL(true), STONE(true), URANIUM(true), OIL(true), WATER(false), CLIFFS(false), TREES(false), NESTS(false);

		private final boolean rich;

		Row(boolean rich) {
			this.rich = rich;
		}

		Land.Dial of(FactoryLand.Plenty p) {
			return switch (this) {
			case WATER -> p.water();
			case CLIFFS -> p.cliffs();
			case TREES -> p.trees();
			case NESTS -> p.nests();
			default -> p.ores().get(ordinal());
			};
		}

		FactoryLand.Plenty with(FactoryLand.Plenty p, Land.Dial d) {
			List<Land.Dial> ores = new ArrayList<>(p.ores());

			if (this.rich) {
				ores.set(ordinal(), d);
			}

			return new FactoryLand.Plenty(ores, this == WATER ? d : p.water(), this == TREES ? d : p.trees(), this == CLIFFS ? d : p.cliffs(), this == NESTS ? d : p.nests(), p.generation());
		}
	}

	private final HeaderAndFooterLayout layout = new HeaderAndFooterLayout(this);
	private final Screen parent;
	private final Consumer<FactoryLand.Plenty> done;
	private FactoryLand.Plenty land;
	private @Nullable ScrollableLayout rows;

	private LandScreen(Screen parent, FactoryLand.Plenty land, Consumer<FactoryLand.Plenty> done) {
		super(text("title"));
		this.parent = parent;
		this.land = land;
		this.done = done;
	}

	/** The editor of a kind of world: ours if it is ours, or {@code other}. */
	public static @Nullable PresetEditor editor(WorldCreationUiState.WorldTypeEntry kind, @Nullable PresetEditor other) {
		return kind.preset() != null && kind.preset().is(Throughput.id("factory")) ? (screen, now) -> of(screen) : other;
	}

	private static Screen of(CreateWorldScreen screen) {
		WorldCreationUiState state = screen.getUiState();
		FactoryLand.Plenty now = state.getSettings().selectedDimensions().overworld() instanceof SimChunkGenerator g && g.land() != null ? g.land() : FactoryLand.Plenty.USUAL;
		return new LandScreen(screen, now, land -> state.updateDimensions((registries, dimensions) -> dimensions.overworld() instanceof SimChunkGenerator g
				? dimensions.replaceOverworldGenerator(registries, g.with(land)) : dimensions));
	}

	private static Component text(String key) {
		return Component.translatable("throughput.land." + key);
	}

	private static Component percent(int part) {
		return part == 0 ? text("none") : Component.literal(Math.round(part * 100 / 256f) + " %");
	}

	/** A step in the list, or as it is if somebody has written another into a file. */
	private static CycleButton<Integer> button(Component name, int now, boolean none, Consumer<Integer> set) {
		List<Integer> steps = new ArrayList<>(STEPS);

		if (none) {
			steps.addFirst(0);
		}

		if (!steps.contains(now)) {
			steps.add(now);
			steps.sort(null);
		}

		return CycleButton.builder(LandScreen::percent, now).withValues(steps).displayOnlyValue().create(0, 0, BUTTON, ROW, name, (b, v) -> set.accept(v));
	}

	@Override
	protected void init() {
		this.layout.addTitleHeader(this.title, this.font);
		GridLayout grid = new GridLayout().spacing(4);
		String[] columns = {"frequency", "size", "richness"};

		for (int i = 0; i < columns.length; i++) {
			grid.addChild(new StringWidget(text(columns[i]), this.font), 0, i + 1, s -> s.alignHorizontallyCenter());
		}

		for (Row r : Row.values()) {
			int line = r.ordinal() + 1;
			Component name = text(r.name().toLowerCase(java.util.Locale.ROOT));
			Land.Dial d = r.of(this.land);
			grid.addChild(new StringWidget(NAME, this.font.lineHeight, name, this.font), line, 0, s -> s.alignVerticallyMiddle());
			grid.addChild(button(name, d.frequency(), false, v -> set(r, new Land.Dial(v, r.of(this.land).size(), r.of(this.land).richness()))), line, 1);
			grid.addChild(button(name, d.size(), true, v -> set(r, new Land.Dial(r.of(this.land).frequency(), v, r.of(this.land).richness()))), line, 2);

			if (r.rich) {
				grid.addChild(button(name, d.richness(), false, v -> set(r, new Land.Dial(r.of(this.land).frequency(), r.of(this.land).size(), v))), line, 3);
			}
		}

		this.rows = this.layout.addToContents(new ScrollableLayout(this.minecraft, grid, this.layout.getContentHeight()));
		LinearLayout footer = this.layout.addToFooter(LinearLayout.horizontal().spacing(8));
		footer.addChild(Button.builder(CommonComponents.GUI_DONE, b -> {
			this.done.accept(this.land);
			onClose();
		}).build());
		footer.addChild(Button.builder(CommonComponents.GUI_CANCEL, b -> onClose()).build());
		this.layout.visitWidgets(this::addRenderableWidget);
		repositionElements();
	}

	private void set(Row row, Land.Dial dial) {
		this.land = row.with(this.land, dial);
	}

	@Override
	protected void repositionElements() {
		this.layout.arrangeElements();

		// It takes the height of what is in it, which that has only once it is arranged.
		if (this.rows != null) {
			this.rows.setMaxHeight(this.layout.getContentHeight());
			this.layout.arrangeElements();
		}
	}

	@Override
	public void onClose() {
		this.minecraft.gui.setScreen(this.parent);
	}
}
