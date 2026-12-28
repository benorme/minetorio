package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.stream.IntStream;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A machine with recipes: what it makes, what it needs, how far it is. */
final class CrafterScreen extends SimScreen {
	private static final int FLOW_Y = TOP + 34;
	private static final int SIDE_Y = TOP + 74;
	private static final int OUT_X = LEFT + 130;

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

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Protos.RecipeProto r = d.recipe() < 0 ? null : p.recipes.get(d.recipe());
		List<Component> tip = r == null ? List.of(Component.literal("Choose a recipe")) : describe(p, r);
		ui.add(LEFT, TOP, 26, 26, tip.getFirst().getString(), (g, x, y, hot) -> {
			Style.well(g, x, y, 26, 26);
			(r == null ? Icons.ADD : Icons.recipe(p, d.recipe())).draw(g, ui.font, x + 5, y + 5);

			if (hot) {
				g.outline(x, y, 26, 26, Style.AMBER);
			}
		}, b -> ui.open(Picker.recipe(p, choices(d, p), id -> push(Action.setRecipe(this.menu.entity, id, d.recipeQuality())))), tip);
		ui.text(LEFT + 32, TOP + 1, r == null ? "No recipe" : Names.of(Names.Kind.RECIPE, r.name()).getString(), Style.TEXT);
		ui.text(LEFT + 32, TOP + 11, Facts.status(d), Style.stateColor(d));
		ui.text(LEFT + 32, TOP + 21, energy(d), Style.DIM);

		EntityDetail.Inventory in = d.inventory(Layout.ROLE_INPUT);
		EntityDetail.Inventory out = d.inventory(Layout.ROLE_OUTPUT);

		if (in != null) {
			grid(in, LEFT, FLOW_Y, 4, 0, 2);
		}

		if (out != null) {
			grid(out, OUT_X, FLOW_Y, 4, 0, 2);
		}

		ui.bar(LEFT + 78, FLOW_Y + 5, 46, 9, d.progress() / 65535.0, 0xFFB07A24);
		ui.bar(LEFT + 78, FLOW_Y + 17, 46, 4, d.bonusProgress() / 10000.0, 0xFF6A4470);
		ui.text(LEFT + 78, FLOW_Y + 25, (count(d.cycles()) == null ? d.cycles() + "" : count(d.cycles())) + " made", Style.DIM);

		int line = 0;

		for (Facts.Line f : Facts.lines(d, ThroughputClient.sim(), p, MachineScreen.POWER)) {
			if (line < 4) {
				ui.fit(LEFT + 104, SIDE_Y + 9 * line++, INNER - 104, f.label() + " " + f.value(), Style.DIM);
			}
		}

		int x = LEFT;

		for (int role : new int[] {Layout.ROLE_FUEL, Layout.ROLE_BURNT, Layout.ROLE_MODULES}) {
			EntityDetail.Inventory inv = d.inventory(role);

			if (inv != null && !inv.slots().isEmpty()) {
				ui.text(x, SIDE_Y, roleName(role), Style.DIM);
				grid(inv, x, SIDE_Y + 9, 8, 0, 1);
				x += Math.max(36, inv.slots().size() * 18 + 8);
			}
		}
	}
}
