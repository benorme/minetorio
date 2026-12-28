package dev.throughput.client.screen;

import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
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
		case Layout.CLASS_DEVICE -> device(d.part(Part.DEVICE));
		case Layout.CLASS_RAIL_SIGNAL -> d.has(Part.RAIL_SIGNAL) ? SIGNALS.get(Math.clamp(d.part(Part.RAIL_SIGNAL).state(), 0, SIGNALS.size() - 1)) : null;
		case Layout.CLASS_TRAIN_STOP -> stop(d.part(Part.STOP));
		case Layout.CLASS_STOCK -> train(d.part(Part.TRAIN));
		case Layout.CLASS_PIPE -> pipe(d.part(Part.FLUIDS));
		case Layout.CLASS_SOURCE -> charge(d);
		case Layout.CLASS_BELT -> (d.entity().shape() & Layout.SHAPE_STOPPED) != 0 ? new State("Stopped by wires", Grey.STOPPED) : new State("Running", Grey.GOES);
		case Layout.CLASS_PUMP, Layout.CLASS_GENERATOR, Layout.CLASS_THRUSTER, Layout.CLASS_COLLECTOR -> d.status() == Layout.STATUS_NONE ? new State("Idle", Grey.WAITS) : null;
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
		case Layout.STATUS_NO_POWER -> new State("No power", Grey.STOPPED);
		case Layout.STATUS_NO_FUEL -> new State("No fuel", Grey.STOPPED);
		case Layout.STATUS_NO_TASK -> new State(switch (d.entityClass()) {
		case Layout.CLASS_CRAFTER -> d.has(Part.RECIPES) ? "No recipe" : "Empty";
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

	private static State ship(Part.Ship s) {
		return new State(Part.Ship.STATES.get(s.state()), s.state() == Part.Ship.NO_WAY || s.state() == Part.Ship.NO_THRUST ? Grey.STOPPED : s.speed() != 0 ? Grey.GOES : Grey.WAITS);
	}

	private static @Nullable State turret(EntityDetail d, Part.@Nullable Turret t) {
		return t == null ? null : d.energy() == Layout.ENERGY_ELECTRIC && d.clockRate() == 0 ? new State("No power", Grey.STOPPED)
				: t.empty() ? new State("No ammunition", Grey.STOPPED) : new State(t.aims() ? "Shooting" : "On guard", Grey.GOES);
	}

	private static @Nullable State device(Part.@Nullable Device k) {
		return k == null ? null : new State(switch (k.settings()) {
		case Circuit.Lamp v -> k.light() < 0 ? "Dark" : "Lit";
		case Circuit.Switch v -> k.on() ? "Closed" : "Open";
		case Circuit.Speaker v -> k.on() ? "Playing" : "Silent";
		default -> "";
		}, k.on() || k.light() >= 0 ? Grey.GOES : Grey.DIM);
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
