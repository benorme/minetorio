package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.List;
import java.util.function.UnaryOperator;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** A belt and what lies on it; of a splitter also which side comes first, and the one item that goes to a side of its own. */
final class BeltScreen extends MachineScreen {
	private static final int LEFT = 0;
	private static final int RIGHT = 1;
	private static final int NEITHER = 2;
	/** In the order they are shown. */
	private static final List<Integer> SIDES = List.of(LEFT, NEITHER, RIGHT);
	private static final List<String> NAMES = List.of("Left", "Neither", "Right");

	BeltScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	private record Settings(int in, int out, int filter) {
		static Settings of(EntityDetail d) {
			return new Settings((int) d.fact(Layout.FACT_IN_SIDE, NEITHER), (int) d.fact(Layout.FACT_OUT_SIDE, NEITHER), (int) d.fact(Layout.FACT_SPLIT_FILTER, -1));
		}

		Action action(int entity) {
			return Action.setSplitter(entity, this.in, this.out, this.filter);
		}
	}

	private void set(UnaryOperator<Settings> how) {
		int id = this.menu.entity;
		edit(Settings::of, s -> s.action(id), s -> how.apply(s).action(id));
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		int y = d.facts().stream().anyMatch(f -> f.key() == Layout.FACT_IN_SIDE) ? splitter(ui, d, p) : 0;
		y = blocks(d.inventories(), y);
		runs(ui, d, facts(ui, d, p, y, Layout.FACT_IN_SIDE, Layout.FACT_OUT_SIDE, Layout.FACT_SPLIT_FILTER));
	}

	private int splitter(Ui ui, EntityDetail d, Protos p) {
		Settings s = Settings.of(d);
		ui.text(0, 4, "Input first", Grey.DIM);
		ui.either(62, 0, INNER - 62, NAMES, SIDES.indexOf(s.in), List.of("Input: left first", "Input: both alike", "Input: right first"),
				k -> set(o -> new Settings(SIDES.get(k), o.out, o.filter)));
		ui.text(0, 20, "Output first", Grey.DIM);
		ui.either(62, 16, INNER - 62, NAMES, SIDES.indexOf(s.out), List.of("Output: left first", "Output: both alike", "Output: right first"),
				k -> set(o -> new Settings(o.in, SIDES.get(k), SIDES.get(k) == NEITHER ? -1 : o.filter)));

		if (s.out == NEITHER) {
			return 36;
		}

		String side = s.out == LEFT ? "left" : "right";
		ui.icon(0, 33, s.filter < 0 ? Icons.ADD : Icons.item(p, s.filter, p.baseQuality), null,
				Ui.tip("Splitter filter", "Only this goes " + side + ", all else the other way", "Click to choose, right-click to clear"), b -> {
					if (b == 1) {
						set(o -> new Settings(o.in, o.out, -1));
					} else {
						ui.open(Picker.plainItem(p, "No filter", item -> set(o -> new Settings(o.in, o.out, item))));
					}
				});
		ui.fit(23, 38, INNER - 23, s.filter < 0 ? "No filter" : Icons.itemName(p, s.filter, p.baseQuality) + " goes " + side, Grey.TEXT);
		return 56;
	}
}
