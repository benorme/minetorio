package dev.throughput.nat;

import java.util.ArrayList;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * The orders of a train as {@code rail_sched.rs} saves them, or of a platform as {@code space.rs} does: there the names of
 * interrupts and the circuit conditions follow after all else, and are numbered. Mutable, like {@link Circuit}.
 */
public final class Schedule {
	/** Comparisons in the order trains count them, which is not that of circuits. */
	public static final List<String> CMP = List.of("<", "\u2264", "=", "\u2265", ">", "\u2260");

	/** What a condition carries. */
	public enum Shape {
		NOTHING, TICKS, STATION, PLACE, THING, ITEM, FLUID, AMOUNT, CIRCUIT
	}

	/** Kinds of condition, and the number each has on the wire for trains and for platforms; -1 where there is none. */
	public enum Kind {
		TIME(0, 0, Shape.TICKS, "Time passed"), INACTIVITY(1, 1, Shape.TICKS, "Inactivity"), FULL_OR_NO_PATH(2, -1, Shape.NOTHING, "Destination full or no path"),
		STOP_FULL(3, -1, Shape.STATION, "Stop is full"), STOP_NOT_FULL(4, -1, Shape.STATION, "Stop is not full"), AT_STOP(5, -1, Shape.STATION, "At stop"),
		NOT_AT_STOP(6, -1, Shape.STATION, "Not at stop"), ALL_REQUESTS(-1, 8, Shape.NOTHING, "All requests met"), ANY_SHORT(-1, 9, Shape.NOTHING, "Any request not met"),
		ANY_ZERO(-1, 10, Shape.NOTHING, "Any request at zero"), IMPORT_ZERO(-1, 11, Shape.PLACE, "Nothing left from"), REQUEST(-1, 6, Shape.THING, "Request met"),
		NO_REQUEST(-1, 7, Shape.THING, "Request not met"), NO_PATH(-1, 3, Shape.NOTHING, "No way there"), AT(-1, 4, Shape.PLACE, "At"), NOT_AT(-1, 5, Shape.PLACE, "Not at"),
		FULL(7, 12, Shape.NOTHING, "Full cargo"), EMPTY(8, 13, Shape.NOTHING, "Empty cargo"),
		NOT_EMPTY(9, 14, Shape.NOTHING, "Cargo not empty"), ITEMS(10, 15, Shape.ITEM, "Item count"), FLUIDS(11, 16, Shape.FLUID, "Fluid count"),
		FUEL_ALL(12, -1, Shape.ITEM, "Fuel in every engine"), FUEL_ANY(13, -1, Shape.ITEM, "Fuel in any engine"), FUEL_FULL(14, -1, Shape.NOTHING, "Fuel full"),
		PASSENGER(15, 17, Shape.NOTHING, "Passenger aboard"), NO_PASSENGER(16, 18, Shape.NOTHING, "No passenger"), ROBOTS_IDLE(17, 19, Shape.NOTHING, "Robots idle"),
		DAMAGE(18, 2, Shape.AMOUNT, "Damage taken"), CIRCUIT(19, 20, Shape.CIRCUIT, "Circuit condition");

		public final int train;
		public final int platform;
		public final Shape shape;
		public final String text;

		Kind(int train, int platform, Shape shape, String text) {
			this.train = train;
			this.platform = platform;
			this.shape = shape;
			this.text = text;
		}

		static Kind of(int tag, boolean space) {
			for (Kind k : values()) {
				if ((space ? k.platform : k.train) == tag) {
					return k;
				}
			}

			throw new IllegalArgumentException("condition " + tag);
		}
	}

	/** {@code or} starts a new group; "and" binds tighter. */
	public static final class Wait {
		public boolean or;
		public Kind kind;
		/** Ticks, or damage. */
		public int amount;
		public String station = "";
		/** Where platforms fly, or -1. */
		public int place = -1;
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

		private static Wait read(Bytes.In in, @Nullable List<Wait> numbered) {
			boolean or = in.bool();
			Wait w = new Wait(or, Kind.of(in.u8(), numbered != null));

			switch (w.kind.shape) {
			case NOTHING -> {
			}
			case TICKS, AMOUNT -> w.amount = in.i32();
			case STATION -> w.station = in.string();
			case PLACE -> w.place = in.id16();
			case THING, ITEM -> {
				w.what = in.id16();
				w.quality = in.u8();

				if (numbered != null) {
					in.u8(); // a key is four bytes
				}

				if (w.kind.shape == Shape.ITEM) {
					w.cmp = in.u8();
					w.count = in.i32();
				}
			}
			case FLUID -> {
				w.what = in.id16();
				w.cmp = in.u8();
				w.count = in.i32();
			}
			case CIRCUIT -> {
				if (numbered == null) {
					w.when = Circuit.Condition.read(in);
				} else {
					w.count = in.i32();
					numbered.add(w);
				}
			}
			}

			return w;
		}

		private void write(Bytes.Out out, @Nullable List<Circuit.Condition> numbered) {
			out.bool(this.or).u8(numbered == null ? this.kind.train : this.kind.platform);

			switch (this.kind.shape) {
			case NOTHING -> {
			}
			case TICKS, AMOUNT -> out.i32(this.amount);
			case STATION -> out.string(this.station);
			case PLACE -> out.u16(this.place);
			case THING, ITEM -> {
				out.u16(this.what).u8(this.quality);

				if (numbered != null) {
					out.u8(0);
				}

				if (this.kind.shape == Shape.ITEM) {
					out.u8(this.cmp).i32(this.count);
				}
			}
			case FLUID -> out.u16(this.what).u8(this.cmp).i32(this.count);
			case CIRCUIT -> {
				if (numbered == null) {
					this.when.write(out);
				} else {
					// Two may share one.
					int at = 0;

					while (at < numbered.size() && numbered.get(at) != this.when) {
						at++;
					}

					if (at == numbered.size()) {
						numbered.add(this.when);
					}

					out.i32(at);
				}
			}
			}
		}
	}

	/** One stop. {@code rail} is a piece of track to go to instead, or -1; platforms go to a {@code place}. */
	public static final class Stop {
		public String station;
		public int rail = -1;
		public int place = -1;
		public List<Wait> wait = new ArrayList<>();
		/** Dropped once visited. */
		public boolean temporary;
		public boolean byInterrupt;
		/** Whether landing pads may take from a platform's hub while it is here. */
		public boolean unload = true;

		public Stop(String station) {
			this.station = station;
		}

		private static Stop read(Bytes.In in, @Nullable List<Wait> numbered) {
			Stop s = new Stop(numbered == null ? in.string() : "");

			if (numbered == null) {
				s.rail = in.i32();
			} else {
				s.place = in.id16();
			}

			s.wait = in.list(i -> Wait.read(i, numbered));
			s.temporary = in.bool();
			s.byInterrupt = in.bool();
			s.unload = numbered == null || in.bool();
			return s;
		}

		private void write(Bytes.Out out, @Nullable List<Circuit.Condition> numbered) {
			if (numbered == null) {
				out.string(this.station).i32(this.rail);
			} else {
				out.u16(this.place);
			}

			out.list(this.wait, (w, to) -> w.write(to, numbered)).bool(this.temporary).bool(this.byInterrupt);

			if (numbered != null) {
				out.bool(this.unload);
			}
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

		private static Interrupt read(Bytes.In in, @Nullable List<Wait> numbered) {
			// A platform's has the number of its name here.
			Interrupt i = new Interrupt(numbered == null ? in.string() : "" + in.i32());
			i.when = in.list(o -> Wait.read(o, numbered));
			i.targets = in.list(o -> Stop.read(o, numbered));
			i.insideInterrupt = in.bool();
			return i;
		}

		private void write(Bytes.Out out, @Nullable List<Circuit.Condition> numbered) {
			out.list(this.when, (w, to) -> w.write(to, numbered)).list(this.targets, (t, to) -> t.write(to, numbered)).bool(this.insideInterrupt);
		}
	}

	public List<Stop> stops = new ArrayList<>();
	public List<Interrupt> interrupts = new ArrayList<>();

	public static Schedule read(Bytes.In in) {
		Schedule s = new Schedule();
		s.stops = in.list(i -> Stop.read(i, null));
		s.interrupts = in.list(i -> Interrupt.read(i, null));
		return s;
	}

	static Schedule readPlatform(Bytes.In in) {
		Schedule s = new Schedule();
		List<Wait> numbered = new ArrayList<>();
		s.stops = in.list(i -> Stop.read(i, numbered));
		s.interrupts = in.list(i -> Interrupt.read(i, numbered));
		List<String> names = in.list(Bytes.In::string);
		List<Circuit.Condition> conditions = in.list(Circuit.Condition::read);
		s.interrupts.forEach(i -> i.name = names.get(Integer.parseInt(i.name)));
		numbered.forEach(w -> w.when = conditions.get(w.count));
		return s;
	}

	public void write(Bytes.Out out) {
		out.list(this.stops, (s, to) -> s.write(to, null)).list(this.interrupts, (i, to) -> {
			to.string(i.name);
			i.write(to, null);
		});
	}

	public void writePlatform(Bytes.Out out) {
		List<Circuit.Condition> numbered = new ArrayList<>();
		out.list(this.stops, (s, to) -> s.write(to, numbered)).list(this.interrupts, (i, to) -> {
			to.i32(this.interrupts.indexOf(i));
			i.write(to, numbered);
		});
		out.list(this.interrupts, (i, to) -> to.string(i.name)).list(numbered, Circuit.Condition::write);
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
