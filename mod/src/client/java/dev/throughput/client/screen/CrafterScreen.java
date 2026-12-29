package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.Hands;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import java.util.function.DoubleSupplier;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A machine with recipes: what it makes, what it needs, how far it is. */
final class CrafterScreen extends SimScreen {
	private static final int SIDE = 4;
	private static final int ARROW = 24;
	private boolean asked;

	CrafterScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private void choose(Ui ui, EntityDetail d, Protos p, List<Integer> open) {
		ui.open(Picker.recipe(p, open, d.recipe(), d.recipe() < 0 ? p.baseQuality : d.recipeQuality(), (id, q) -> push(Action.setRecipe(this.menu.entity, id, q))));
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Protos.RecipeProto r = d.recipe() < 0 ? null : p.recipes.get(d.recipe());
		List<Integer> open = d.part(Part.RECIPES);

		// Without a recipe there is nothing else to do here.
		if (r == null && open != null && !this.asked) {
			choose(ui, d, p, open);
		}

		this.asked = true;

		if (r != null) {
			ui.icon(0, 0, Icons.recipe(p, d.recipe()), null, describe(p, r), open == null ? null : b -> choose(ui, d, p, open));
			ui.name(22, 9, INNER - 22 - (open == null ? 0 : 50), Names.of(Names.Kind.RECIPE, r.name()).getString(), Grey.TEXT);
		} else {
			ui.fit(0, 5, INNER - 70, open == null ? "Makes what fits what is put in" : "Makes nothing yet", Grey.DIM);
		}

		if (open != null) {
			int w = r == null ? 66 : 48;
			ui.button(INNER - w, 2, w, r == null ? "Set recipe" : "Change", "Choose a recipe", () -> choose(ui, d, p, open));
		}

		int y = MachineScreen.bonus(ui, d, flow(ui, d, p, 24));
		Part.Silo silo = d.part(Part.SILO);

		if (silo != null) {
			y = rocket(ui, d, p, silo, y);
		}

		y = blocks(held(d, Layout.ROLE_FUEL, Layout.ROLE_BURNT, Layout.ROLE_MODULES), y);

		if (r != null && d.craftLen() > 0) {
			ui.fact(0, y + 1, INNER, "One batch takes", String.format(Locale.ROOT, "%.2f s", d.craftLen() / (double) (1 << 20) / 60));
			y += 10;
		}

		ui.fact(0, y + 1, INNER, "Made so far", String.format(Locale.ROOT, "%,d", d.cycles()));
		MachineScreen.runs(ui, d, y + 10);
	}

	/** What is on its way up: how far the rocket is, what it carries, and to whom it may go. */
	private int rocket(Ui ui, EntityDetail d, Protos p, Part.Silo s, int y) {
		int id = this.menu.entity;
		boolean ready = s.rocket() == Part.Silo.READY;
		ui.fact(0, y, INNER, ready ? "The rocket is ready" : s.rocket() == Part.Silo.RAISING ? "The rocket comes up" : "Rocket parts",
				ready ? "" : s.rocket() == Part.Silo.RAISING ? Facts.seconds(s.readyIn()) + " s" : s.parts() + " of " + s.need());
		ui.bar(0, y + 10, INNER, 8, s.rocket() != 0 ? 1 : s.parts() / (double) Math.max(1, s.need()), Grey.DONE);
		y += 23;
		ui.toggle(0, y, INNER, "Load what platforms ask for", s.automatic(), "Robots bring it by themselves", () -> push(Action.setSilo(id, !s.automatic())));
		y += 14;

		if (s.item() >= 0) {
			ui.fact(0, y, INNER, "Asked for", Icons.itemName(p, s.item(), s.quality()));
			y += 11;
		}

		y = blocks(held(d, Layout.ROLE_CARGO, Layout.ROLE_TRASH), y);

		if (s.place() >= 0) {
			ui.button(0, y, INNER, "New platform...", "Asks for one over " + Icons.place(p, s.place()) + ". It is built once a rocket brings it a starter pack", () -> {
				List<String> taken = s.overhead().stream().map(Part.Platform::name).toList();
				int n = 1;

				while (taken.contains("Platform " + n)) {
					n++;
				}

				Consumer<String> make = name -> push(Action.createPlatform(Hands.now().force(), s.place(), name));
				ui.open(Picker.name("Call it", List.of("Platform " + n), make, make));
			});
			y += 18;
		}

		if (s.overhead().isEmpty()) {
			ui.text(0, y + 2, "No platform is overhead", Grey.DIM);
			return y + 14;
		}

		List<String> names = new ArrayList<>();

		// Two may have one name.
		for (Part.Platform k : s.overhead()) {
			String name = k.name();

			for (int n = 2; names.contains(name); n++) {
				name = k.name() + " (" + n + ")";
			}

			names.add(name);
		}

		String sole = names.size() == 1 ? names.getFirst() : null;

		if (!ready) {
			ui.fact(0, y + 2, INNER, "Platforms overhead", sole == null ? names.size() + "" : sole);
			return y + 14;
		}

		ui.button(0, y, INNER, sole == null ? "Launch to..." : "Launch to " + sole, "Sends up all that is aboard", () -> {
			if (sole != null) {
				push(Action.launchRocket(id, s.overhead().getFirst().id()));
			} else {
				ui.open(Picker.name("Launch to", names, null, n -> push(Action.launchRocket(id, s.overhead().get(names.indexOf(n)).id()))));
			}
		});
		return y + 18;
	}

	/** Ingredients, an arrow that fills, and what comes out; fluids after the items. */
	private int flow(Ui ui, EntityDetail d, Protos p, int y) {
		int in = side(ui, d, p, Layout.ROLE_INPUT, Layout.FACT_FLUID_IN, 0, y);
		int out = side(ui, d, p, Layout.ROLE_OUTPUT, Layout.FACT_FLUID_OUT, INNER - SIDE * 18, y);
		int high = Math.max(18, Math.max(in, out));
		DoubleSupplier done = Running.of(d, Running::job);
		ui.paint((INNER - ARROW) / 2, y + (Math.min(high, 36) - 16) / 2, 16, (g, px, py, hot) -> Grey.arrow(g, px, py, done.getAsDouble()));
		return y + high + 6;
	}

	private int side(Ui ui, EntityDetail d, Protos p, int role, int key, int x, int y) {
		EntityDetail.Inventory inv = d.inventory(role);
		int at = 0;

		if (inv != null) {
			grid(inv, x, y, SIDE);
			at = inv.slots().size();
		}

		// A fluid is told as which it is, and then how much there is of it.
		for (int i = 0; i + 1 < d.facts().size(); i++) {
			if (d.facts().get(i).key() == key) {
				int fluid = (int) d.facts().get(i).value();
				long n = d.facts().get(i + 1).value() / 65536;
				ui.icon(x + at % SIDE * 18, y + at / SIDE * 18, Icons.fluid(p, fluid), count(n), Ui.tip(Icons.fluidName(p, fluid), String.format(Locale.ROOT, "%,d", n)), null);
				at++;
			}
		}

		return Math.ceilDiv(at, SIDE) * 18;
	}
}
