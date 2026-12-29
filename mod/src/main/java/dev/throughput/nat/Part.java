package dev.throughput.nat;

import java.util.List;
import java.util.function.Function;

/**
 * State and settings too rich for a fact, from the tail of the entity query:
 * after the facts a u16 count, and per part {@code tag u16, len u32} and that many
 * bytes. A core that does not send a part just leaves it out, and so do the
 * screens. Settings are written as the action that changes them carries them.
 *
 * @param <T> what it decodes to; a fresh, unshared copy each time
 */
public record Part<T>(int tag, Function<Bytes.In, T> read) {
	public static final Part<Control> CONTROL = new Part<>(Layout.PART_CONTROL, Control::read);
	public static final Part<Combinator> COMBINATOR = new Part<>(Layout.PART_COMBINATOR, Combinator::read);
	public static final Part<List<Network>> SIGNALS = new Part<>(Layout.PART_SIGNALS, in -> in.list(Network::read));
	public static final Part<Device> DEVICE = new Part<>(Layout.PART_DEVICE, Device::read);
	public static final Part<List<Tank>> FLUIDS = new Part<>(Layout.PART_FLUIDS, in -> in.list(Tank::read));
	public static final Part<LogisticChest> LOGISTIC_CHEST = new Part<>(Layout.PART_LOGISTIC_CHEST, LogisticChest::read);
	public static final Part<Roboport> ROBOPORT = new Part<>(Layout.PART_ROBOPORT, Roboport::read);
	public static final Part<LogisticNetwork> LOGISTIC_NETWORK = new Part<>(Layout.PART_LOGISTIC_NETWORK, LogisticNetwork::read);
	public static final Part<TrainStop> STOP = new Part<>(Layout.PART_STOP, TrainStop::read);
	public static final Part<RailSignal> RAIL_SIGNAL = new Part<>(Layout.PART_RAIL_SIGNAL, RailSignal::read);
	public static final Part<Train> TRAIN = new Part<>(Layout.PART_TRAIN, Train::read);
	public static final Part<List<String>> STATIONS = new Part<>(Layout.PART_STATIONS, in -> in.list(Bytes.In::string));
	public static final Part<Carriage> CARRIAGE = new Part<>(Layout.PART_CARRIAGE, Carriage::read);
	public static final Part<Research> RESEARCH = new Part<>(Layout.PART_RESEARCH, Research::read);
	public static final Part<Beacon> BEACON = new Part<>(Layout.PART_BEACON, Beacon::read);
	/** The recipes a player may set here, researched ones only. Missing where a machine finds its own. */
	public static final Part<List<Integer>> RECIPES = new Part<>(Layout.PART_RECIPES, in -> in.list(Bytes.In::u16));

	public static final Part<Silo> SILO = new Part<>(Layout.PART_SILO, Silo::read);
	public static final Part<Turret> TURRET = new Part<>(Layout.PART_TURRET, Turret::read);
	public static final Part<Dock> DOCK = new Part<>(Layout.PART_DOCK, Dock::read);
	public static final Part<Ship> SHIP = new Part<>(Layout.PART_PLATFORM, Ship::read);
	public static final Part<Collector> COLLECTOR = new Part<>(Layout.PART_COLLECTOR, Collector::read);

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
	 * One fluid box, {@code box} being its number for {@code Action.flush}, amounts in 1/65536 unit and temperature in 1/100 degree. The
	 * totals are of all it is joined to; {@code filter} is the only fluid allowed,
	 * or -1.
	 */
	public record Tank(int box, int fluid, int filter, long amount, long capacity, long total, long totalCapacity, int temperature, boolean tooLong) {
		static Tank read(Bytes.In in) {
			return new Tank(in.u8(), in.id16(), in.id16(), in.i64(), in.i64(), in.i64(), in.i64(), in.i32(), in.bool());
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

	/**
	 * {@code limit} is -1 for none; {@code trains} are here or on their way; {@code rail} is -1 without track;
	 * {@code colour} is 0xRRGGBB, or -1 if nobody painted it.
	 */
	public record TrainStop(String name, int limit, int priority, boolean enabled, int trains, int rail, int colour) {
		static TrainStop read(Bytes.In in) {
			return new TrainStop(in.string(), in.i32(), in.u8(), in.bool(), in.i32(), in.i32(), in.i32());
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

	/** One carriage's own part. {@code kind}: 0 engine, 1 cargo, 2 fluid, 3 artillery; {@code colour} as that of a stop. */
	public record Carriage(int kind, int burning, long heat, int fluid, long amount, long capacity, int colour) {
		public static final int FLUID = 2;

		static Carriage read(Bytes.In in) {
			return new Carriage(in.u8(), in.id16(), in.i64(), in.id16(), in.i64(), in.i64(), in.i32());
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

	/** {@code item} is what an automatic one is to bring, -1 for nothing; {@code overhead} are the platforms it can reach, {@code place} is where it stands, or -1. */
	public record Silo(int rocket, int readyIn, int parts, int need, boolean automatic, int item, int quality, List<Platform> overhead, int place) {
		public static final int RAISING = 1;
		public static final int READY = 2;

		static Silo read(Bytes.In in) {
			return new Silo(in.u8(), in.i32(), in.i32(), in.i32(), in.bool(), in.id16(), in.u8(), in.list(i -> new Platform(i.i32(), i.string())), in.id16());
		}
	}

	public record Platform(int id, String name) {
	}

	/** {@code first} are the things it shoots at before all others, or with {@code only} the only ones; {@code foes} what can be named there. */
	public record Turret(int rounds, boolean aims, boolean empty, long health, long full, boolean only, List<Integer> first, List<Integer> foes) {
		static Turret read(Bytes.In in) {
			return new Turret(in.i32(), in.bool(), in.bool(), in.i64(), in.i64(), in.bool(), in.list(Bytes.In::u16), in.list(Bytes.In::u16));
		}
	}

	/**
	 * Of a hub or landing pad. {@code place} is where it is, -1 on the way; {@code waiting} has arrived and found no room. A hub has a
	 * {@code pad} if one of its side stands below.
	 */
	public record Dock(boolean hub, int place, List<Requests.Section> sections, List<Requests.Filter> waiting, boolean pad) {
		static Dock read(Bytes.In in) {
			return new Dock(in.bool(), in.id16(), in.list(Requests.Section::readDock), in.list(i -> {
				int key = i.i32();
				return new Requests.Filter(key & 0xFFFF, key >> 16 & 0xFF, i.i32(), Requests.NO_MAX);
			}), in.bool());
		}
	}

	/**
	 * The platform a hub is of. {@code place} is where it is, -1 on the way {@code ahead}, of which {@code done} in 1/2^32 is
	 * behind it; {@code speed} in 1/2^32 of a distance unit a tick; {@code current} is a row of its orders.
	 */
	public record Ship(int id, String name, int state, boolean paused, int place, int ahead, long done, long speed, long mass, long thrust, int current,
			Schedule schedule) {
		public static final List<String> STATES = List.of("Waiting", "About to leave", "On its way", "Paused", "No orders", "No way there", "No thrust",
				"Not built yet", "Asked for", "Coming up");
		public static final int NO_WAY = 5;
		public static final int NO_THRUST = 6;

		static Ship read(Bytes.In in) {
			return new Ship(in.i32(), in.string(), in.u8(), in.bool(), in.id16(), in.id16(), Integer.toUnsignedLong(in.i32()), in.i64(), in.i64(), in.i64(), in.i32(),
					Schedule.readPlatform(in));
		}
	}

	/** {@code chunks} are those it takes, unless it takes {@code any}. */
	public record Collector(int arms, int out, boolean any, List<Integer> chunks) {
		static Collector read(Bytes.In in) {
			return new Collector(in.i32(), in.i32(), in.bool(), in.list(Bytes.In::u16));
		}
	}

	public record Beacon(boolean powered, List<Integer> machines) {
		static Beacon read(Bytes.In in) {
			return new Beacon(in.bool(), in.list(Bytes.In::i32));
		}
	}
}
