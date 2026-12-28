package dev.throughput.client.screen;

import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

/** When a machine may work, what it tells its wires, and what is on them. */
final class CircuitPage {
	private static final int X = SimScreen.LEFT;

	/** A bit of {@code Control.reads}, or of {@code sets}; {@code named} if it needs the first signal. */
	private record Option(boolean sets, int bit, String text, boolean named) {
	}

	private final SimScreen screen;

	CircuitPage(SimScreen screen) {
		this.screen = screen;
	}

	/** Only what the core acts on for this class. */
	private static List<Option> options(EntityDetail d) {
		List<Option> out = new ArrayList<>(switch (d.entityClass()) {
		case Layout.CLASS_CHEST -> List.of(new Option(false, Circuit.READ_CONTENTS, "Send contents", false),
				new Option(false, Circuit.READ_EMPTY_SLOTS, "Send empty slots", true));
		case Layout.CLASS_BELT, Layout.CLASS_LOADER -> List.of(new Option(false, Circuit.READ_CONTENTS, "Send items on it", false),
				new Option(false, Circuit.READ_PULSE, "Only as they arrive", false), new Option(false, Circuit.READ_WHOLE_BELT, "Whole belt", false));
		case Layout.CLASS_INSERTER -> List.of(new Option(false, Circuit.READ_CONTENTS, "Send what it holds", false),
				new Option(false, Circuit.READ_PULSE, "Only on pick-up", false), new Option(true, Circuit.SET_FILTERS, "Filters from wires", false),
				new Option(true, Circuit.SET_HAND_SIZE, "Hand size from", true));
		case Layout.CLASS_PIPE -> List.of(new Option(false, Circuit.READ_CONTENTS, "Send contents", false),
				new Option(false, Circuit.READ_TEMPERATURE, "Send temperature", true));
		case Layout.CLASS_SOURCE -> List.of(new Option(false, Circuit.READ_CONTENTS, "Send charge", true));
		default -> List.of();
		});

		if (d.has(Part.LOGISTIC_NETWORK)) {
			out.add(new Option(false, Circuit.READ_NETWORK, "Send network stock", false));
		}

		return out;
	}

	private void change(Consumer<Circuit.Control> how) {
		int entity = this.screen.getMenu().entity;
		this.screen.change(Part.CONTROL, c -> Action.setControl(entity, c.settings()), c -> how.accept(c.settings()));
	}

	void build(Ui ui, EntityDetail d, Protos p) {
		Part.Control control = d.part(Part.CONTROL);
		int y = SimScreen.TOP;

		if (control != null) {
			Circuit.Control c = control.settings();
			ui.toggle(X, y, 120, "Works only while", c.gated, "Hold it unless a condition on its wires is true", () -> change(k -> k.gated = !k.gated));

			if (c.gated) {
				ui.right(X + SimScreen.INNER, y, control.works() ? "True now" : "False now: held", control.works() ? Style.GREEN : Style.AMBER);
				Conditions.condition(ui, p, X, y + 13, "Condition", c.when, true, how -> change(k -> how.accept(k.when)));
				y += 36;
			} else {
				y += 14;
			}

			boolean named = false;
			int at = 0;

			for (Option o : options(d)) {
				boolean on = ((o.sets ? c.sets : c.reads) & o.bit) != 0;
				named |= o.named && on;
				ui.toggle(X + at % 2 * 108, y + at / 2 * 12, 104, o.text, on, "", () -> change(k -> {
					if (o.sets) {
						k.sets ^= o.bit;
					} else {
						k.reads ^= o.bit;
					}
				}));
				at++;
			}

			y += (at + 1) / 2 * 12;

			if (named) {
				ui.text(X, y + 6, "as the signal", Style.DIM);
				Conditions.signal(ui, p, X + 76, y + 1, "Signal", c.signals[0], false, s -> change(k -> k.signals[0] = s));
				y += 21;
			}

			ui.line(X, y + 3, SimScreen.INNER);
			y += 8;
		}

		signals(ui, d, p, y);
	}

	private static void signals(Ui ui, EntityDetail d, Protos p, int y) {
		List<Part.Network> nets = d.part(Part.SIGNALS);

		if (nets == null || nets.isEmpty()) {
			ui.text(X, y, "No red or green wire is attached", Style.DIM);
			return;
		}

		boolean sides = nets.stream().anyMatch(n -> n.side() == 1);

		/** A heading where {@code from} is -1. */
		record Line(Part.Network net, int from) {
		}

		List<Line> lines = new ArrayList<>();

		for (Part.Network n : nets) {
			lines.add(new Line(n, -1));

			for (int i = 0; i < n.values().size(); i += 11) {
				lines.add(new Line(n, i));
			}
		}

		ui.rows("signals", X, y, SimScreen.INNER, SimScreen.FULL_BOTTOM - y, 19, lines.size(), (i, at) -> {
			Part.Network n = lines.get(i).net;

			if (lines.get(i).from >= 0) {
				Conditions.values(ui, p, X, at, n.values(), lines.get(i).from);
				return;
			}

			ui.paint(X, at + 6, (g, px, py, hot) -> Style.lamp(g, px, py, n.colour() == 0 ? 0xFFD03A30 : 0xFF6FB040));
			String side = !sides ? "" : n.side() == 1 ? ", output side" : ", input side";
			ui.text(X + 10, at + 5, (n.colour() == 0 ? "Red" : "Green") + " network " + n.id() + side, Style.TEXT);
			ui.right(X + SimScreen.INNER - 8, at + 5, n.values().isEmpty() ? "no signals" : n.values().size() + " signals", Style.DIM);
		});
	}
}
