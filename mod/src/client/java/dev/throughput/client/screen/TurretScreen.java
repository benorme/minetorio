package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A turret: its ammunition, its health and whom it shoots at first. */
final class TurretScreen extends MachineScreen {
	TurretScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private static boolean noPower(EntityDetail d) {
		return d.energy() == Layout.ENERGY_ELECTRIC && d.clockRate() == 0;
	}

	@Override
	protected String state(EntityDetail d) {
		Part.Turret t = d.part(Part.TURRET);
		return t == null ? "" : noPower(d) ? "No power" : t.empty() ? "No ammunition" : t.aims() ? "Shooting" : "On guard";
	}

	@Override
	protected int stateColor(EntityDetail d) {
		Part.Turret t = d.part(Part.TURRET);
		return t == null || noPower(d) || t.empty() ? Grey.STOPPED : Grey.GOES;
	}

	private void targets(Consumer<List<Integer>> how) {
		edit(Part.TURRET, t -> Action.setPriority(this.menu.entity, t.first(), t.only()), t -> {
			List<Integer> to = new ArrayList<>(t.first());
			how.accept(to);
			return Action.setPriority(this.menu.entity, to, t.only());
		});
	}

	private static String name(Protos p, int foe) {
		return Names.of(Names.Kind.ENTITY, p.entity(foe).name()).getString();
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Turret t = d.part(Part.TURRET);
		List<Part.Tank> tanks = d.part(Part.FLUIDS);
		int y = 0;

		for (Part.Tank k : tanks == null ? List.<Part.Tank>of() : tanks) {
			FluidScreen.gauge(ui, p, 0, y, INNER, k.fluid(), k.amount(), k.capacity());
			y += 22;
		}

		y = blocks(d.inventories(), y);

		if (t != null) {
			ui.text(0, y, "Health", Grey.DIM);
			ui.bar(40, y, INNER - 40, 8, t.health() / (double) Math.max(1, t.full()), Grey.DONE);
			y += 14;
			ui.text(0, y + 1, "Shoots first at", Grey.DIM);
			ui.button(INNER - 60, y - 2, 60, "Add", "Another kind to shoot at first", () -> {
				List<Integer> free = t.foes().stream().filter(f -> !t.first().contains(f)).toList();
				ui.open(Picker.name("Shoot first at", free.stream().map(f -> name(p, f)).toList(), null,
						n -> targets(to -> free.stream().filter(f -> name(p, f).equals(n) && !to.contains(f)).findFirst().ifPresent(to::add))));
			});
			y += 15;

			for (int i = 0; i < t.first().size(); i++) {
				int foe = t.first().get(i);
				ui.fit(4, y + 3, INNER - 22, i + 1 + ". " + name(p, foe), Grey.TEXT);
				ui.remove(INNER - 14, y, "Remove " + name(p, foe), () -> targets(to -> to.remove((Integer) foe)));
				y += 15;
			}

			ui.toggle(0, y, INNER, "Nothing but these", t.only(), "It lets all others pass",
					() -> edit(Part.TURRET, k -> Action.setPriority(this.menu.entity, k.first(), k.only()), k -> Action.setPriority(this.menu.entity, k.first(), !k.only())));
			y += 14;
		}

		runs(ui, d, facts(ui, d, p, y, POWER));
	}
}
