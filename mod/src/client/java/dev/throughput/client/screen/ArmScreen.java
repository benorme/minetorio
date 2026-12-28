package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.function.UnaryOperator;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** An arm: what it moves from where to where, which things, and how many at once. */
final class ArmScreen extends SimScreen {
	private static final int BOTH = 3;

	ArmScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	/** What is set together; {@code limit} is 0 for none. */
	private record Settings(int limit, boolean leave, int lanes) {
		static Settings of(EntityDetail d) {
			return new Settings((int) d.fact(Layout.FACT_HAND_LIMIT, 0), d.fact(Layout.FACT_LEAVE_LISTED, 0) != 0, (int) d.fact(Layout.FACT_LANES, BOTH));
		}

		Settings limit(int n) {
			return new Settings(n, this.leave, this.lanes);
		}

		Action action(int entity) {
			return Action.setInserter(entity, this.limit, this.leave, this.lanes);
		}
	}

	private void set(UnaryOperator<Settings> how) {
		int id = this.menu.entity;
		edit(Settings::of, s -> s.action(id), s -> how.apply(s).action(id));
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Settings s = Settings.of(d);
		boolean belt = end(ui, d, p, 3, "From", Layout.FACT_PICKUP_ENTITY);
		end(ui, d, p, 15, "To", Layout.FACT_DROP_ENTITY);
		ui.right(INNER, 0, "In hand", Grey.DIM);
		held(d, Layout.ROLE_HAND).forEach(hand -> grid(hand, INNER - 18, 10, 1));
		int y = blocks(held(d, Layout.ROLE_FUEL, Layout.ROLE_BURNT), 31);

		if (belt || s.lanes != BOTH) {
			ui.text(0, y + 2, "Side of the belt", Grey.DIM);

			for (int i = 0; i < 2; i++) {
				int bit = 1 << i;
				String side = i == 0 ? "left" : "right";
				ui.toggle(90 + i * 46, y, 44, side, (s.lanes & bit) != 0, "Take from the " + side + " side of a belt", () -> set(o -> new Settings(o.limit, o.leave, o.lanes ^ bit)));
			}

			y += 16;
		}

		EntityDetail.Inventory filters = d.inventory(Layout.ROLE_MAIN);

		if (filters != null && !filters.slots().isEmpty()) {
			boolean on = d.fact(Layout.FACT_FILTERING, 0) != 0;
			ui.toggle(0, y + 2, 76, "Use filters", on, "Move only some things", () -> push(Action.setFiltering(this.menu.entity, !on)));
			ui.either(80, y, INNER - 80, List.of("Whitelist", "Blacklist"), s.leave ? 1 : 0, List.of("Moves only these", "Moves all but these"),
					k -> set(o -> new Settings(o.limit, k == 1, o.lanes)));
			y = grid(filters, 0, y + 17, COLUMNS) + 5;
		}

		int most = (int) d.fact(Layout.FACT_HAND_MOST, 1);
		ui.toggle(0, y + 2, 92, "At most at once", s.limit > 0, "How many it takes in one go", () -> set(o -> o.limit(o.limit > 0 ? 0 : most)));

		if (s.limit > 0) {
			ui.slider("Hand", 96, y, INNER - 96, Math.min(s.limit, most), 1, most, "", n -> set(o -> o.limit(n)));
		} else {
			ui.right(INNER, y + 4, "takes up to " + most, Grey.DIM);
		}

		MachineScreen.runs(ui, d, y + 17);
	}

	/** One end of its way; true if a belt is there. */
	private static boolean end(Ui ui, EntityDetail d, Protos p, int y, String label, int key) {
		SimClient sim = ThroughputClient.sim();
		int id = (int) d.fact(key, -1);
		EntityDetail other = id < 0 || sim == null ? null : sim.detail(id);
		Protos.EntityProto e = other == null ? null : p.entity(other.entity().proto());
		ui.text(0, y + 1, label, Grey.DIM);
		ui.fit(32, y + 1, INNER - 32 - 44, id < 0 ? "the ground" : e == null ? "..." : Names.of(Names.Kind.ENTITY, e.name()).getString(), Grey.TEXT);
		return e != null && (e.entityClass() == Layout.CLASS_BELT || e.entityClass() == Layout.CLASS_LOADER);
	}
}
