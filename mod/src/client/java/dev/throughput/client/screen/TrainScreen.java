package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Schedule;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import java.util.function.Function;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import org.jspecify.annotations.Nullable;

/** A carriage: what it carries, and the orders of the train it is in. */
final class TrainScreen extends SimScreen {
	private static final int STRIP = 16;

	TrainScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected List<Page> pages(EntityDetail d, Protos p) {
		List<Page> out = new ArrayList<>();
		out.add(new Page("Carriage", false, this::main));

		if (d.has(Part.TRAIN)) {
			out.add(new Page("Schedule", true, this::schedule));
		}

		return out;
	}

	// ---- the carriage ----

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Train t = d.part(Part.TRAIN);
		Part.Carriage c = d.part(Part.CARRIAGE);
		int y = TOP;

		if (t != null) {
			carriages(ui, t);
			y += STRIP;
		}

		EntityDetail.Inventory cargo = d.inventory(Layout.ROLE_MAIN);

		if (cargo != null) {
			ui.right(LEFT + INNER, 8, cargo.slots().stream().filter(s -> s.count() > 0).count() + " / " + cargo.slots().size() + " slots", Style.DIM);
			ChestScreen.storage(this, ui, cargo, y, 3);
		} else if (c != null && c.kind() == Part.Carriage.FLUID) {
			FluidScreen.gauge(ui, p, LEFT, y + 4, INNER, c.fluid(), c.amount(), c.capacity(), "");
		} else {
			int x = LEFT;

			for (int role : new int[] {Layout.ROLE_FUEL, Layout.ROLE_BURNT}) {
				EntityDetail.Inventory inv = d.inventory(role);

				if (inv != null) {
					ui.text(x, y + 2, roleName(role), Style.DIM);
					grid(inv, x, y + 12, 6, 0, 1);
					x += inv.slots().size() * 18 + 10;
				}
			}

			if (c != null) {
				ui.fact(LEFT, y + 38, INNER, "Burning", c.burning() < 0 ? "nothing" : Icons.itemName(p, c.burning(), p.baseQuality) + ", " + Facts.scaled(c.heat() / 1e6, "J") + " left");
			}

			if (t != null) {
				ui.fact(LEFT, y + 50, INNER, "Train", state(t));
				ui.fact(LEFT, y + 62, INNER, "Next stop", next(t));
				ui.fact(LEFT, y + 74, INNER, "Speed", speed(t));
			}
		}
	}

	/** One button a carriage, engines darker, leading to its screen. */
	private void carriages(Ui ui, Part.Train t) {
		int n = t.cars().size();
		int w = Math.clamp((INNER - 44) / Math.max(1, n), 4, 24);
		SimClient sim = ThroughputClient.sim();
		ui.text(LEFT, TOP + 1, "Carriages", Style.DIM);

		for (int i = 0; i < n && (i + 1) * w <= INNER - 50; i++) {
			int car = t.cars().get(i);
			boolean here = car == this.menu.entity;
			EntityDetail o = sim == null ? null : sim.detail(car);
			Protos.EntityProto proto = o == null ? null : protos().entity(o.entity().proto());
			String name = proto == null ? "Carriage" : dev.throughput.Names.of(dev.throughput.Names.Kind.ENTITY, proto.name()).getString();
			int number = i + 1;
			ui.add(LEFT + 50 + i * w, TOP - 1, w - 1, 12, "carriage " + number, (g, x, y, hot) -> {
				Style.plate(g, x, y, w - 1, 12);

				if (w > 12) {
					g.centeredText(ui.font, number + "", x + (w - 1) / 2, y + 2, here ? Style.AMBER : hot ? Style.TEXT : Style.DIM);
				} else if (here || hot) {
					g.fill(x + 2, y + 2, x + w - 3, y + 10, here ? Style.AMBER : Style.DIM);
				}
			}, b -> visit(car), far(o, proto) ? Ui.tip(number + ": " + name, "Too far away to open") : Ui.tip(number + ": " + name));
		}
	}

	/** Whether the server would refuse it; see {@code SimHost.mayTouch}. */
	private boolean far(@Nullable EntityDetail car, Protos.@Nullable EntityProto p) {
		return car != null && p != null && !SimHost.inReach(this.minecraft.player, car.surface(), car.entity(), p);
	}

	// ---- its orders ----

	static String state(Part.Train t) {
		return t.state() < Part.Train.STATES.size() ? Part.Train.STATES.get(t.state()) : "State " + t.state();
	}

	private static String speed(Part.Train t) {
		// Tiles a tick in 1/2^24, 60 ticks a second.
		return String.format(Locale.ROOT, "%.0f km/h", Math.abs(t.speed()) / 16777216.0 * 60 * 3.6);
	}

	private static String title(Schedule.Stop s) {
		return s.rail >= 0 && s.station.isEmpty() ? "Track " + s.rail : s.station;
	}

	private static String next(Part.Train t) {
		return t.schedule().stops.isEmpty() || t.current() < 0 || t.current() >= t.schedule().stops.size() ? "none" : title(t.schedule().stops.get(t.current()));
	}

	/** The schedule with its current stop, which moves when stops do. */
	private static final class Orders {
		final Schedule schedule;
		int current;

		Orders(Part.Train t) {
			this.schedule = t.schedule();
			this.current = Math.max(0, t.current());
		}
	}

	private void orders(Consumer<Orders> how) {
		Function<Part.Train, Action> now = t -> Action.setSchedule(this.menu.entity, t.schedule(), Math.max(0, t.current()));
		edit(Part.TRAIN, now, t -> {
			Orders o = new Orders(t);
			how.accept(o);
			return Action.setSchedule(this.menu.entity, o.schedule, o.current);
		});
	}

	private void wait(int stop, int at, Consumer<Schedule.Wait> how) {
		orders(o -> how.accept(o.schedule.stops.get(stop).wait.get(at)));
	}

	/** {@code cond} is -1 for the stop itself, and the number of conditions for the place to add one. */
	private record Line(int stop, int cond) {
	}

	private void schedule(Ui ui, EntityDetail d, Protos p) {
		Part.Train t = d.part(Part.TRAIN);
		List<String> stations = d.part(Part.STATIONS);
		List<String> names = stations == null ? List.of() : stations;
		int y = TOP;
		ui.fit(LEFT, y, 136, state(t) + (t.speed() == 0 ? "" : ", " + speed(t)), t.state() == 5 || t.state() == 10 ? Style.RED : Style.TEXT);
		ui.fit(LEFT, y + 11, 136, "Next: " + next(t), Style.DIM);
		ui.button(LEFT + INNER - 74, y, 74, t.manual() ? "Manual" : "Automatic", t.manual() ? "Follow the schedule" : "Stop and wait for the driver",
				() -> push(Action.setTrainManual(this.menu.entity, !t.manual())));
		ui.line(LEFT, y + 23, INNER);

		Schedule s = t.schedule();
		List<Line> lines = new ArrayList<>();

		for (int i = 0; i < s.stops.size(); i++) {
			for (int k = -1; k <= s.stops.get(i).wait.size(); k++) {
				lines.add(new Line(i, k));
			}
		}

		int top = y + 27;
		int foot = FULL_BOTTOM - 14;

		if (lines.isEmpty()) {
			ui.text(LEFT, top + 4, "It has nowhere to go", Style.DIM);
		}

		ui.rows("schedule", LEFT, top, INNER, foot - top - 2, 20, lines.size(), (i, at) -> {
			Line l = lines.get(i);

			if (l.cond < 0) {
				stop(ui, p, t, names, l.stop, at);
			} else {
				waiting(ui, p, s.stops.get(l.stop), names, l.stop, l.cond, at);
			}
		});

		ui.button(LEFT, foot, 60, "Add a stop", "At the end of the schedule",
				() -> ui.open(station(names, n -> orders(o -> o.schedule.stops.add(new Schedule.Stop(n))))));
		ui.button(LEFT + 63, foot, 84, "Temporary stop", "Go there next, once",
				() -> ui.open(station(names, n -> orders(o -> {
					Schedule.Stop once = new Schedule.Stop(n);
					once.temporary = true;
					Schedule.Wait w = new Schedule.Wait(false, Schedule.Kind.INACTIVITY);
					w.amount = 5 * 60;
					once.wait.add(w);
					o.current = Math.min(o.current, o.schedule.stops.size());
					o.schedule.stops.add(o.current, once);
				}))));

		if (!s.interrupts.isEmpty()) {
			ui.fit(LEFT + 152, foot + 2, INNER - 152, s.interrupts.size() + (s.interrupts.size() == 1 ? " interrupt" : " interrupts"), Style.DIM);
		}
	}

	/** Any name may be typed: a stop called that may still be built. */
	private static Picker station(List<String> names, Consumer<String> then) {
		return Picker.name("Choose a stop", names, then, then);
	}

	private void stop(Ui ui, Protos p, Part.Train t, List<String> names, int i, int y) {
		Schedule.Stop s = t.schedule().stops.get(i);
		boolean now = i == t.current();
		int n = t.schedule().stops.size();
		ui.add(LEFT, y + 4, 12, 12, "Go to stop " + (i + 1), (g, x, py, hot) -> {
			Style.plate(g, x, py, 12, 12);

			for (int k = 0; k < 4; k++) {
				g.fill(x + 4 + k, py + 2 + k, x + 5 + k, py + 10 - k, now ? Style.AMBER : hot ? Style.TEXT : Style.DIM);
			}
		}, b -> push(Action.sendTrain(this.menu.entity, i)), Ui.tip("Go to stop " + (i + 1) + " now"));
		String name = title(s);
		int w = 132;
		String shown = ui.font.width(name) <= w - 6 ? name : ui.font.plainSubstrByWidth(name, w - 14) + "..";
		ui.add(LEFT + 15, y + 4, w, 12, "Stop " + (i + 1), (g, x, py, hot) -> {
			Style.plate(g, x, py, w, 12);
			g.text(ui.font, shown, x + 3, py + 2, now || hot ? Style.AMBER : Style.TEXT, false);
		}, b -> ui.open(station(names, v -> orders(o -> {
			o.schedule.stops.get(i).station = v;
			o.schedule.stops.get(i).rail = -1;
		}))), Ui.tip(name, s.temporary ? "Temporary: dropped once visited" : "Click for another stop"));

		if (s.temporary) {
			ui.paint(LEFT + 15 + w - 9, y + 7, (g, x, py, hot) -> Style.lamp(g, x, py, 0xFF3F8FD0));
		}

		if (i > 0) {
			ui.button(LEFT + 150, y + 4, 16, "\u2191", "Earlier: stop " + (i + 1), () -> orders(o -> o.current = o.schedule.move(i, i - 1, o.current)));
		}

		if (i < n - 1) {
			ui.button(LEFT + 168, y + 4, 16, "\u2193", "Later: stop " + (i + 1), () -> orders(o -> o.current = o.schedule.move(i, i + 1, o.current)));
		}

		ui.button(LEFT + 192, y + 4, 14, "x", "Remove stop " + (i + 1), () -> orders(o -> o.current = o.schedule.remove(i, o.current)));
	}

	private static Picker kinds(Consumer<Schedule.Kind> then) {
		List<String> names = Arrays.stream(Schedule.Kind.values()).map(k -> k.text).toList();
		return Picker.name("Leave when", names, null, n -> then.accept(Schedule.Kind.values()[names.indexOf(n)]));
	}

	/** A condition with something sensible to start from. */
	private static void set(Schedule.Wait w, Schedule.Kind kind, Protos p, @Nullable String station) {
		w.kind = kind;
		w.quality = p.baseQuality;
		w.what = 0;
		w.cmp = 3;
		w.count = 0;
		w.amount = kind.shape == Schedule.Shape.TICKS ? (kind == Schedule.Kind.TIME ? 30 : 5) * 60 : 1;
		w.station = station == null ? "" : station;
	}

	private void waiting(Ui ui, Protos p, Schedule.Stop s, List<String> names, int stop, int k, int y) {
		int x = LEFT + 15;

		if (k == s.wait.size()) {
			ui.button(x, y + 4, 76, k == 0 ? "Leaves at once" : "And also", "Wait for something at stop " + (stop + 1),
					() -> ui.open(kinds(kind -> orders(o -> {
						Schedule.Wait w = new Schedule.Wait(false, kind);
						set(w, kind, p, names.isEmpty() ? s.station : names.getFirst());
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
		int end = LEFT + 188;
		int kind = switch (w.kind.shape) {
		case NOTHING -> end - x;
		case CIRCUIT -> 16;
		case ITEM, FLUID -> 54;
		default -> 84;
		};
		ui.add(x, y + 4, kind, 12, tag + " kind", (g, px, py, hot) -> {
			Style.plate(g, px, py, kind, 12);
			String text = w.kind.shape == Schedule.Shape.CIRCUIT ? "~" : w.kind.text;
			g.text(ui.font, ui.font.plainSubstrByWidth(text, kind - 5), px + 3, py + 2, hot ? Style.AMBER : Style.TEXT, false);
		}, b -> ui.open(kinds(v -> wait(stop, k, o -> set(o, v, p, names.isEmpty() ? s.station : names.getFirst())))), Ui.tip(w.kind.text, "Click for another condition"));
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
			ui.text(x + 43, y + 6, "s", Style.DIM);
		}
		case AMOUNT -> ui.number(tag + " amount", x, y + 4, 40, w.amount, 0, Integer.MAX_VALUE, "", v -> wait(stop, k, o -> o.amount = (int) v));
		case STATION -> ui.button(x, y + 4, end - x, w.station, tag + " stop", () -> ui.open(station(names, v -> wait(stop, k, o -> o.station = v))));
		case ITEM, FLUID -> {
			boolean item = w.kind.shape == Schedule.Shape.ITEM;
			ui.icon(x, y + 1, item ? Icons.item(p, w.what, w.quality) : Icons.fluid(p, w.what), null,
					Ui.tip(tag + ": " + (item ? Icons.itemName(p, w.what, w.quality) : Icons.fluidName(p, w.what)), "Click to choose"),
					b -> ui.open(item ? Picker.item(p, null, (id, q) -> wait(stop, k, o -> {
						o.what = id;
						o.quality = q;
					})) : Picker.fluid(p, null, id -> wait(stop, k, o -> o.what = id))));
			ui.choice(x + 21, y + 4, 18, Schedule.CMP, w.cmp, tag + " comparison", v -> wait(stop, k, o -> o.cmp = v));
			ui.number(tag + " count", x + 42, y + 4, end - x - 42, w.count, Integer.MIN_VALUE, Integer.MAX_VALUE, "", v -> wait(stop, k, o -> o.count = (int) v));
		}
		case CIRCUIT -> Conditions.condition(ui, p, x, y, tag, w.when, false, how -> wait(stop, k, o -> how.accept(o.when)));
		}

		ui.button(LEFT + 192, y + 4, 14, "x", "Remove " + tag, () -> orders(o -> {
			List<Schedule.Wait> list = o.schedule.stops.get(stop).wait;
			list.remove(k);

			// The first condition joins nothing.
			if (!list.isEmpty()) {
				list.getFirst().or = false;
			}
		}));
	}
}
