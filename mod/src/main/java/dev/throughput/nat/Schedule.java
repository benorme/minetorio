package dev.throughput.nat;

import java.util.ArrayList;
import java.util.List;
import org.jspecify.annotations.Nullable;

/** A train's orders as {@code rail_sched.rs} saves them. Mutable, like {@link Circuit}. */
public final class Schedule {
	/** Comparisons in the order trains count them, which is not that of circuits. */
	public static final List<String> CMP = List.of("<", "\u2264", "=", "\u2265", ">", "\u2260");

	/** What a condition carries. */
	public enum Shape {
		NOTHING, TICKS, STATION, ITEM, FLUID, AMOUNT, CIRCUIT
	}

	/** Kinds of condition; the ordinal is the wire tag. */
	public enum Kind {
		TIME(Shape.TICKS, "Time passed"), INACTIVITY(Shape.TICKS, "Inactivity"), FULL_OR_NO_PATH(Shape.NOTHING, "Destination full or no path"),
		STOP_FULL(Shape.STATION, "Stop is full"), STOP_NOT_FULL(Shape.STATION, "Stop is not full"), AT_STOP(Shape.STATION, "At stop"),
		NOT_AT_STOP(Shape.STATION, "Not at stop"), FULL(Shape.NOTHING, "Full cargo"), EMPTY(Shape.NOTHING, "Empty cargo"),
		NOT_EMPTY(Shape.NOTHING, "Cargo not empty"), ITEMS(Shape.ITEM, "Item count"), FLUIDS(Shape.FLUID, "Fluid count"),
		FUEL_ALL(Shape.ITEM, "Fuel in every engine"), FUEL_ANY(Shape.ITEM, "Fuel in any engine"), FUEL_FULL(Shape.NOTHING, "Fuel full"),
		PASSENGER(Shape.NOTHING, "Passenger aboard"), NO_PASSENGER(Shape.NOTHING, "No passenger"), ROBOTS_IDLE(Shape.NOTHING, "Robots idle"),
		DAMAGE(Shape.AMOUNT, "Damage taken"), CIRCUIT(Shape.CIRCUIT, "Circuit condition");

		public final Shape shape;
		public final String text;

		Kind(Shape shape, String text) {
			this.shape = shape;
			this.text = text;
		}
	}

	/** {@code or} starts a new group; "and" binds tighter. */
	public static final class Wait {
		public boolean or;
		public Kind kind;
		/** Ticks, or damage. */
		public int amount;
		public String station = "";
		/** An item or a fluid. */
		public int what = -1;
		public int quality;
		public int cmp;
		public int count;
		public Circuit.Condition when = new Circuit.Condition();

		public Wait(boolean or, Kind kind) {
			this.or = or;
			this.kind = kind;
		}

		static Wait read(Bytes.In in) {
			boolean or = in.bool();
			Wait w = new Wait(or, Kind.values()[in.u8()]);

			switch (w.kind.shape) {
			case NOTHING -> {
			}
			case TICKS, AMOUNT -> w.amount = in.i32();
			case STATION -> w.station = in.string();
			case ITEM -> {
				w.what = in.id16();
				w.quality = in.u8();
				w.cmp = in.u8();
				w.count = in.i32();
			}
			case FLUID -> {
				w.what = in.id16();
				w.cmp = in.u8();
				w.count = in.i32();
			}
			case CIRCUIT -> w.when = Circuit.Condition.read(in);
			}

			return w;
		}

		void write(Bytes.Out out) {
			out.bool(this.or).u8(this.kind.ordinal());

			switch (this.kind.shape) {
			case NOTHING -> {
			}
			case TICKS, AMOUNT -> out.i32(this.amount);
			case STATION -> out.string(this.station);
			case ITEM -> out.u16(this.what).u8(this.quality).u8(this.cmp).i32(this.count);
			case FLUID -> out.u16(this.what).u8(this.cmp).i32(this.count);
			case CIRCUIT -> this.when.write(out);
			}
		}
	}

	/** One stop. {@code rail} is a piece of track to go to instead, or -1. */
	public static final class Stop {
		public String station;
		public int rail = -1;
		public List<Wait> wait = new ArrayList<>();
		/** Dropped once visited. */
		public boolean temporary;
		public boolean byInterrupt;

		public Stop(String station) {
			this.station = station;
		}

		static Stop read(Bytes.In in) {
			Stop s = new Stop(in.string());
			s.rail = in.i32();
			s.wait = in.list(Wait::read);
			s.temporary = in.bool();
			s.byInterrupt = in.bool();
			return s;
		}

		void write(Bytes.Out out) {
			out.string(this.station).i32(this.rail).list(this.wait, Wait::write).bool(this.temporary).bool(this.byInterrupt);
		}
	}

	public static final class Interrupt {
		public String name;
		public List<Wait> when = new ArrayList<>();
		public List<Stop> targets = new ArrayList<>();
		public boolean insideInterrupt;

		public Interrupt(String name) {
			this.name = name;
		}

		static Interrupt read(Bytes.In in) {
			Interrupt i = new Interrupt(in.string());
			i.when = in.list(Wait::read);
			i.targets = in.list(Stop::read);
			i.insideInterrupt = in.bool();
			return i;
		}

		void write(Bytes.Out out) {
			out.string(this.name).list(this.when, Wait::write).list(this.targets, Stop::write).bool(this.insideInterrupt);
		}
	}

	public List<Stop> stops = new ArrayList<>();
	public List<Interrupt> interrupts = new ArrayList<>();

	public static Schedule read(Bytes.In in) {
		Schedule s = new Schedule();
		s.stops = in.list(Stop::read);
		s.interrupts = in.list(Interrupt::read);
		return s;
	}

	public void write(Bytes.Out out) {
		out.list(this.stops, Stop::write).list(this.interrupts, Interrupt::write);
	}

	/**
	 * Moves the stop at {@code from} to {@code to}.
	 *
	 * @return where the stop at {@code current} is afterwards
	 */
	public int move(int from, int to, int current) {
		if (to < 0 || to >= this.stops.size()) {
			return current;
		}

		@Nullable Stop active = current >= 0 && current < this.stops.size() ? this.stops.get(current) : null;
		this.stops.add(to, this.stops.remove(from));
		return active == null ? current : this.stops.indexOf(active);
	}

	/** Removes a stop; returns the current one's new place: the next, if it was the one removed. */
	public int remove(int at, int current) {
		this.stops.remove(at);
		int now = at < current ? current - 1 : current;
		return this.stops.isEmpty() || now >= this.stops.size() ? 0 : now;
	}
}
