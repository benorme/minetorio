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
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/** A carriage: what it carries, and the orders of the train it is in. */
final class TrainScreen extends SimScreen {
	TrainScreen(SimMenu menu, Inventory inventory, Component title) {
		super(menu, inventory, title);
	}

	@Override
	protected List<Page> pages(EntityDetail d, Protos p) {
		List<Page> out = new ArrayList<>();
		out.add(new Page("Carriage", Icons.NONE, false, this::main));

		if (d.has(Part.TRAIN)) {
			out.add(new Page("Schedule", Icons.own(Items.CLOCK), true, this::schedule));
		}

		return out;
	}

	// ---- the carriage ----

	@Override
	protected String state(EntityDetail d) {
		Part.Train t = d.part(Part.TRAIN);
		return t == null ? "" : state(t);
	}

	@Override
	protected int stateColor(EntityDetail d) {
		Part.Train t = d.part(Part.TRAIN);
		return t == null ? Grey.DIM : stuck(t) ? Grey.STOPPED : t.speed() == 0 ? Grey.WAITS : Grey.GOES;
	}

	@Override
	protected void main(Ui ui, EntityDetail d, Protos p) {
		Part.Train t = d.part(Part.TRAIN);
		Part.Carriage c = d.part(Part.CARRIAGE);
		int y = t == null ? 0 : carriages(ui, t);
		EntityDetail.Inventory cargo = d.inventory(Layout.ROLE_MAIN);

		if (cargo != null) {
			y = storage(cargo, y) + 5;
		} else if (c != null && c.kind() == Part.Carriage.FLUID) {
			FluidScreen.gauge(ui, p, 0, y, INNER, c.fluid(), c.amount(), c.capacity());
			y += 25;
		}

		y = blocks(held(d, Layout.ROLE_FUEL, Layout.ROLE_BURNT), y);

		if (c != null && d.inventory(Layout.ROLE_FUEL) != null) {
			ui.fact(0, y, INNER, "Burning", c.burning() < 0 ? "nothing" : Icons.itemName(p, c.burning(), p.baseQuality) + ", " + Facts.scaled(c.heat() / 1e6, "J") + " left");
			y += 10;
		}

		if (t != null) {
			ui.fact(0, y, INNER, "Next stop", next(t));
			ui.fact(0, y + 10, INNER, "Speed", speed(t));
		}
	}

	/** One button a carriage, leading to its screen; returns the y below them. */
	private int carriages(Ui ui, Part.Train t) {
		int n = t.cars().size();
		int w = Math.clamp(INNER / Math.max(1, n), 4, 24);
		SimClient sim = ThroughputClient.sim();

		for (int i = 0; i < n && (i + 1) * w <= INNER; i++) {
			int car = t.cars().get(i);
			boolean here = car == this.menu.entity;
			EntityDetail o = sim == null ? null : sim.detail(car);
			Protos.EntityProto proto = o == null ? null : protos().entity(o.entity().proto());
			String name = proto == null ? "Carriage" : dev.throughput.Names.of(dev.throughput.Names.Kind.ENTITY, proto.name()).getString();
			int number = i + 1;
			ui.add(i * w, 0, w - 1, 14, "carriage " + number, (g, x, y, hot) -> {
				Grey.button(g, x, y, w - 1, 14, hot, here);

				if (w > 12) {
					g.centeredText(ui.font, number + "", x + (w - 1) / 2, y + 3, here ? 0xFFFFFFA0 : 0xFFFFFFFF);
				}
			}, b -> visit(car), far(o, proto) ? Ui.tip(number + ": " + name, "Too far away to open") : Ui.tip(number + ": " + name));
		}

		return 19;
	}

	/** Whether the server would refuse it; see {@code SimHost.mayTouch}. */
	private boolean far(@Nullable EntityDetail car, Protos.@Nullable EntityProto p) {
		return car != null && p != null && !SimHost.inReach(this.minecraft.player, car.surface(), car.entity(), p);
	}

	// ---- its orders ----

	static String state(Part.Train t) {
		return t.state() < Part.Train.STATES.size() ? Part.Train.STATES.get(t.state()) : "State " + t.state();
	}

	/** No way there, or no fuel. */
	private static boolean stuck(Part.Train t) {
		return t.state() == 5 || t.state() == 10;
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
		int y = 0;
		ui.fit(0, y, 136, state(t) + (t.speed() == 0 ? "" : ", " + speed(t)), stuck(t) ? Grey.RED : Grey.TEXT);
		ui.fit(0, y + 11, 136, "Next: " + next(t), Grey.DIM);
		ui.button(WIDE - 74, y, 74, t.manual() ? "Manual" : "Automatic", t.manual() ? "Follow the schedule" : "Stop and wait for the driver",
				() -> push(Action.setTrainManual(this.menu.entity, !t.manual())));
		ui.line(0, y + 23, WIDE);

		Schedule s = t.schedule();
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
				stop(ui, p, t, names, l.stop, at);
			} else {
				waiting(ui, p, s.stops.get(l.stop), names, l.stop, l.cond, at);
			}
		});

		ui.button(0, foot, 60, "Add a stop", "At the end of the schedule",
				() -> ui.open(station(names, n -> orders(o -> o.schedule.stops.add(new Schedule.Stop(n))))));
		ui.button(63, foot, 84, "Temporary stop", "Go there next, once",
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
			ui.fit(152, foot + 2, WIDE - 152, s.interrupts.size() + (s.interrupts.size() == 1 ? " interrupt" : " interrupts"), Grey.DIM);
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
		ui.add(0, y + 4, 14, 14, "Go to stop " + (i + 1), (g, x, py, hot) -> {
			Grey.button(g, x, py, 14, 14, hot, now);

			for (int k = 0; k < 4; k++) {
				g.fill(x + 5 + k, py + 3 + k, x + 6 + k, py + 11 - k, now ? 0xFFFFFFA0 : 0xFFFFFFFF);
			}
		}, b -> push(Action.sendTrain(this.menu.entity, i)), Ui.tip("Go to stop " + (i + 1) + " now"));
		String name = title(s);
		int w = 132;
		String shown = ui.font.width(name) <= w - 6 ? name : ui.font.plainSubstrByWidth(name, w - 14) + "..";
		ui.add(16, y + 4, w, 14, "Stop " + (i + 1), (g, x, py, hot) -> {
			Grey.button(g, x, py, w, 14, hot, false);
			g.text(ui.font, shown, x + 4, py + 3, now ? 0xFFFFFFA0 : 0xFFFFFFFF, true);
		}, b -> ui.open(station(names, v -> orders(o -> {
			o.schedule.stops.get(i).station = v;
			o.schedule.stops.get(i).rail = -1;
		}))), Ui.tip(name, s.temporary ? "Temporary: dropped once visited" : "Click for another stop"));

		if (s.temporary) {
			ui.paint(16 + w - 10, y + 7, 7, (g, x, py, hot) -> Grey.dot(g, x, py, 0xFF3F8FD0));
		}

		if (i > 0) {
			ui.button(150, y + 4, 16, "\u2191", "Earlier: stop " + (i + 1), () -> orders(o -> o.current = o.schedule.move(i, i - 1, o.current)));
		}

		if (i < n - 1) {
			ui.button(168, y + 4, 16, "\u2193", "Later: stop " + (i + 1), () -> orders(o -> o.current = o.schedule.move(i, i + 1, o.current)));
		}

		ui.remove(192, y + 4, "Remove stop " + (i + 1), () -> orders(o -> o.current = o.schedule.remove(i, o.current)));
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
		int x = 15;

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
		int end = 188;
		int kind = switch (w.kind.shape) {
		case NOTHING -> end - x;
		case CIRCUIT -> 16;
		case ITEM, FLUID -> 62;
		default -> 84;
		};
		ui.add(x, y + 4, kind, 14, tag + " kind", (g, px, py, hot) -> {
			Grey.button(g, px, py, kind, 14, hot, false);
			String text = w.kind.shape == Schedule.Shape.CIRCUIT ? "~" : w.kind.text;
			g.text(ui.font, ui.cut(text, kind - 6), px + 4, py + 3, 0xFFFFFFFF, true);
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
			ui.text(x + 43, y + 6, "s", Grey.DIM);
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

		ui.remove(192, y + 4, "Remove " + tag, () -> orders(o -> {
			List<Schedule.Wait> list = o.schedule.stops.get(stop).wait;
			list.remove(k);

			// The first condition joins nothing.
			if (!list.isEmpty()) {
				list.getFirst().or = false;
			}
		}));
	}
}
