package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A train stop: its name, how many trains it takes and which it is offered to first. */
final class StopScreen extends MachineScreen {
	StopScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private interface With {
		Action of(Part.TrainStop s);
	}

	private void stop(With with) {
		edit(Part.STOP, s -> Action.setStop(this.menu.entity, s.name(), s.limit(), s.priority(), s.enabled()), with::of);
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.TrainStop s = d.part(Part.STOP);
		int id = this.menu.entity;

		if (s == null) {
			super.main(ui, d, p);
			return;
		}

		ui.text(0, 2, "Name", Grey.DIM);
		ui.field("Name", 46, 0, INNER - 46, s.name(), 100, "Trains go to any stop of this name", v -> {
			if (!v.isBlank()) {
				stop(o -> Action.setStop(id, v.strip(), o.limit(), o.priority(), o.enabled()));
			}
		});
		ui.toggle(0, 20, 100, "Trains may stop", s.enabled(), "Without this, trains skip it",
				() -> stop(o -> Action.setStop(id, o.name(), o.limit(), o.priority(), !o.enabled())));
		boolean limited = s.limit() != -1;
		ui.toggle(0, 38, 100, "Limit trains to", limited, "How many may be here or on their way",
				() -> stop(o -> Action.setStop(id, o.name(), o.limit() == -1 ? 1 : -1, o.priority(), o.enabled())));

		if (limited) {
			ui.number("Limit", 100, 37, 40, Integer.toUnsignedLong(s.limit()), 0, 1_000_000, "How many may be here or on their way",
					v -> stop(o -> Action.setStop(id, o.name(), (int) v, o.priority(), o.enabled())));
		}

		ui.text(10, 56, "Priority", Grey.DIM);
		ui.number("Priority", 100, 55, 40, s.priority(), 0, 255, "Of stops with one name, higher ones are chosen first",
				v -> stop(o -> Action.setStop(id, o.name(), o.limit(), (int) v, o.enabled())));
		ui.fact(0, 78, INNER, "Trains here or on their way", s.trains() + (limited ? " of " + Integer.toUnsignedString(s.limit()) : ""));

		if (s.rail() < 0) {
			ui.text(0, 90, "No track runs past it", Grey.RED);
		}

		colour(ui, s.colour(), s.rail() < 0 ? 104 : 94);
	}
}
