package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Schedule;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.SimMenu;
import java.util.ArrayList;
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

	private final OrdersPage orders = new OrdersPage() {
		@Override
		Schedule now() {
			Part.Train t = TrainScreen.this.detail == null ? null : TrainScreen.this.detail.part(Part.TRAIN);
			return t == null ? new Schedule() : t.schedule();
		}

		@Override
		int current() {
			Part.Train t = TrainScreen.this.detail.part(Part.TRAIN);
			return t == null ? 0 : t.current();
		}

		@Override
		void change(Consumer<Orders> how) {
			Function<Part.Train, Action> now = t -> Action.setSchedule(TrainScreen.this.menu.entity, t.schedule(), Math.max(0, t.current()));
			edit(Part.TRAIN, now, t -> {
				Orders o = new Orders(t.schedule(), Math.max(0, t.current()));
				how.accept(o);
				return Action.setSchedule(TrainScreen.this.menu.entity, o.schedule, o.current);
			});
		}

		@Override
		void go(int stop) {
			push(Action.sendTrain(TrainScreen.this.menu.entity, stop));
		}

		@Override
		String title(Protos p, Schedule.Stop s) {
			return TrainScreen.title(s);
		}

		/** Any name may be typed: a stop called that may still be built. */
		@Override
		Picker choose(Protos p, Consumer<Schedule.Stop> then) {
			List<String> stations = TrainScreen.this.detail.part(Part.STATIONS);
			Consumer<String> to = n -> then.accept(new Schedule.Stop(n));
			return Picker.name("Choose a stop", stations == null ? List.of() : stations, to, to);
		}

		@Override
		boolean knows(Schedule.Kind kind) {
			return kind.train >= 0;
		}
	};

	private void schedule(Ui ui, EntityDetail d, Protos p) {
		Part.Train t = d.part(Part.TRAIN);
		this.orders.build(ui, p, state(t) + (t.speed() == 0 ? "" : ", " + speed(t)), stuck(t) ? Grey.RED : Grey.TEXT, "Next: " + next(t), t.manual() ? "Manual" : "Automatic",
				t.manual() ? "Follow the schedule" : "Stop and wait for the driver", () -> push(Action.setTrainManual(this.menu.entity, !t.manual())));
	}
}
