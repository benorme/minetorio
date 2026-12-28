package dev.throughput.client.screen;

import dev.throughput.nat.Circuit;
import dev.throughput.nat.Protos;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import java.util.function.IntConsumer;

/** Editors for signals and conditions, the same wherever they appear. */
final class Conditions {
	/** Applies a change to the setting on show, whenever its turn comes. */
	interface Change<T> {
		void by(Consumer<T> how);
	}

	/** Width of a whole condition, and of an operand that may be a number. */
	static final int WIDTH = 128;
	static final int OPERAND = 66;

	private Conditions() {
	}

	/** Short enough for a slot. */
	static String brief(int v) {
		long n = Math.abs((long) v);
		String s = n < 10_000 ? Long.toString(n) : n < 1_000_000 ? n / 1000 + "k" : n < 1_000_000_000 ? n / 1_000_000 + "M" : n / 1_000_000_000 + "G";
		return v < 0 ? "-" + s : s;
	}

	static void signal(Ui ui, Protos p, int x, int y, String name, int signal, boolean special, IntConsumer set) {
		ui.icon(x, y, signal == Circuit.NO_SIGNAL ? Icons.ADD : Icons.signal(p, signal), null, Ui.tip(name + ": " + Icons.signalName(p, signal), "Click to choose"),
				b -> {
					if (b == 1) {
						set.accept(Circuit.NO_SIGNAL);
					} else {
						ui.open(Picker.signal(p, special, set));
					}
				});
	}

	/** Two small lamps for the wires that count. */
	static void nets(Ui ui, int x, int y, String name, int nets, IntConsumer set) {
		for (int bit : new int[] {Circuit.RED, Circuit.GREEN}) {
			boolean on = (nets & bit) != 0;
			int color = bit == Circuit.RED ? on ? 0xFFD03A30 : 0xFF3A1614 : on ? 0xFF6FB040 : 0xFF1E2C14;
			String wire = bit == Circuit.RED ? "red" : "green";
			ui.add(x, y + (bit == Circuit.RED ? 0 : 9), 9, 9, wire + " wire of " + name, (g, px, py, hot) -> {
				Style.lamp(g, px + 1, py + 1, color);

				if (hot) {
					g.outline(px, py, 8, 8, Style.AMBER);
				}
			}, b -> set.accept(nets ^ bit), Ui.tip((on ? "Reads" : "Ignores") + " the " + wire + " wire"));
		}
	}

	static void operand(Ui ui, Protos p, int x, int y, String name, Circuit.Operand o, boolean number, boolean special, Change<Circuit.Operand> change) {
		IntConsumer pick = s -> change.by(v -> v.signal = s);
		boolean constant = o.signal == Circuit.NO_SIGNAL && number;
		ui.icon(x, y, constant ? Icons.NUMBER : o.signal == Circuit.NO_SIGNAL ? Icons.ADD : Icons.signal(p, o.signal), null,
				Ui.tip(name + ": " + (constant ? "the number " + o.constant : Icons.signalName(p, o.signal)), "Click to choose"), b -> {
					if (b == 1) {
						pick.accept(Circuit.NO_SIGNAL);
					} else {
						ui.open(number ? Picker.operand(p, special, pick, v -> change.by(k -> {
							k.signal = Circuit.NO_SIGNAL;
							k.constant = (int) v;
						})) : Picker.signal(p, special, pick));
					}
				});

		if (constant) {
			ui.number(name + " number", x + 20, y + 3, OPERAND - 20, o.constant, Integer.MIN_VALUE, Integer.MAX_VALUE, "", v -> change.by(k -> k.constant = (int) v));
		} else {
			nets(ui, x + 20, y, name, o.nets, n -> change.by(k -> k.nets = n));
		}
	}

	/** {@code names} is what tests and tooltips call it. */
	static void condition(Ui ui, Protos p, int x, int y, String name, Circuit.Condition c, boolean special, Change<Circuit.Condition> change) {
		operand(ui, p, x, y, name + " first", c.first, false, special, how -> change.by(k -> how.accept(k.first)));
		ui.choice(x + 32, y + 3, 22, Circuit.CMP, c.cmp, name + " comparison", v -> change.by(k -> k.cmp = v));
		operand(ui, p, x + 58, y, name + " second", c.second, true, false, how -> change.by(k -> how.accept(k.second)));
	}

	/** Signals with their values, a row of eleven from {@code from}. */
	static void values(Ui ui, Protos p, int x, int y, List<Circuit.Value> values, int from) {
		for (int i = from; i < Math.min(values.size(), from + 11); i++) {
			Circuit.Value v = values.get(i);
			ui.icon(x + (i - from) * 18, y, Icons.signal(p, v.signal), brief(v.value),
					Ui.tip(Icons.signalName(p, v.signal), String.format(Locale.ROOT, "%,d", v.value)), null);
		}
	}
}
