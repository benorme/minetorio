package dev.throughput.client.screen;

import static dev.throughput.client.screen.SimScreen.WIDE;
import static dev.throughput.client.screen.SimScreen.WIDE_HIGH;

import dev.throughput.nat.Protos;
import dev.throughput.nat.Schedule;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

/** Where a train or a platform goes, stop by stop, and what it waits for at each. */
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

	private void wait(int stop, int at, Consumer<Schedule.Wait> how) {
		change(o -> how.accept(o.schedule.stops.get(stop).wait.get(at)));
	}

	/** {@code cond} is -1 for the stop itself, and the number of conditions for the place to add one. */
	private record Line(int stop, int cond) {
	}

	/** @param state how it does, {@code next} where it goes, {@code mode} the button that stops it or lets it go */
	void build(Ui ui, Protos p, String state, int color, String next, String mode, String tip, Runnable switched) {
		int y = 0;
		ui.fit(0, y, 136, state, color);
		ui.fit(0, y + 11, 136, next, Grey.DIM);
		ui.button(WIDE - 74, y, 74, mode, tip, switched);
		ui.line(0, y + 23, WIDE);

		Schedule s = now();
		int current = current();
		List<Line> lines = new ArrayList<>();

		for (int i = 0; i < s.stops.size(); i++) {
			for (int k = -1; k <= s.stops.get(i).wait.size(); k++) {
				lines.add(new Line(i, k));
			}
		}

		int top = y + 27;
		int foot = WIDE_HIGH - 14;

		if (lines.isEmpty()) {
			ui.text(0, top + 4, "It has nowhere to go", Grey.DIM);
		}

		ui.rows("schedule", 0, top, WIDE, foot - top - 2, 20, lines.size(), (i, at) -> {
			Line l = lines.get(i);

			if (l.cond < 0) {
				stop(ui, p, s, current, l.stop, at);
			} else {
				waiting(ui, p, s.stops.get(l.stop), l.stop, l.cond, at);
			}
		});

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

		if (!s.interrupts.isEmpty()) {
			ui.fit(152, foot + 2, WIDE - 152, s.interrupts.size() + (s.interrupts.size() == 1 ? " interrupt" : " interrupts"), Grey.DIM);
		}
	}

	private void stop(Ui ui, Protos p, Schedule all, int current, int i, int y) {
		Schedule.Stop s = all.stops.get(i);
		boolean now = i == current;
		int n = all.stops.size();
		ui.add(0, y + 4, 14, 14, "Go to stop " + (i + 1), (g, x, py, hot) -> {
			Grey.button(g, x, py, 14, 14, hot, now);

			for (int k = 0; k < 4; k++) {
				g.fill(x + 5 + k, py + 3 + k, x + 6 + k, py + 11 - k, now ? 0xFFFFFFA0 : 0xFFFFFFFF);
			}
		}, b -> go(i), Ui.tip("Go to stop " + (i + 1) + " now"));
		String name = title(p, s);
		int w = 132;
		String shown = ui.font.width(name) <= w - 6 ? name : ui.font.plainSubstrByWidth(name, w - 14) + "..";
		ui.add(16, y + 4, w, 14, "Stop " + (i + 1), (g, x, py, hot) -> {
			Grey.button(g, x, py, w, 14, hot, false);
			g.text(ui.font, shown, x + 4, py + 3, now ? 0xFFFFFFA0 : 0xFFFFFFFF, true);
		}, b -> ui.open(choose(p, to -> change(o -> {
			Schedule.Stop old = o.schedule.stops.get(i);
			old.station = to.station;
			old.rail = to.rail;
			old.place = to.place;
		}))), Ui.tip(name, s.temporary ? "Temporary: dropped once visited" : "Click for another stop"));

		if (s.temporary) {
			ui.paint(16 + w - 10, y + 7, 7, (g, x, py, hot) -> Grey.dot(g, x, py, 0xFF3F8FD0));
		}

		if (i > 0) {
			ui.button(150, y + 4, 16, "\u2191", "Earlier: stop " + (i + 1), () -> change(o -> o.current = o.schedule.move(i, i - 1, o.current)));
		}

		if (i < n - 1) {
			ui.button(168, y + 4, 16, "\u2193", "Later: stop " + (i + 1), () -> change(o -> o.current = o.schedule.move(i, i + 1, o.current)));
		}

		ui.remove(192, y + 4, "Remove stop " + (i + 1), () -> change(o -> o.current = o.schedule.remove(i, o.current)));
	}

	private Picker kinds(Consumer<Schedule.Kind> then) {
		List<Schedule.Kind> kinds = Arrays.stream(Schedule.Kind.values()).filter(this::knows).toList();
		List<String> names = kinds.stream().map(k -> k.text).toList();
		return Picker.name("Leave when", names, null, n -> then.accept(kinds.get(names.indexOf(n))));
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
		w.place = here.place;
	}

	private void waiting(Ui ui, Protos p, Schedule.Stop s, int stop, int k, int y) {
		int x = 15;

		if (k == s.wait.size()) {
			ui.button(x, y + 4, 76, k == 0 ? "Leaves at once" : "And also", "Wait for something at stop " + (stop + 1),
					() -> ui.open(kinds(kind -> change(o -> {
						Schedule.Wait w = new Schedule.Wait(false, kind);
						set(w, kind, p, s);
						o.schedule.stops.get(stop).wait.add(w);
					}))));
			return;
		}

		Schedule.Wait w = s.wait.get(k);
		String tag = "Wait " + (stop + 1) + "." + (k + 1);

		if (k > 0) {
			ui.button(x, y + 4, 22, w.or ? "or" : "and", tag + ": " + (w.or ? "or starts a new group" : "and joins it to the one before"),
					() -> wait(stop, k, v -> v.or = !v.or));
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
		}, b -> ui.open(kinds(v -> wait(stop, k, o -> set(o, v, p, s)))), Ui.tip(w.kind.text, "Click for another condition"));
		x += kind + 3;

		switch (w.kind.shape) {
		case NOTHING -> {
		}
		case TICKS -> {
			ui.field(tag + " seconds", x, y + 4, 40, Facts.seconds(w.amount), 8, "Seconds", v -> {
				try {
					int ticks = (int) Math.clamp(Math.round(Double.parseDouble(v.strip()) * 60), 0, Integer.MAX_VALUE);
					wait(stop, k, o -> o.amount = ticks);
				} catch (NumberFormatException e) {
					// Not a time: it stays as it was.
				}
			});
			ui.text(x + 43, y + 6, "s", Grey.DIM);
		}
		case AMOUNT -> ui.number(tag + " amount", x, y + 4, 40, w.amount, 0, Integer.MAX_VALUE, "", v -> wait(stop, k, o -> o.amount = (int) v));
		case STATION -> ui.button(x, y + 4, end - x, w.station, tag + " stop", () -> ui.open(choose(p, v -> wait(stop, k, o -> o.station = v.station))));
		case PLACE -> ui.button(x, y + 4, end - x, w.place < 0 ? "Here" : Icons.place(p, w.place), tag + " place",
				() -> ui.open(Picker.place(p, w.kind == Schedule.Kind.IMPORT_ZERO ? "Here" : null, v -> wait(stop, k, o -> o.place = v))));
		case THING, ITEM, FLUID -> {
			boolean item = w.kind.shape != Schedule.Shape.FLUID;
			ui.icon(x, y + 1, item ? Icons.item(p, w.what, w.quality) : Icons.fluid(p, w.what), null,
					Ui.tip(tag + ": " + (item ? Icons.itemName(p, w.what, w.quality) : Icons.fluidName(p, w.what)), "Click to choose"),
					b -> ui.open(item ? Picker.item(p, null, (id, q) -> wait(stop, k, o -> {
						o.what = id;
						o.quality = q;
					})) : Picker.fluid(p, null, id -> wait(stop, k, o -> o.what = id))));

			if (w.kind.shape == Schedule.Shape.THING) {
				break;
			}

			ui.choice(x + 21, y + 4, 18, Schedule.CMP, w.cmp, tag + " comparison", v -> wait(stop, k, o -> o.cmp = v));
			ui.number(tag + " count", x + 42, y + 4, end - x - 42, w.count, Integer.MIN_VALUE, Integer.MAX_VALUE, "", v -> wait(stop, k, o -> o.count = (int) v));
		}
		case CIRCUIT -> Conditions.condition(ui, p, x, y, tag, w.when, false, how -> wait(stop, k, o -> how.accept(o.when)));
		}

		ui.remove(192, y + 4, "Remove " + tag, () -> change(o -> {
			List<Schedule.Wait> list = o.schedule.stops.get(stop).wait;
			list.remove(k);

			// The first condition joins nothing.
			if (!list.isEmpty()) {
				list.getFirst().or = false;
			}
		}));
	}
}
