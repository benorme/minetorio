package dev.throughput.client.screen;

import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/** Combinators, lamps, power switches, speakers and display panels. */
final class DeviceScreen extends MachineScreen {
	/** Height of the strip that shows what a combinator puts out. */
	private static final int OUTPUT = 34;

	DeviceScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected List<Page> pages(EntityDetail d, Protos p) {
		return List.of(new Page("Settings", d.has(Part.COMBINATOR) || d.has(Part.DEVICE), this::main));
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Combinator c = d.part(Part.COMBINATOR);
		Part.Device k = d.part(Part.DEVICE);

		if (c != null) {
			switch (c.params()) {
			case Circuit.Constant v -> constant(ui, p, v);
			case Circuit.Arithmetic v -> arithmetic(ui, p, v);
			case Circuit.Decider v -> decider(ui, p, v);
			case Circuit.Selector v -> selector(ui, p, v);
			}

			int y = FULL_BOTTOM - OUTPUT + 4;
			ui.line(LEFT, y - 3, INNER);
			ui.text(LEFT, y, c.output().isEmpty() ? "It puts out nothing" : "It puts out", Style.DIM);
			ui.right(LEFT + INNER, y, c.output().size() > 11 ? "first 11 of " + c.output().size() : "", Style.DIM);
			Conditions.values(ui, p, LEFT, y + 11, c.output(), 0);
		} else if (k != null) {
			switch (k.settings()) {
			case Circuit.Lamp v -> lamp(ui, p, d, k, v);
			case Circuit.Switch v -> power(ui, k, v);
			case Circuit.Speaker v -> speaker(ui, p, k, v);
			case Circuit.Panel v -> panel(ui, p, v);
			case Circuit.Plain v -> ui.text(LEFT, TOP, "It has no settings", Style.DIM);
			}
		} else {
			super.main(ui, d, p);
		}
	}

	private <T extends Circuit.Params> void params(Class<T> kind, Consumer<T> how) {
		change(Part.COMBINATOR, c -> Action.setCombinator(this.menu.entity, c.params()), c -> how.accept(kind.cast(c.params())));
	}

	private <T extends Circuit.Device> void device(Class<T> kind, Consumer<T> how) {
		change(Part.DEVICE, k -> Action.setDevice(this.menu.entity, k.settings()), k -> how.accept(kind.cast(k.settings())));
	}

	/** Which part of a list a line of the screen is; {@code at} -1 is its heading. */
	private record Line(int list, int at) {
	}

	private static int room(int y) {
		return FULL_BOTTOM - OUTPUT - y - 2;
	}

	// ---- combinators ----

	private void constant(Ui ui, Protos p, Circuit.Constant c) {
		ui.toggle(LEFT, TOP, 80, "Switched on", c.enabled, "", () -> params(Circuit.Constant.class, v -> v.enabled = !v.enabled));
		List<Line> lines = new ArrayList<>();

		for (int s = 0; s < c.sections.size(); s++) {
			lines.add(new Line(s, -1));

			// Two to a line, and room for one more.
			for (int i = 0; i <= c.sections.get(s).values.size(); i += 2) {
				lines.add(new Line(s, i));
			}
		}

		lines.add(new Line(-1, -1));
		int top = TOP + 14;
		ui.rows("constant", LEFT, top, INNER, room(top), 20, lines.size(), (i, y) -> {
			int s = lines.get(i).list;
			int from = lines.get(i).at;

			if (s < 0) {
				ui.button(LEFT, y + 4, 90, "Add a section", "", () -> params(Circuit.Constant.class, v -> v.sections.add(new Circuit.Section())));
			} else if (from < 0) {
				ui.toggle(LEFT, y + 6, 90, "Section " + (s + 1), c.sections.get(s).active, "", () -> params(Circuit.Constant.class, v -> v.sections.get(s).active = !v.sections.get(s).active));
				ui.button(LEFT + 192, y + 4, 14, "x", "Remove section " + (s + 1), () -> params(Circuit.Constant.class, v -> v.sections.remove(s)));
			} else {
				for (int k = from; k <= Math.min(from + 1, c.sections.get(s).values.size()); k++) {
					value(ui, p, c.sections.get(s), s, k, LEFT + 10 + (k - from) * 98, y);
				}
			}
		});
	}

	private void value(Ui ui, Protos p, Circuit.Section section, int s, int k, int x, int y) {
		String name = "Signal " + (s + 1) + "." + (k + 1);

		if (k == section.values.size()) {
			ui.icon(x, y, Icons.ADD, null, Ui.tip("Add a signal to section " + (s + 1)), b -> ui.open(Picker.signal(p, false, id -> {
				if (id != Circuit.NO_SIGNAL) {
					params(Circuit.Constant.class, v -> v.sections.get(s).values.add(new Circuit.Value(id, 1)));
				}
			})));
			return;
		}

		Circuit.Value now = section.values.get(k);
		Conditions.signal(ui, p, x, y, name, now.signal, false, id -> params(Circuit.Constant.class, v -> {
			if (id == Circuit.NO_SIGNAL) {
				v.sections.get(s).values.remove(k);
			} else {
				v.sections.get(s).values.get(k).signal = id;
			}
		}));
		ui.number(name + " value", x + 20, y + 3, 62, now.value, Integer.MIN_VALUE, Integer.MAX_VALUE, "",
				n -> params(Circuit.Constant.class, v -> v.sections.get(s).values.get(k).value = (int) n));
	}

	private void arithmetic(Ui ui, Protos p, Circuit.Arithmetic a) {
		int y = TOP + 6;
		ui.text(LEFT, y, "Takes", Style.DIM);
		Conditions.operand(ui, p, LEFT, y + 12, "Left", a.first, true, true, how -> params(Circuit.Arithmetic.class, v -> how.accept(v.first)));
		ui.choice(LEFT + 70, y + 15, 30, Circuit.OPS, a.op, "Operation", n -> params(Circuit.Arithmetic.class, v -> v.op = n));
		Conditions.operand(ui, p, LEFT + 106, y + 12, "Right", a.second, true, true, how -> params(Circuit.Arithmetic.class, v -> how.accept(v.second)));
		ui.text(LEFT, y + 42, "and puts it out as", Style.DIM);
		Conditions.signal(ui, p, LEFT + 106, y + 37, "Result", a.output, true, s -> params(Circuit.Arithmetic.class, v -> v.output = s));
	}

	private void decider(Ui ui, Protos p, Circuit.Decider d) {
		List<Line> lines = new ArrayList<>();
		List<List<?>> lists = List.of(d.tests, d.outputs, d.otherwise);

		// Under each heading its entries, then the place to add one.
		for (int l = 0; l < 3; l++) {
			for (int i = -1; i <= lists.get(l).size(); i++) {
				lines.add(new Line(l, i));
			}
		}

		ui.rows("decider", LEFT, TOP, INNER, room(TOP), 20, lines.size(), (i, y) -> {
			int l = lines.get(i).list;
			int k = lines.get(i).at;

			if (k < 0) {
				ui.text(LEFT, y + 9, l == 0 ? "If" : l == 1 ? "Then put out" : "Otherwise put out", Style.DIM);
			} else if (l == 0) {
				test(ui, p, d, k, y);
			} else {
				output(ui, p, l == 1 ? d.outputs : d.otherwise, l == 2, k, y);
			}
		});
	}

	private void test(Ui ui, Protos p, Circuit.Decider d, int k, int y) {
		if (k == d.tests.size()) {
			ui.button(LEFT + 26, y + 4, 90, "Add a condition", "", () -> params(Circuit.Decider.class, v -> {
				Circuit.Test t = new Circuit.Test();
				t.and = true;
				v.tests.add(t);
			}));
			return;
		}

		Circuit.Test t = d.tests.get(k);

		if (k > 0) {
			ui.button(LEFT, y + 4, 24, t.and ? "and" : "or", "Join condition " + (k + 1), () -> params(Circuit.Decider.class, v -> v.tests.get(k).and = !v.tests.get(k).and));
		}

		Conditions.condition(ui, p, LEFT + 28, y, "Condition " + (k + 1), t.when, true, how -> params(Circuit.Decider.class, v -> how.accept(v.tests.get(k).when)));
		ui.button(LEFT + 192, y + 4, 14, "x", "Remove condition " + (k + 1), () -> params(Circuit.Decider.class, v -> v.tests.remove(k)));
	}

	private void output(Ui ui, Protos p, List<Circuit.Output> list, boolean otherwise, int k, int y) {
		Consumer<Consumer<List<Circuit.Output>>> change = how -> params(Circuit.Decider.class, v -> how.accept(otherwise ? v.otherwise : v.outputs));
		String name = (otherwise ? "Else " : "Output ") + (k + 1);

		if (k == list.size()) {
			ui.button(LEFT + 26, y + 4, 90, otherwise ? "Add one here" : "Add an output", "", () -> change.accept(v -> v.add(new Circuit.Output())));
			return;
		}

		Circuit.Output o = list.get(k);
		Conditions.signal(ui, p, LEFT + 28, y, name, o.signal, true, s -> change.accept(v -> v.get(k).signal = s));
		ui.button(LEFT + 50, y + 4, 58, o.copy ? "its value" : "a number", name + ": what value", () -> change.accept(v -> v.get(k).copy = !v.get(k).copy));

		if (o.copy) {
			Conditions.nets(ui, LEFT + 112, y, name, o.nets, n -> change.accept(v -> v.get(k).nets = n));
		} else {
			ui.number(name + " number", LEFT + 112, y + 4, 60, o.constant, Integer.MIN_VALUE, Integer.MAX_VALUE, "", n -> change.accept(v -> v.get(k).constant = (int) n));
		}

		ui.button(LEFT + 192, y + 4, 14, "x", "Remove " + name.toLowerCase(java.util.Locale.ROOT), () -> change.accept(v -> v.remove(k)));
	}

	private void selector(Ui ui, Protos p, Circuit.Selector s) {
		Consumer<Consumer<Circuit.Selector>> change = how -> params(Circuit.Selector.class, how);
		ui.choice(LEFT, TOP, 110, Circuit.Selector.MODES, s.mode, "What it does", m -> change.accept(v -> v.mode = m));
		int y = TOP + 22;

		switch (s.mode) {
		case Circuit.Selector.PICK -> {
			ui.button(LEFT, y, 90, s.high ? "Largest first" : "Smallest first", "Order of the ranks", () -> change.accept(v -> v.high = !v.high));
			ui.text(LEFT, y + 25, "Rank, from 0", Style.DIM);
			ui.choice(LEFT + 70, y + 23, 22, Circuit.CMP, s.cmp, "Rank comparison", c -> change.accept(v -> v.cmp = c));
			Conditions.operand(ui, p, LEFT + 98, y + 20, "Rank", s.index, true, false, how -> change.accept(v -> how.accept(v.index)));
		}
		case Circuit.Selector.COUNT -> {
			ui.text(LEFT, y + 5, "Puts the number out as", Style.DIM);
			Conditions.signal(ui, p, LEFT + 122, y, "Count", s.signals[0], false, id -> change.accept(v -> v.signals[0] = id));
		}
		case Circuit.Selector.RANDOM -> {
			ui.text(LEFT, y + 2, "Draws again every", Style.DIM);
			ui.number("Interval", LEFT + 100, y, 50, Integer.toUnsignedLong(s.interval), 1, Integer.MAX_VALUE, "60 ticks are a second", n -> change.accept(v -> v.interval = (int) n));
			ui.text(LEFT + 154, y + 2, "ticks", Style.DIM);
		}
		case Circuit.Selector.STACK_SIZE -> ui.text(LEFT, y, "Every item as the size of its stack", Style.DIM);
		case Circuit.Selector.ROCKET_CAPACITY -> ui.text(LEFT, y, "Every item as what a rocket lifts of it", Style.DIM);
		case Circuit.Selector.QUALITY_FILTER -> {
			ui.text(LEFT, y + 2, "Lets through quality", Style.DIM);
			ui.choice(LEFT + 106, y, 22, Circuit.CMP, s.cmp, "Quality comparison", c -> change.accept(v -> v.cmp = c));
			quality(ui, p, LEFT + 132, y, s.quality, q -> change.accept(v -> v.quality = q));
		}
		case Circuit.Selector.QUALITY_SET -> {
			ui.text(LEFT, y + 5, "Signal", Style.DIM);
			Conditions.signal(ui, p, LEFT + 40, y, "Signal", s.signals[0], true, id -> change.accept(v -> v.signals[0] = id));
			ui.button(LEFT, y + 26, 100, s.qualityFromSignal ? "Quality of signal" : "To quality", "Where the quality comes from",
					() -> change.accept(v -> v.qualityFromSignal = !v.qualityFromSignal));
			int ranks = p.qualities.size();

			if (s.qualityFromSignal) {
				Conditions.signal(ui, p, LEFT + 106, y + 23, "Quality source", s.qualityBase * ranks, false, id -> change.accept(v -> v.qualityBase = Math.max(0, id) / ranks));
			} else {
				quality(ui, p, LEFT + 106, y + 26, s.quality, q -> change.accept(v -> v.quality = q));
			}
		}
		case Circuit.Selector.QUALITY_BEST -> ui.button(LEFT, y, 110, s.high ? "Highest quality" : "Lowest quality", "Which of each kind to keep",
				() -> change.accept(v -> v.high = !v.high));
		default -> {
			String[] names = {"Ticks run", "Time of day", "Length of a day"};

			for (int i = 0; i < 3; i++) {
				int k = i;
				ui.text(LEFT, y + 5 + i * 21, names[i], Style.DIM);
				Conditions.signal(ui, p, LEFT + 100, y + i * 21, names[i], s.signals[i], false, id -> change.accept(v -> v.signals[k] = id));
			}
		}
		}
	}

	private static void quality(Ui ui, Protos p, int x, int y, int now, java.util.function.IntConsumer set) {
		List<String> names = new ArrayList<>(p.qualities.stream().map(q -> dev.throughput.Names.of(dev.throughput.Names.Kind.QUALITY, q.name()).getString()).toList());
		names.add("Any");
		ui.choice(x, y, 74, names, now == 255 ? names.size() - 1 : now, "Quality", q -> set.accept(q == names.size() - 1 ? 255 : q));
	}

	// ---- the rest ----

	/** What the wires of a lamp mean lives with its circuit settings. */
	private void lamp(Ui ui, Protos p, EntityDetail d, Part.Device k, Circuit.Lamp l) {
		int y = TOP;
		ui.paint(LEFT, y, (g, px, py, hot) -> {
			Style.well(g, px, py, 28, 28);
			g.fill(px + 2, py + 2, px + 26, py + 26, k.light() < 0 ? 0xFF1A1B1B : 0xFF000000 | k.light());
		});
		ui.text(LEFT + 34, y + 4, k.light() < 0 ? "Dark" : "Lit", k.light() < 0 ? Style.DIM : Style.AMBER);
		ui.text(LEFT + 34, y + 15, energy(d), Style.DIM);
		ui.toggle(LEFT, y + 38, 160, "Lit by day too", l.alwaysOn, "", () -> device(Circuit.Lamp.class, v -> v.alwaysOn = !v.alwaysOn));
		ui.text(LEFT, y + 56, "Its own colour", Style.DIM);
		ui.field("Colour", LEFT + 84, y + 54, 54, String.format(java.util.Locale.ROOT, "%06x", l.colour & 0xFFFFFF), 7, "Red, green and blue in hex", s -> {
			try {
				int rgb = Integer.parseInt(s.strip().replace("#", ""), 16) & 0xFFFFFF;
				device(Circuit.Lamp.class, v -> v.colour = rgb);
			} catch (NumberFormatException e) {
				// Not a colour: it stays as it was.
			}
		});
		ui.toggle(LEFT, y + 74, 160, "Coloured by its wires", l.coloured, "", () -> device(Circuit.Lamp.class, v -> v.coloured = !v.coloured));
		Part.Control c = d.part(Part.CONTROL);

		if (l.coloured) {
			ui.choice(LEFT + 10, y + 88, 120, Circuit.Lamp.MODES, l.mode, "How signals make a colour", m -> device(Circuit.Lamp.class, v -> v.mode = m));

			for (int i = 0; c != null && i < 4; i++) {
				if (l.mode == 1 && i < 3 || l.mode == 2 && i == 3) {
					int at = i;
					Conditions.signal(ui, p, LEFT + 10 + i % 3 * 22, y + 104, List.of("Red", "Green", "Blue", "Colour").get(i), c.settings().signals[i], false,
							id -> change(Part.CONTROL, v -> Action.setControl(this.menu.entity, v.settings()), v -> v.settings().signals[at] = id));
				}
			}
		}
	}

	private void power(Ui ui, Part.Device k, Circuit.Switch s) {
		ui.text(LEFT, TOP + 2, k.on() ? "Closed: power flows" : "Open: the two sides are apart", k.on() ? Style.GREEN : Style.AMBER);
		ui.toggle(LEFT, TOP + 20, 160, "Handle set to closed", s.closed, "Counts while no wire controls it", () -> device(Circuit.Switch.class, v -> v.closed = !v.closed));
		ui.text(LEFT, TOP + 34, "While a condition holds it, the handle has no say.", Style.DIM);
	}

	private void speaker(Ui ui, Protos p, Part.Device k, Circuit.Speaker s) {
		Consumer<Consumer<Circuit.Speaker>> change = how -> device(Circuit.Speaker.class, how);
		ui.text(LEFT, TOP + 2, k.on() ? "Playing" : "Silent", k.on() ? Style.GREEN : Style.DIM);
		ui.text(LEFT, TOP + 20, "Volume", Style.DIM);
		ui.number("Volume", LEFT + 60, TOP + 18, 40, s.volume / 100, 0, 100, "Percent", n -> change.accept(v -> v.volume = (int) n * 100));
		ui.text(LEFT + 108, TOP + 20, "or from", Style.DIM);
		Conditions.signal(ui, p, LEFT + 146, TOP + 15, "Volume signal", s.volumeFrom, false, id -> change.accept(v -> v.volumeFrom = id));
		ui.text(LEFT, TOP + 38, "Heard", Style.DIM);
		ui.choice(LEFT + 60, TOP + 36, 80, Circuit.Speaker.REACH, s.reach, "How far it is heard", r -> change.accept(v -> v.reach = r));
		ui.toggle(LEFT, TOP + 56, 106, "Several at once", s.polyphony, "", () -> change.accept(v -> v.polyphony = !v.polyphony));
		ui.toggle(LEFT + 108, TOP + 56, 106, "Signal is the note", s.pitched, "", () -> change.accept(v -> v.pitched = !v.pitched));
		ui.toggle(LEFT, TOP + 70, 106, "Show an alert", s.alert, "", () -> change.accept(v -> v.alert = !v.alert));
		ui.toggle(LEFT + 108, TOP + 70, 106, "On the map too", s.onMap, "", () -> change.accept(v -> v.onMap = !v.onMap));
		Conditions.signal(ui, p, LEFT, TOP + 86, "Alert icon", s.icon, false, id -> change.accept(v -> v.icon = id));
		ui.field("Alert text", LEFT + 22, TOP + 89, INNER - 22, s.text, 200, "What the alert says", t -> change.accept(v -> v.text = t));
	}

	private void panel(Ui ui, Protos p, Circuit.Panel s) {
		Consumer<Consumer<Circuit.Panel>> change = how -> device(Circuit.Panel.class, how);
		ui.toggle(LEFT, TOP, 106, "Text always shown", s.alwaysShow, "", () -> change.accept(v -> v.alwaysShow = !v.alwaysShow));
		ui.toggle(LEFT + 108, TOP, 106, "On the map too", s.onMap, "", () -> change.accept(v -> v.onMap = !v.onMap));
		int top = TOP + 16;
		ui.rows("panel", LEFT, top, INNER, FULL_BOTTOM - top, 42, s.messages.size() + 1, (i, y) -> {
			if (i == s.messages.size()) {
				ui.button(LEFT, y + 4, 90, "Add a message", "", () -> change.accept(v -> v.messages.add(new Circuit.Message())));
				return;
			}

			Circuit.Message m = s.messages.get(i);
			String name = "Message " + (i + 1);
			ui.text(LEFT, y + 5, "If", Style.DIM);
			Conditions.condition(ui, p, LEFT + 28, y, name, m.when, true, how -> change.accept(v -> how.accept(v.messages.get(i).when)));
			ui.button(LEFT + 192, y + 4, 14, "x", "Remove message " + (i + 1), () -> change.accept(v -> v.messages.remove((int) i)));
			Conditions.signal(ui, p, LEFT + 28, y + 20, name + " icon", m.icon, false, id -> change.accept(v -> v.messages.get(i).icon = id));
			ui.field(name + " text", LEFT + 50, y + 23, 140, m.text, 200, "What it says", t -> change.accept(v -> v.messages.get(i).text = t));
		});
	}
}
