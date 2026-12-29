package dev.throughput.client.screen;

import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * What something is doing in a word or two, and the colour of its dot: the same on its screen and in the line one sees when
 * looking at it. The text is empty for things that do nothing.
 */
public record State(String text, int color) {
	private static final State NONE = new State("", Grey.DIM);
	/** By {@code Layout.SIGNAL_*}. */
	private static final List<State> SIGNALS = List.of(new State("Closed", Grey.STOPPED), new State("Closed by wires", Grey.STOPPED),
			new State("Kept for a train", Grey.WAITS), new State("Partly open", 0xFF3F8FD0), new State("Open", Grey.GOES));

	public static State of(EntityDetail d) {
		State s = switch (d.entityClass()) {
		case Layout.CLASS_CHEST -> d.has(Part.SHIP) ? ship(d.part(Part.SHIP)) : chest(d.inventory(Layout.ROLE_MAIN));
		case Layout.CLASS_TURRET -> turret(d, d.part(Part.TURRET));
		case Layout.CLASS_BEACON -> d.has(Part.BEACON) ? powered(d.part(Part.BEACON).powered() ? 1 : 0, 1) : null;
		case Layout.CLASS_ROBOPORT -> d.has(Part.ROBOPORT) ? powered(d.part(Part.ROBOPORT).power(), 1 << 20) : null;
		case Layout.CLASS_DEVICE -> device(d, d.part(Part.DEVICE));
		case Layout.CLASS_RAIL_SIGNAL -> d.has(Part.RAIL_SIGNAL) ? SIGNALS.get(Math.clamp(d.part(Part.RAIL_SIGNAL).state(), 0, SIGNALS.size() - 1)) : null;
		case Layout.CLASS_TRAIN_STOP -> stop(d.part(Part.STOP));
		case Layout.CLASS_STOCK -> train(d.part(Part.TRAIN));
		case Layout.CLASS_PIPE -> pipe(d.part(Part.FLUIDS));
		case Layout.CLASS_SOURCE -> d.fact(Layout.FACT_CHARGE_CAPACITY, 0) > 0 ? charge(d) : gives(d);
		case Layout.CLASS_GENERATOR -> gives(d);
		case Layout.CLASS_PUMP -> pump(d);
		case Layout.CLASS_RADAR -> current(d, new State("Working", Grey.GOES));
		case Layout.CLASS_CRAFTER -> d.has(Part.SILO) ? silo(d.part(Part.SILO)) : null;
		case Layout.CLASS_THRUSTER -> d.status() == Layout.STATUS_NONE ? needs(d, new State("Idle", Grey.WAITS)) : null;
		case Layout.CLASS_COLLECTOR -> d.status() == Layout.STATUS_NONE ? current(d, full(d.inventory(Layout.ROLE_MAIN)) ? new State("Full", Grey.WAITS)
				: new State("Waits for chunks", Grey.WAITS)) : null;
		case Layout.CLASS_BELT, Layout.CLASS_LOADER -> (d.entity().shape() & Layout.SHAPE_STOPPED) != 0 ? new State("Stopped by wires", Grey.STOPPED) : new State("Running", Grey.GOES);
		default -> null;
		};
		return s == null ? machine(d) : s;
	}

	/** As the core tells it of whatever works. */
	private static State machine(EntityDetail d) {
		return switch (d.status()) {
		case Layout.STATUS_NONE -> NONE;
		case Layout.STATUS_WORKING -> new State("Working", Grey.GOES);
		case Layout.STATUS_LOW_POWER -> new State("Low power", Grey.WAITS);
		case Layout.STATUS_NO_POWER -> current(d, new State("No power", Grey.STOPPED));
		case Layout.STATUS_NO_FUEL -> new State("No fuel", Grey.STOPPED);
		case Layout.STATUS_NO_TASK -> new State(switch (d.entityClass()) {
		case Layout.CLASS_CRAFTER -> d.has(Part.RECIPES) ? "No recipe" : "Needs ingredients";
		case Layout.CLASS_DRILL -> "No ore left";
		case Layout.CLASS_LAB -> "No research";
		default -> "Idle";
		}, Grey.WAITS);
		case Layout.STATUS_WAIT_INPUT -> new State(switch (d.entityClass()) {
		case Layout.CLASS_BOILER -> "Needs water";
		case Layout.CLASS_LAB -> "Needs packs";
		case Layout.CLASS_CRAFTER -> "Needs ingredients";
		case Layout.CLASS_INSERTER -> "Waits for items";
		case Layout.CLASS_DRILL -> "Needs fluid";
		default -> "Needs items";
		}, Grey.WAITS);
		case Layout.STATUS_WAIT_OUTPUT -> new State(d.entityClass() == Layout.CLASS_INSERTER ? "Waits for room" : "Output full", Grey.WAITS);
		default -> new State("State unknown", Grey.WAITS);
		};
	}

	/** What it lacks of electricity, or {@code otherwise}. */
	private static State current(EntityDetail d, State otherwise) {
		return d.energy() != Layout.ENERGY_ELECTRIC || d.clockRate() == 0xFFFF ? otherwise : d.clockRate() > 0 ? new State("Low power", Grey.WAITS)
				: new State(d.fact(Layout.FACT_NET_SATISFACTION, -1) < 0 ? "No pole reaches it" : "No power", Grey.STOPPED);
	}

	/** The fluid it has none of, or {@code otherwise}. */
	private static State needs(EntityDetail d, State otherwise) {
		List<Part.Tank> tanks = d.has(Part.FLUIDS) ? d.part(Part.FLUIDS) : List.of();
		Protos p = SimScreen.protos();
		return tanks.stream().filter(t -> t.amount() == 0).findFirst()
				.map(t -> new State(t.filter() < 0 || p == null ? "Needs fluid" : "Needs " + Icons.fluidName(p, t.filter()), Grey.STOPPED)).orElse(otherwise);
	}

	/** Of what gives electricity: how much of what it could is used. */
	private static State gives(EntityDetail d) {
		boolean sun = d.entityClass() == Layout.CLASS_SOURCE;
		long now = d.fact(Layout.FACT_PRODUCED, 0);
		long could = d.fact(Layout.FACT_OFFERED, 0);
		return d.fact(Layout.FACT_NETWORK, -1) < 0 ? new State("No pole reaches it", Grey.STOPPED)
				: now > 0 ? new State(could > 0 ? "Working at " + Math.min(100, Math.round(now * 100.0 / could)) + "%" : "Working", Grey.GOES)
				: sun ? new State("No sun", Grey.WAITS) : needs(d, new State("Not needed", Grey.WAITS));
	}

	private static State pump(EntityDetail d) {
		if (d.fact(Layout.FACT_PUMP_FLOW, 0) > 0) {
			return current(d, new State("Working", Grey.GOES));
		}

		List<Part.Tank> tanks = d.has(Part.FLUIDS) ? d.part(Part.FLUIDS) : List.of();
		boolean room = !tanks.isEmpty() && tanks.getLast().amount() < tanks.getLast().capacity();
		// One in the water has only the box it fills.
		return current(d, !room ? new State("Output full", Grey.WAITS) : new State("Nothing to pump", Grey.WAITS));
	}

	private static boolean full(EntityDetail.@Nullable Inventory inv) {
		return inv != null && inv.slots().stream().allMatch(s -> s.count() > 0);
	}

	private static State powered(int now, int full) {
		return now <= 0 ? new State("No power", Grey.STOPPED) : now < full ? new State("Low power", Grey.WAITS) : new State("Working", Grey.GOES);
	}

	private static @Nullable State chest(EntityDetail.@Nullable Inventory inv) {
		if (inv == null) {
			return null;
		}

		int all = inv.slots().size();
		long used = inv.slots().stream().filter(s -> s.count() > 0).count();
		return used == 0 ? new State("Empty", Grey.DIM) : used == all ? new State("Full", Grey.WAITS) : new State(used + " of " + all + " used", Grey.GOES);
	}

	private static @Nullable State silo(Part.Silo s) {
		return s.rocket() == Part.Silo.READY ? new State("Rocket ready", Grey.GOES) : s.rocket() == Part.Silo.RAISING ? new State("Rocket comes up", Grey.GOES) : null;
	}

	private static State ship(Part.Ship s) {
		return new State(Part.Ship.STATES.get(s.state()), s.state() == Part.Ship.NO_WAY || s.state() == Part.Ship.NO_THRUST ? Grey.STOPPED : s.speed() != 0 ? Grey.GOES : Grey.WAITS);
	}

	private static @Nullable State turret(EntityDetail d, Part.@Nullable Turret t) {
		return t == null ? null : d.energy() == Layout.ENERGY_ELECTRIC && d.clockRate() == 0 ? new State("No power", Grey.STOPPED)
				: t.empty() ? new State("No ammunition", Grey.STOPPED) : new State(t.aims() ? "Shooting" : "On guard", Grey.GOES);
	}

	private static @Nullable State device(EntityDetail d, Part.@Nullable Device k) {
		if (d.has(Part.COMBINATOR)) {
			return d.part(Part.COMBINATOR).params() instanceof Circuit.Constant c && !c.enabled ? new State("Turned off", Grey.STOPPED) : current(d, new State("Working", Grey.GOES));
		}

		if (k == null) {
			return null;
		}

		State s = new State(switch (k.settings()) {
		case Circuit.Lamp v -> k.light() < 0 ? "Dark" : "Lit";
		case Circuit.Switch v -> k.on() ? "Closed" : "Open";
		case Circuit.Speaker v -> k.on() ? "Playing" : "Silent";
		case Circuit.Panel v -> v.messages.isEmpty() ? "Says nothing yet" : "Working";
		default -> "";
		}, k.on() || k.light() >= 0 ? Grey.GOES : Grey.DIM);
		return s.color == Grey.DIM ? current(d, s) : s;
	}

	private static @Nullable State stop(Part.@Nullable TrainStop s) {
		return s == null ? null : s.rail() < 0 ? new State("No track", Grey.STOPPED) : !s.enabled() ? new State("Closed", Grey.STOPPED)
				: s.limit() != -1 && Integer.compareUnsigned(s.trains(), s.limit()) >= 0 ? new State("Full", Grey.WAITS) : new State("Open", Grey.GOES);
	}

	private static @Nullable State train(Part.@Nullable Train t) {
		return t == null ? null : new State(TrainScreen.state(t), TrainScreen.stuck(t) ? Grey.STOPPED : t.speed() == 0 ? Grey.WAITS : Grey.GOES);
	}

	private static @Nullable State pipe(@Nullable List<Part.Tank> tanks) {
		if (tanks == null || tanks.size() != 1) {
			return null;
		}

		Part.Tank t = tanks.getFirst();
		return t.tooLong() ? new State("Pipe too long", Grey.STOPPED) : t.fluid() < 0 || t.amount() == 0 ? new State("Empty", Grey.DIM)
				: t.amount() >= t.capacity() ? new State("Full", Grey.GOES) : new State(t.amount() * 100 / t.capacity() + "% full", Grey.GOES);
	}

	private static @Nullable State charge(EntityDetail d) {
		long most = d.fact(Layout.FACT_CHARGE_CAPACITY, 0);
		long now = d.fact(Layout.FACT_CHARGE, 0);
		return most <= 0 ? null : now == 0 ? new State("Empty", Grey.WAITS) : new State(Math.round(now * 100.0 / most) + "% charged", Grey.GOES);
	}
}
