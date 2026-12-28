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

		ui.text(LEFT, TOP + 2, "Name", Style.DIM);
		ui.field("Name", LEFT + 46, TOP, INNER - 46, s.name(), 100, "Trains go to any stop of this name", v -> {
			if (!v.isBlank()) {
				stop(o -> Action.setStop(id, v.strip(), o.limit(), o.priority(), o.enabled()));
			}
		});
		ui.toggle(LEFT, TOP + 20, 100, "Trains may stop", s.enabled(), "Without this, trains skip it",
				() -> stop(o -> Action.setStop(id, o.name(), o.limit(), o.priority(), !o.enabled())));
		boolean limited = s.limit() != -1;
		ui.toggle(LEFT, TOP + 38, 100, "Limit trains to", limited, "How many may be here or on their way",
				() -> stop(o -> Action.setStop(id, o.name(), o.limit() == -1 ? 1 : -1, o.priority(), o.enabled())));

		if (limited) {
			ui.number("Limit", LEFT + 100, TOP + 37, 40, Integer.toUnsignedLong(s.limit()), 0, 1_000_000, "How many may be here or on their way",
					v -> stop(o -> Action.setStop(id, o.name(), (int) v, o.priority(), o.enabled())));
		}

		ui.text(LEFT + 10, TOP + 56, "Priority", Style.DIM);
		ui.number("Priority", LEFT + 100, TOP + 55, 40, s.priority(), 0, 255, "Of stops with one name, higher ones are chosen first",
				v -> stop(o -> Action.setStop(id, o.name(), o.limit(), (int) v, o.enabled())));
		ui.fact(LEFT, TOP + 78, INNER, "Trains here or on their way", s.trains() + (limited ? " of " + Integer.toUnsignedString(s.limit()) : ""));

		if (s.rail() < 0) {
			ui.text(LEFT, TOP + 90, "No track runs past it", Style.RED);
		}
	}
}
