package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.stream.IntStream;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A machine with recipes: what it makes, what it needs, how far it is. */
final class CrafterScreen extends SimScreen {
	private static final int FLOW_Y = TOP + 34;
	private static final int SIDE_Y = TOP + 74;
	private static final int OUT_X = LEFT + 130;
	private static final int PICK_COLUMNS = 11;
	private static final int PICK_ROWS = 4;
	private boolean picking;
	private int scroll;

	CrafterScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static int[] choices(EntityDetail d, Protos p) {
		Protos.EntityProto machine = p.entity(d.entity().proto());
		return IntStream.range(0, p.recipes.size()).filter(i -> {
			Protos.RecipeProto r = p.recipes.get(i);
			return machine.makes(r) && r.enabled() && !r.hidden();
		}).toArray();
	}

	private static Protos.RecipeProto recipe(EntityDetail d, Protos p) {
		return d.recipe() < 0 ? null : p.recipes.get(d.recipe());
	}

	private void choose(EntityDetail d, int recipe) {
		push(Action.setRecipe(this.menu.entity, recipe, d.recipeQuality()), false);
		this.picking = false;
	}

	@Override
	protected void arrange(EntityDetail d, Protos p) {
		Protos.RecipeProto r = recipe(d, p);
		this.buttons.add(new Button(LEFT, TOP, 26, 26, () -> this.picking = !this.picking,
				r == null ? List.of(Component.literal("Choose a recipe")) : describe(p, r)));

		if (this.picking) {
			int[] all = choices(d, p);
			this.scroll = Math.clamp(this.scroll, 0, Math.max(0, (all.length + PICK_COLUMNS) / PICK_COLUMNS - PICK_ROWS + 1));

			// The first place clears the recipe.
			for (int i = this.scroll * PICK_COLUMNS; i < Math.min(all.length + 1, (this.scroll + PICK_ROWS) * PICK_COLUMNS); i++) {
				int at = i - this.scroll * PICK_COLUMNS;
				int id = i == 0 ? -1 : all[i - 1];
				this.buttons.add(new Button(LEFT + 7 + at % PICK_COLUMNS * 18, TOP + 36 + at / PICK_COLUMNS * 18, 18, 18, () -> choose(d, id),
						id < 0 ? List.of(Component.literal("No recipe")) : describe(p, p.recipes.get(id))));
			}
		}

		EntityDetail.Inventory in = d.inventory(Layout.ROLE_INPUT);
		EntityDetail.Inventory out = d.inventory(Layout.ROLE_OUTPUT);

		if (in != null) {
			grid(in, LEFT, FLOW_Y, 4, 0, 2);
		}

		if (out != null) {
			grid(out, OUT_X, FLOW_Y, 4, 0, 2);
		}

		int x = LEFT;

		for (int role : new int[] {Layout.ROLE_FUEL, Layout.ROLE_BURNT, Layout.ROLE_MODULES}) {
			EntityDetail.Inventory inv = d.inventory(role);

			if (inv != null && !inv.slots().isEmpty()) {
				grid(inv, x, SIDE_Y + 9, 8, 0, 1);
				x += Math.max(36, inv.slots().size() * 18 + 8);
			}
		}
	}

	private void icon(GuiGraphicsExtractor g, Protos p, Protos.RecipeProto r, int x, int y) {
		Protos.RecipePart first = r.out().stream().filter(o -> !o.fluid()).findFirst().orElse(null);

		if (first != null) {
			item(g, p, first.id(), p.baseQuality, x, y, null);
		} else {
			// Fluids have no icon: a drop with the initial.
			g.fill(x + 3, y + 2, x + 13, y + 14, 0xFF3A4644);
			g.centeredText(this.font, r.name().substring(0, 1).toUpperCase(java.util.Locale.ROOT), x + 8, y + 4, Style.TEXT);
		}
	}

	@Override
	protected void draw(GuiGraphicsExtractor g, EntityDetail d, Protos p, int x, int y) {
		Protos.RecipeProto r = recipe(d, p);
		Style.well(g, x + LEFT, y + TOP, 26, 26);

		if (r != null) {
			icon(g, p, r, x + LEFT + 5, y + TOP + 5);
		} else {
			g.centeredText(this.font, "+", x + LEFT + 13, y + TOP + 9, Style.AMBER);
		}

		text(g, r == null ? "No recipe" : Names.of(r.name()).getString(), x + LEFT + 32, y + TOP + 1, Style.TEXT);
		text(g, d.stateName(), x + LEFT + 32, y + TOP + 11, Style.stateColor(d));
		text(g, energy(d), x + LEFT + 32, y + TOP + 21, Style.DIM);

		Style.bar(g, x + LEFT + 78, y + FLOW_Y + 5, 46, 9, d.progress() / 65535f, 0xFFB07A24);
		Style.bar(g, x + LEFT + 78, y + FLOW_Y + 17, 46, 4, d.bonusProgress() / 10000f, 0xFF6A4470);
		text(g, count(d.cycles()) == null ? d.cycles() + " made" : count(d.cycles()) + " made", x + LEFT + 78, y + FLOW_Y + 25, Style.DIM);

		if (r != null) {
			int line = 0;

			// Amounts present are not reported yet, only what each craft takes.
			for (Protos.RecipePart f : r.in()) {
				if (f.fluid()) {
					text(g, f.min() / 65536 + " " + Names.of(p.fluids.get(f.id()).name()).getString() + " each", x + OUT_X, y + SIDE_Y + 9 * line++,
							Style.DIM);
				}
			}
		}

		int side = x + LEFT;

		for (int role : new int[] {Layout.ROLE_FUEL, Layout.ROLE_BURNT, Layout.ROLE_MODULES}) {
			EntityDetail.Inventory inv = d.inventory(role);

			if (inv != null && !inv.slots().isEmpty()) {
				text(g, roleName(role), side, y + SIDE_Y, Style.DIM);
				side += Math.max(36, inv.slots().size() * 18 + 8);
			}
		}
	}

	@Override
	protected void drawOver(GuiGraphicsExtractor g, EntityDetail d, Protos p, int x, int y) {
		if (!this.picking) {
			return;
		}

		Style.panel(g, x + LEFT - 2, y + TOP + 28, INNER + 4, PICK_ROWS * 18 + 16);
		int[] all = choices(d, p);

		for (int i = this.scroll * PICK_COLUMNS; i < Math.min(all.length + 1, (this.scroll + PICK_ROWS) * PICK_COLUMNS); i++) {
			int at = i - this.scroll * PICK_COLUMNS;
			int px = x + LEFT + 8 + at % PICK_COLUMNS * 18;
			int py = y + TOP + 37 + at / PICK_COLUMNS * 18;
			Style.slot(g, px, py);

			if (i == 0) {
				g.centeredText(this.font, "x", px + 8, py + 4, Style.RED);
			} else {
				icon(g, p, p.recipes.get(all[i - 1]), px, py);
			}
		}
	}

	@Override
	protected boolean covered(double mouseX, double mouseY) {
		double y = mouseY - this.topPos;
		return this.picking && y >= TOP + 28 && y < TOP + 28 + PICK_ROWS * 18 + 16;
	}

	@Override
	public boolean mouseScrolled(double x, double y, double scrollX, double scrollY) {
		this.scroll -= (int) Math.signum(scrollY);
		return true;
	}
}
