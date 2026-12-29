package dev.throughput.client.screen;

import static dev.throughput.client.screen.SimScreen.WIDE;
import static dev.throughput.client.screen.SimScreen.WIDE_HIGH;

import dev.throughput.nat.Protos;
import dev.throughput.nat.Schedule;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.IntConsumer;

/** Where a train or a platform goes, stop by stop, what it waits for at each, and when it goes elsewhere instead. */
abstract class OrdersPage {
	/** The schedule with its current stop, which moves when stops do. */
	static final class Orders {
		final Schedule schedule;
		int current;

		Orders(Schedule schedule, int current) {
			this.schedule = schedule;
			this.current = current;
		}
	}

	abstract Schedule now();

	abstract int current();

	abstract void change(Consumer<Orders> how);

	abstract void go(int stop);

	abstract String title(Protos p, Schedule.Stop s);

	/** Offers all it can go to. */
	abstract Picker choose(Protos p, Consumer<Schedule.Stop> then);

	abstract boolean knows(Schedule.Kind kind);

	/** The interrupt that is shown, or -1. It may not be there yet, or not any more. */
	private int shown = -1;

	/** The stops of the schedule, or of one of its interrupts. */
	private static List<Schedule.Stop> stops(Schedule s, int part) {
		return part < 0 ? s.stops : s.interrupts.get(part).targets;
	}

	/** What is waited for at a stop; at -1 what the interrupt itself waits for. */
	private static List<Schedule.Wait> waits(Schedule s, int part, int stop) {
		return stop < 0 ? s.interrupts.get(part).when : stops(s, part).get(stop).wait;
	}

	private void wait(int part, int stop, int at, Consumer<Schedule.Wait> how) {
		change(o -> how.accept(waits(o.schedule, part, stop).get(at)));
	}

	/** @param first and {@code second} where it is and goes, {@code mode} the button that stops it or lets it go */
	void build(Ui ui, Protos p, String first, String second, String mode, String tip, Runnable switched) {
		Schedule s = now();

		if (this.shown >= 0 && this.shown < s.interrupts.size()) {
			interrupt(ui, p, s, this.shown);
			return;
		}

		ui.fit(0, 0, 136, first, Grey.TEXT);
		ui.fit(0, 11, 136, second, Grey.DIM);
		ui.button(WIDE - 74, 0, 74, mode, tip, switched);
		ui.line(0, 23, WIDE);
		int current = current();
		List<IntConsumer> lines = new ArrayList<>();

		if (s.stops.isEmpty()) {
			lines.add(y -> ui.text(0, y + 4, "It has nowhere to go", Grey.DIM));
		}

		stops(lines, ui, p, s, -1, current);

		if (!s.interrupts.isEmpty()) {
			lines.add(y -> ui.text(0, y + 8, "Interrupts", Grey.DIM));
		}

		for (int i = 0; i < s.interrupts.size(); i++) {
			int at = i;
			lines.add(y -> interrupts(ui, s, at, y));
		}

		rows(ui, "schedule", lines);
		int foot = WIDE_HIGH - 14;
		ui.button(0, foot, 60, "Add a stop", "At the end of the schedule",
				() -> ui.open(choose(p, to -> change(o -> o.schedule.stops.add(to)))));
		ui.button(63, foot, 84, "Temporary stop", "Go there next, once",
				() -> ui.open(choose(p, once -> change(o -> {
					once.temporary = true;
					Schedule.Wait w = new Schedule.Wait(false, Schedule.Kind.INACTIVITY);
					w.amount = 5 * 60;
					once.wait.add(w);
					o.current = Math.min(o.current, o.schedule.stops.size());
					o.schedule.stops.add(o.current, once);
				}))));
		ui.button(150, foot, WIDE - 150, "Interrupt", "Go elsewhere when something happens, such as little fuel", () -> {
			List<String> names = s.interrupts.stream().map(i -> i.name).toList();
			int n = 1;

			while (names.contains("Interrupt " + n)) {
				n++;
			}

			String name = "Interrupt " + n;
			change(o -> o.schedule.interrupts.add(new Schedule.Interrupt(name)));
			this.shown = s.interrupts.size();
		});
	}

	private static void rows(Ui ui, String id, List<IntConsumer> lines) {
		ui.rows(id, 0, 27, WIDE, WIDE_HIGH - 14 - 27 - 2, 20, lines.size(), (i, y) -> lines.get(i).accept(y));
	}

	private void stops(List<IntConsumer> lines, Ui ui, Protos p, Schedule s, int part, int current) {
		for (int i = 0; i < stops(s, part).size(); i++) {
			int at = i;
			lines.add(y -> stop(ui, p, s, part, current, at, y));
			waits(lines, ui, p, s, part, at);
		}
	}

	/** The conditions, and a place to add one. */
	private void waits(List<IntConsumer> lines, Ui ui, Protos p, Schedule s, int part, int stop) {
		for (int i = 0; i <= waits(s, part, stop).size(); i++) {
			int at = i;
			lines.add(y -> waiting(ui, p, s, part, stop, at, y));
		}
	}

	/** One of the interrupts below the schedule. The first whose conditions hold is taken. */
	private void interrupts(Ui ui, Schedule s, int i, int y) {
		Schedule.Interrupt in = s.interrupts.get(i);
		boolean idle = in.when.isEmpty() || in.targets.isEmpty();
		ui.button(16, y + 4, 132, in.name, idle ? "Not finished: it never begins" : "Click to change it", () -> this.shown = i);

		if (i > 0) {
			ui.button(150, y + 4, 16, "\u2191", "Before the others: interrupt " + (i + 1), () -> change(o -> o.schedule.interrupts.add(i - 1, o.schedule.interrupts.remove(i))));
		}

		if (i < s.interrupts.size() - 1) {
			ui.button(168, y + 4, 16, "\u2193", "After the next: interrupt " + (i + 1), () -> change(o -> o.schedule.interrupts.add(i + 1, o.schedule.interrupts.remove(i))));
		}

		ui.remove(192, y + 4, "Remove interrupt " + (i + 1), () -> change(o -> o.schedule.interrupts.remove(i)));
	}

	private void interrupt(Ui ui, Protos p, Schedule s, int part) {
		Schedule.Interrupt in = s.interrupts.get(part);
		ui.button(0, 0, 40, "Back", "To the schedule", () -> this.shown = -1);
		ui.field("Interrupt name", 44, 0, WIDE - 44, in.name, 100, "What this interrupt is called", v -> {
			if (!v.isBlank()) {
				change(o -> o.schedule.interrupts.get(part).name = v.strip());
			}
		});
		ui.line(0, 23, WIDE);
		List<IntConsumer> lines = new ArrayList<>();
		lines.add(y -> {
			ui.text(0, y + 6, "When", Grey.TEXT);

			if (in.when.isEmpty()) {
				ui.fit(40, y + 6, WIDE - 40, "not said yet, so it never begins", Grey.AMBER);
			}
		});
		waits(lines, ui, p, s, part, -1);
		lines.add(y -> {
			ui.text(0, y + 6, "Go to", Grey.TEXT);

			if (in.targets.isEmpty()) {
				ui.fit(40, y + 6, WIDE - 40, "nowhere yet, so it never begins", Grey.AMBER);
			}
		});
		stops(lines, ui, p, s, part, -1);
		rows(ui, "interrupt", lines);
		int foot = WIDE_HIGH - 14;
		ui.button(0, foot, 60, "Add a stop", "At the end of this interrupt",
				() -> ui.open(choose(p, to -> change(o -> o.schedule.interrupts.get(part).targets.add(to)))));
		ui.toggle(66, foot, WIDE - 66, "Even during another", in.insideInterrupt, "It may begin while the stops of another interrupt are visited",
				() -> change(o -> o.schedule.interrupts.get(part).insideInterrupt = !in.insideInterrupt));
	}

	private void stop(Ui ui, Protos p, Schedule all, int part, int current, int i, int y) {
		Schedule.Stop s = stops(all, part).get(i);
		boolean now = i == current;
		int n = stops(all, part).size();

		if (part < 0) {
			ui.add(0, y + 4, 14, 14, "Go to stop " + (i + 1), (g, x, py, hot) -> {
				Grey.button(g, x, py, 14, 14, hot, now);

				for (int k = 0; k < 4; k++) {
					g.fill(x + 5 + k, py + 3 + k, x + 6 + k, py + 11 - k, now ? 0xFFFFFFA0 : 0xFFFFFFFF);
				}
			}, b -> go(i), Ui.tip("Go to stop " + (i + 1) + " now"));
		}

		String name = title(p, s);
		int w = 132;
		String shown = ui.font.width(name) <= w - 6 ? name : ui.font.plainSubstrByWidth(name, w - 14) + "..";
		ui.add(16, y + 4, w, 14, "Stop " + (i + 1), (g, x, py, hot) -> {
			Grey.button(g, x, py, w, 14, hot, false);
			g.text(ui.font, shown, x + 4, py + 3, now ? 0xFFFFFFA0 : 0xFFFFFFFF, true);
		}, b -> ui.open(choose(p, to -> change(o -> {
			Schedule.Stop old = stops(o.schedule, part).get(i);
			old.station = to.station;
			old.rail = to.rail;
			old.place = to.place;
		}))), Ui.tip(name, s.byInterrupt ? "Put in by an interrupt: dropped once visited" : s.temporary ? "Temporary: dropped once visited" : "Click for another stop"));

		if (s.temporary) {
			ui.paint(16 + w - 10, y + 7, 7, (g, x, py, hot) -> Grey.dot(g, x, py, 0xFF3F8FD0));
		}

		if (i > 0) {
			ui.button(150, y + 4, 16, "\u2191", "Earlier: stop " + (i + 1), () -> change(o -> move(o, part, i, i - 1)));
		}

		if (i < n - 1) {
			ui.button(168, y + 4, 16, "\u2193", "Later: stop " + (i + 1), () -> change(o -> move(o, part, i, i + 1)));
		}

		ui.remove(192, y + 4, "Remove stop " + (i + 1), () -> change(o -> {
			if (part < 0) {
				o.current = o.schedule.remove(i, o.current);
			} else {
				stops(o.schedule, part).remove(i);
			}
		}));
	}

	private static void move(Orders o, int part, int from, int to) {
		if (part < 0) {
			o.current = o.schedule.move(from, to, o.current);
		} else {
			List<Schedule.Stop> stops = stops(o.schedule, part);
			stops.add(to, stops.remove(from));
		}
	}

	private Picker kinds(String title, Consumer<Schedule.Kind> then) {
		List<Schedule.Kind> kinds = Arrays.stream(Schedule.Kind.values()).filter(this::knows).toList();
		List<String> names = kinds.stream().map(k -> k.text).toList();
		return Picker.name(title, names, null, n -> then.accept(kinds.get(names.indexOf(n))));
	}

	/** A condition with something sensible to start from. */
	private static void set(Schedule.Wait w, Schedule.Kind kind, Protos p, Schedule.Stop here) {
		w.kind = kind;
		w.quality = p.baseQuality;
		w.what = 0;
		w.cmp = 3;
		w.count = 0;
		w.amount = kind.shape == Schedule.Shape.TICKS ? (kind == Schedule.Kind.TIME ? 30 : 5) * 60 : 1;
		w.station = here.station;
		// Only what is left aboard can be from "here".
		w.place = kind == Schedule.Kind.IMPORT_ZERO ? here.place : Math.max(0, here.place);
	}

	private void waiting(Ui ui, Protos p, Schedule all, int part, int stop, int k, int y) {
		int x = 15;
		List<Schedule.Wait> list = waits(all, part, stop);
		Schedule.Stop s = stop >= 0 ? stops(all, part).get(stop) : all.stops.isEmpty() ? new Schedule.Stop("") : all.stops.getFirst();
		String title = stop < 0 ? "Begin when" : "Leave when";

		if (k == list.size()) {
			ui.button(x, y + 4, 90, k > 0 ? "And also" : stop < 0 ? "Say when" : "Leaves at once", stop < 0 ? "What has to happen" : "Wait for something at stop " + (stop + 1),
					() -> ui.open(kinds(title, kind -> change(o -> {
						Schedule.Wait w = new Schedule.Wait(false, kind);
						set(w, kind, p, s);
						waits(o.schedule, part, stop).add(w);
					}))));
			return;
		}

		Schedule.Wait w = list.get(k);
		String tag = stop < 0 ? "When " + (k + 1) : "Wait " + (stop + 1) + "." + (k + 1);

		if (k > 0) {
			ui.button(x, y + 4, 22, w.or ? "or" : "and", tag + ": " + (w.or ? "or starts a new group" : "and joins it to the one before"),
					() -> wait(part, stop, k, v -> v.or = !v.or));
		}

		x += 25;
		int end = 188;
		int kind = switch (w.kind.shape) {
		case NOTHING -> end - x;
		case CIRCUIT -> 16;
		case THING, ITEM, FLUID -> 62;
		default -> 84;
		};
		ui.add(x, y + 4, kind, 14, tag + " kind", (g, px, py, hot) -> {
			Grey.button(g, px, py, kind, 14, hot, false);
			String text = w.kind.shape == Schedule.Shape.CIRCUIT ? "~" : w.kind.text;
			g.text(ui.font, ui.cut(text, kind - 6), px + 4, py + 3, 0xFFFFFFFF, true);
		}, b -> ui.open(kinds(title, v -> wait(part, stop, k, o -> set(o, v, p, s)))), Ui.tip(w.kind.text, "Click for another condition"));
		x += kind + 3;

		switch (w.kind.shape) {
		case NOTHING -> {
		}
		case TICKS -> {
			ui.field(tag + " seconds", x, y + 4, 40, Facts.seconds(w.amount), 8, "Seconds", v -> {
				try {
					int ticks = (int) Math.clamp(Math.round(Double.parseDouble(v.strip()) * 60), 0, Integer.MAX_VALUE);
					wait(part, stop, k, o -> o.amount = ticks);
				} catch (NumberFormatException e) {
					// Not a time: it stays as it was.
				}
			});
			ui.text(x + 43, y + 6, "s", Grey.DIM);
		}
		case AMOUNT -> ui.number(tag + " amount", x, y + 4, 40, w.amount, 0, Integer.MAX_VALUE, "", v -> wait(part, stop, k, o -> o.amount = (int) v));
		case STATION -> ui.button(x, y + 4, end - x, w.station, tag + " stop", () -> ui.open(choose(p, v -> wait(part, stop, k, o -> o.station = v.station))));
		case PLACE -> ui.button(x, y + 4, end - x, w.place < 0 ? "Here" : Icons.place(p, w.place), tag + " place",
				() -> ui.open(Picker.place(p, w.kind == Schedule.Kind.IMPORT_ZERO ? "Here" : null, v -> wait(part, stop, k, o -> o.place = v))));
		case THING, ITEM, FLUID -> {
			boolean item = w.kind.shape != Schedule.Shape.FLUID;
			ui.icon(x, y + 1, item ? Icons.item(p, w.what, w.quality) : Icons.fluid(p, w.what), null,
					Ui.tip(tag + ": " + (item ? Icons.itemName(p, w.what, w.quality) : Icons.fluidName(p, w.what)), "Click to choose"),
					b -> ui.open(item ? Picker.item(p, null, (id, q) -> wait(part, stop, k, o -> {
						o.what = id;
						o.quality = q;
					})) : Picker.fluid(p, null, id -> wait(part, stop, k, o -> o.what = id))));

			if (w.kind.shape == Schedule.Shape.THING) {
				break;
			}

			ui.choice(x + 21, y + 4, 18, Schedule.CMP, w.cmp, tag + " comparison", v -> wait(part, stop, k, o -> o.cmp = v));
			ui.number(tag + " count", x + 42, y + 4, end - x - 42, w.count, Integer.MIN_VALUE, Integer.MAX_VALUE, "", v -> wait(part, stop, k, o -> o.count = (int) v));
		}
		case CIRCUIT -> Conditions.condition(ui, p, x, y, tag, w.when, false, how -> wait(part, stop, k, o -> how.accept(o.when)));
		}

		ui.remove(192, y + 4, "Remove " + tag, () -> change(o -> {
			List<Schedule.Wait> now = waits(o.schedule, part, stop);
			now.remove(k);

			// The first condition joins nothing.
			if (!now.isEmpty()) {
				now.getFirst().or = false;
			}
		}));
	}
}
