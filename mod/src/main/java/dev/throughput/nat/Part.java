package dev.throughput.nat;

import java.util.List;
import java.util.function.Function;

/**
 * State and settings too rich for a fact, from the tail of the entity query:
 * after the facts a u16 count, and per part {@code tag u16, len u32} and that many
 * bytes. A core that does not send a part just leaves it out, and so do the
 * screens. Settings are written as the action that changes them carries them.
 *
 * <p>PROPOSED: the bridge on {@code main} sends none of these yet, so the tags
 * live here rather than in {@link Layout}, which has to match {@code layout.rs}.
 *
 * @param <T> what it decodes to; a fresh, unshared copy each time
 */
public record Part<T>(int tag, Function<Bytes.In, T> read) {
	public static final Part<Control> CONTROL = new Part<>(1, Control::read);
	public static final Part<Combinator> COMBINATOR = new Part<>(2, Combinator::read);
	public static final Part<List<Network>> SIGNALS = new Part<>(3, in -> in.list(Network::read));
	public static final Part<Device> DEVICE = new Part<>(4, Device::read);
	public static final Part<List<Tank>> FLUIDS = new Part<>(5, in -> in.list(Tank::read));
	public static final Part<LogisticChest> LOGISTIC_CHEST = new Part<>(6, LogisticChest::read);
	public static final Part<Roboport> ROBOPORT = new Part<>(7, Roboport::read);
	public static final Part<LogisticNetwork> LOGISTIC_NETWORK = new Part<>(8, LogisticNetwork::read);
	public static final Part<TrainStop> STOP = new Part<>(9, TrainStop::read);
	public static final Part<RailSignal> RAIL_SIGNAL = new Part<>(10, RailSignal::read);
	public static final Part<Train> TRAIN = new Part<>(11, Train::read);
	public static final Part<List<String>> STATIONS = new Part<>(12, in -> in.list(Bytes.In::string));
	public static final Part<Carriage> CARRIAGE = new Part<>(13, Carriage::read);
	public static final Part<Research> RESEARCH = new Part<>(14, Research::read);
	public static final Part<Beacon> BEACON = new Part<>(15, Beacon::read);

	/** Rows of {@link Protos#signals}. */
	static final int TABLE_SIGNALS = 21;
	/** Hundredths of a degree. */
	public static final int UNIT_TEMPERATURE = 13;
	public static final int FACT_TEMPERATURE = 60;
	public static final int FACT_PUMP_FLOW = 61;
	public static final int FACT_MADE = 62;
	public static final int FACT_OFFERED = 63;
	public static final int FACT_BURNING = 64;
	public static final int FACT_NEIGHBOURS = 65;
	public static final int FACT_HEAT_OUTPUT = 66;
	/** The pump's own; {@link Tank#filter} is that of the pipe it is on. */
	public static final int FACT_PUMP_FILTER = 67;

	/** {@code works} is false while its condition holds it. */
	public record Control(boolean works, Circuit.Control settings) {
		static Control read(Bytes.In in) {
			return new Control(in.bool(), Circuit.Control.read(in));
		}
	}

	public record Combinator(Circuit.Params params, List<Circuit.Value> output) {
		static Combinator read(Bytes.In in) {
			return new Combinator(Circuit.Params.read(in), in.list(Circuit.Value::read));
		}
	}

	/** {@code side} 1 is a combinator's output or a switch's right; {@code colour} 0 red, 1 green. */
	public record Network(int side, int colour, int id, List<Circuit.Value> values) {
		static Network read(Bytes.In in) {
			return new Network(in.u8(), in.u8(), in.i32(), in.list(Circuit.Value::read));
		}
	}

	/** {@code kind} as in {@link Circuit}; {@code light} is 0xRRGGBB, -1 when dark; {@code on}: closed, or playing. */
	public record Device(int kind, Circuit.Device settings, int light, boolean on) {
		static Device read(Bytes.In in) {
			return new Device(in.u8(), Circuit.Device.read(in), in.i32(), in.bool());
		}
	}

	/**
	 * One fluid box, amounts in 1/65536 unit and temperature in 1/100 degree. The
	 * totals are of all it is joined to; {@code filter} is the only fluid allowed,
	 * or -1.
	 */
	public record Tank(int fluid, int filter, long amount, long capacity, long total, long totalCapacity, int temperature, boolean tooLong) {
		static Tank read(Bytes.In in) {
			return new Tank(in.id16(), in.id16(), in.i64(), in.i64(), in.i64(), in.i64(), in.i32(), in.bool());
		}
	}

	/** {@code mode}: 0 active, 1 storage, 2 buffer, 3 passive, 4 requester. */
	public record LogisticChest(int mode, List<Requests.Section> sections, Requests.Rules rules, int filterItem, int filterQuality) {
		public static final List<String> MODES = List.of("Active provider", "Storage", "Buffer", "Passive provider", "Requester");
		public static final int STORAGE = 1;
		public static final int BUFFER = 2;
		public static final int REQUESTER = 4;

		static LogisticChest read(Bytes.In in) {
			return new LogisticChest(in.u8(), in.list(Requests.Section::read), Requests.Rules.read(in), in.id16(), in.u8());
		}
	}

	/** Radii in 1/256 tile; {@code power} in 1/2^20 of full speed; {@code draw} in micro-joules a tick. */
	public record Roboport(int logistic, int construction, int charging, int waiting, int power, long draw, int logisticRadius,
			int constructionRadius) {
		static Roboport read(Bytes.In in) {
			return new Roboport(in.i32(), in.i32(), in.i32(), in.i32(), in.i32(), in.i64(), in.i32(), in.i32());
		}
	}

	public record Robots(int total, int docked, int available, int charging, int waiting) {
		static Robots read(Bytes.In in) {
			return new Robots(in.i32(), in.i32(), in.i32(), in.i32(), in.i32());
		}
	}

	public record NetworkItem(int item, int quality, long supply, long demand) {
		static NetworkItem read(Bytes.In in) {
			return new NetworkItem(in.u16(), in.u8(), in.i64(), in.i64());
		}
	}

	public record LogisticNetwork(int id, int roboports, Robots logistic, Robots construction, List<NetworkItem> items) {
		static LogisticNetwork read(Bytes.In in) {
			return new LogisticNetwork(in.i32(), in.i32(), Robots.read(in), Robots.read(in), in.list(NetworkItem::read));
		}
	}

	/** {@code limit} is -1 for none; {@code trains} are here or on their way; {@code rail} is -1 without track. */
	public record TrainStop(String name, int limit, int priority, boolean enabled, int trains, int rail) {
		static TrainStop read(Bytes.In in) {
			return new TrainStop(in.string(), in.i32(), in.u8(), in.bool(), in.i32(), in.i32());
		}
	}

	/** {@code state} is a {@code Layout.SIGNAL_*}; {@code claimedBy} a train's first carriage, or -1. */
	public record RailSignal(int state, int block, boolean occupied, int claimedBy) {
		static RailSignal read(Bytes.In in) {
			return new RailSignal(in.u8(), in.i32(), in.bool(), in.i32());
		}
	}

	/** {@code speed} in 1/2^24 tile a tick; {@code stop} is where it is or is going, or -1. */
	public record Train(int state, boolean manual, int speed, int current, int stop, List<Integer> cars, Schedule schedule) {
		public static final List<String> STATES = List.of("On its way", "Stopping at a signal", "Arriving", "Waiting at a signal",
				"Waiting at a stop", "No path", "Destination full", "No schedule", "Stopping", "Manual", "Out of fuel");

		static Train read(Bytes.In in) {
			return new Train(in.u8(), in.bool(), in.i32(), in.i32(), in.i32(), in.list(Bytes.In::i32), Schedule.read(in));
		}
	}

	/** One carriage's own part. {@code kind}: 0 engine, 1 cargo, 2 fluid, 3 artillery. */
	public record Carriage(int kind, int burning, long heat, int fluid, long amount, long capacity) {
		public static final int FLUID = 2;

		static Carriage read(Bytes.In in) {
			return new Carriage(in.u8(), in.id16(), in.i64(), in.id16(), in.i64(), in.i64());
		}
	}

	/** {@code units} the next level takes, {@code done} in 1/65536 of them. */
	public record TechState(int level, long units, int done) {
		static TechState read(Bytes.In in) {
			return new TechState(in.i32(), in.i64(), in.i32());
		}
	}

	public record Research(int current, List<Integer> queue, List<TechState> techs) {
		static Research read(Bytes.In in) {
			return new Research(in.id16(), in.list(Bytes.In::u16), in.list(TechState::read));
		}
	}

	public record Beacon(boolean powered, List<Integer> machines) {
		static Beacon read(Bytes.In in) {
			return new Beacon(in.bool(), in.list(Bytes.In::i32));
		}
	}
}
