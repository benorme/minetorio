package dev.throughput.nat;

import java.util.ArrayList;
import java.util.List;

/**
 * Circuit settings as {@code tp-circuit} and {@code tp-sim}'s {@code control.rs}
 * save them. Plain mutable data: an editor reads a fresh copy, changes it and
 * sends it whole. Signals are ids of {@link Protos#signals}, or one of the four
 * below.
 */
public final class Circuit {
	public static final int NO_SIGNAL = -1;
	public static final int EACH = -2;
	public static final int ANYTHING = -3;
	public static final int EVERYTHING = -4;

	/** Wire sets, a bit per colour. */
	public static final int RED = 1;
	public static final int GREEN = 2;
	public static final int BOTH = 3;

	/** Comparisons in wire order. */
	public static final List<String> CMP = List.of("<", ">", "=", "\u2265", "\u2264", "\u2260");
	/** Operations in wire order. */
	public static final List<String> OPS = List.of("*", "/", "+", "-", "%", "^", "<<", ">>", "AND", "OR", "XOR");

	/** {@link Control#reads}. */
	public static final int READ_CONTENTS = 1;
	public static final int READ_PULSE = 1 << 1;
	public static final int READ_WHOLE_BELT = 1 << 2;
	public static final int READ_EMPTY_SLOTS = 1 << 3;
	public static final int READ_TEMPERATURE = 1 << 4;
	public static final int READ_NETWORK = 1 << 12;
	/** {@link Control#sets}. */
	public static final int SET_FILTERS = 1;
	public static final int SET_HAND_SIZE = 1 << 1;

	/** {@code Device} kinds, by prototype. */
	public static final int CONSTANT = 0;
	public static final int ARITHMETIC = 1;
	public static final int DECIDER = 2;
	public static final int SELECTOR = 3;
	public static final int LAMP = 4;
	public static final int SWITCH = 5;
	public static final int SPEAKER = 6;
	public static final int PANEL = 7;

	private Circuit() {
	}

	/** A signal on some wires, or a constant where there is no signal. */
	public static final class Operand {
		public int signal;
		public int constant;
		public int nets;

		public Operand(int signal, int constant, int nets) {
			this.signal = signal;
			this.constant = constant;
			this.nets = nets;
		}

		static Operand read(Bytes.In in) {
			return new Operand(in.i32(), in.i32(), in.u8());
		}

		void write(Bytes.Out out) {
			out.i32(this.signal).i32(this.constant).u8(this.nets);
		}
	}

	/** Never true without a first signal. */
	public static final class Condition {
		public Operand first = new Operand(NO_SIGNAL, 0, BOTH);
		public int cmp;
		public Operand second = new Operand(NO_SIGNAL, 0, BOTH);

		public Condition() {
		}

		public Condition(Operand first, int cmp, Operand second) {
			this.first = first;
			this.cmp = cmp;
			this.second = second;
		}

		static Condition read(Bytes.In in) {
			return new Condition(Operand.read(in), in.u8(), Operand.read(in));
		}

		void write(Bytes.Out out) {
			this.first.write(out);
			out.u8(this.cmp);
			this.second.write(out);
		}
	}

	/** How anything but a combinator reads and writes its wires. */
	public static final class Control {
		public boolean gated;
		public Condition when = new Condition();
		public int input = BOTH;
		public int output = BOTH;
		public int reads;
		public int sets;
		public int[] signals = {NO_SIGNAL, NO_SIGNAL, NO_SIGNAL, NO_SIGNAL};
		public List<Condition> sides = new ArrayList<>();

		public static Control read(Bytes.In in) {
			Control c = new Control();
			c.gated = in.bool();
			c.when = Condition.read(in);
			c.input = in.u8();
			c.output = in.u8();
			c.reads = in.i32();
			c.sets = in.u8();

			for (int i = 0; i < 4; i++) {
				c.signals[i] = in.i32();
			}

			c.sides = in.list(Condition::read);
			return c;
		}

		public void write(Bytes.Out out) {
			out.bool(this.gated);
			this.when.write(out);
			out.u8(this.input).u8(this.output).i32(this.reads).u8(this.sets);

			for (int s : this.signals) {
				out.i32(s);
			}

			out.list(this.sides, Condition::write);
		}
	}

	public static final class Value {
		public int signal;
		public int value;

		public Value(int signal, int value) {
			this.signal = signal;
			this.value = value;
		}

		static Value read(Bytes.In in) {
			return new Value(in.i32(), in.i32());
		}

		void write(Bytes.Out out) {
			out.i32(this.signal).i32(this.value);
		}
	}

	/** A group of constant signals. */
	public static final class Section {
		public boolean active = true;
		public List<Value> values = new ArrayList<>();

		static Section read(Bytes.In in) {
			Section s = new Section();
			s.active = in.bool();
			s.values = in.list(Value::read);
			return s;
		}

		void write(Bytes.Out out) {
			out.bool(this.active).list(this.values, Value::write);
		}
	}

	/** {@code and} joins it to the one before; "and" binds tighter than "or". */
	public static final class Test {
		public boolean and;
		public Condition when = new Condition();

		static Test read(Bytes.In in) {
			Test t = new Test();
			t.and = in.bool();
			t.when = Condition.read(in);
			return t;
		}

		void write(Bytes.Out out) {
			out.bool(this.and);
			this.when.write(out);
		}
	}

	/** Puts out the input's value if {@code copy}, else the constant. */
	public static final class Output {
		public int signal = NO_SIGNAL;
		public boolean copy = true;
		public int constant = 1;
		public int nets = BOTH;

		static Output read(Bytes.In in) {
			Output o = new Output();
			o.signal = in.i32();
			o.copy = in.bool();
			o.constant = in.i32();
			o.nets = in.u8();
			return o;
		}

		void write(Bytes.Out out) {
			out.i32(this.signal).bool(this.copy).i32(this.constant).u8(this.nets);
		}
	}

	/** What a combinator does. {@code kind()} is that of the device. */
	public sealed interface Params {
		int kind();

		void write(Bytes.Out out);

		static Params read(Bytes.In in) {
			int kind = in.u8();
			return switch (kind) {
			case CONSTANT -> {
				Constant c = new Constant();
				c.enabled = in.bool();
				c.sections = in.list(Section::read);
				yield c;
			}
			case ARITHMETIC -> {
				Arithmetic a = new Arithmetic();
				a.first = Operand.read(in);
				a.op = in.u8();
				a.second = Operand.read(in);
				a.output = in.i32();
				yield a;
			}
			case DECIDER -> {
				Decider d = new Decider();
				d.tests = in.list(Test::read);
				d.outputs = in.list(Output::read);
				d.otherwise = in.list(Output::read);
				yield d;
			}
			case SELECTOR -> Selector.read(in);
			default -> throw new IllegalArgumentException("combinator kind " + kind);
			};
		}
	}

	public static final class Constant implements Params {
		public boolean enabled = true;
		public List<Section> sections = new ArrayList<>();

		@Override
		public int kind() {
			return CONSTANT;
		}

		@Override
		public void write(Bytes.Out out) {
			out.u8(CONSTANT).bool(this.enabled).list(this.sections, Section::write);
		}
	}

	public static final class Arithmetic implements Params {
		public Operand first = new Operand(NO_SIGNAL, 0, BOTH);
		public int op;
		public Operand second = new Operand(NO_SIGNAL, 0, BOTH);
		public int output = NO_SIGNAL;

		@Override
		public int kind() {
			return ARITHMETIC;
		}

		@Override
		public void write(Bytes.Out out) {
			out.u8(ARITHMETIC);
			this.first.write(out);
			out.u8(this.op);
			this.second.write(out);
			out.i32(this.output);
		}
	}

	public static final class Decider implements Params {
		public List<Test> tests = new ArrayList<>();
		public List<Output> outputs = new ArrayList<>();
		public List<Output> otherwise = new ArrayList<>();

		@Override
		public int kind() {
			return DECIDER;
		}

		@Override
		public void write(Bytes.Out out) {
			out.u8(DECIDER).list(this.tests, Test::write).list(this.outputs, Output::write).list(this.otherwise, Output::write);
		}
	}

	/** Which fields count depends on {@code mode}, in the order of {@link #MODES}. */
	public static final class Selector implements Params {
		public static final List<String> MODES = List.of("Pick by rank", "Count signals", "Random signal", "Stack size", "Rocket capacity",
				"Filter by quality", "Set quality", "Best quality", "Clock");
		public static final int PICK = 0;
		public static final int COUNT = 1;
		public static final int RANDOM = 2;
		public static final int STACK_SIZE = 3;
		public static final int ROCKET_CAPACITY = 4;
		public static final int QUALITY_FILTER = 5;
		public static final int QUALITY_SET = 6;
		public static final int QUALITY_BEST = 7;
		public static final int CLOCK = 8;

		public int mode;
		/** Pick: largest first. Best quality: the highest. */
		public boolean high = true;
		public Operand index = new Operand(NO_SIGNAL, 0, BOTH);
		public int cmp = 2;
		public int interval = 60;
		/** 255 for any. */
		public int quality = 255;
		/** Set quality: the quality of this signal base rather than {@code quality}. */
		public boolean qualityFromSignal;
		public int qualityBase;
		/** Count and set quality use the first; the clock all three. */
		public int[] signals = {NO_SIGNAL, NO_SIGNAL, NO_SIGNAL};

		static Selector read(Bytes.In in) {
			Selector s = new Selector();
			s.mode = in.u8();

			switch (s.mode) {
			case PICK -> {
				s.high = in.bool();
				s.index = Operand.read(in);
				s.cmp = in.u8();
			}
			case COUNT -> s.signals[0] = in.i32();
			case RANDOM -> s.interval = in.i32();
			case STACK_SIZE, ROCKET_CAPACITY -> {
			}
			case QUALITY_FILTER -> {
				s.cmp = in.u8();
				s.quality = in.u8();
			}
			case QUALITY_SET -> {
				s.qualityFromSignal = in.bool();

				if (s.qualityFromSignal) {
					s.qualityBase = in.i32();
				} else {
					s.quality = in.u8();
				}

				s.signals[0] = in.i32();
			}
			case QUALITY_BEST -> s.high = in.bool();
			case CLOCK -> {
				for (int i = 0; i < 3; i++) {
					s.signals[i] = in.i32();
				}
			}
			default -> throw new IllegalArgumentException("selector mode " + s.mode);
			}

			return s;
		}

		@Override
		public int kind() {
			return SELECTOR;
		}

		@Override
		public void write(Bytes.Out out) {
			out.u8(SELECTOR).u8(this.mode);

			switch (this.mode) {
			case PICK -> {
				out.bool(this.high);
				this.index.write(out);
				out.u8(this.cmp);
			}
			case COUNT -> out.i32(this.signals[0]);
			case RANDOM -> out.i32(this.interval);
			case QUALITY_FILTER -> out.u8(this.cmp).u8(this.quality);
			case QUALITY_SET -> {
				out.bool(this.qualityFromSignal);

				if (this.qualityFromSignal) {
					out.i32(this.qualityBase);
				} else {
					out.u8(this.quality);
				}

				out.i32(this.signals[0]);
			}
			case QUALITY_BEST -> out.bool(this.high);
			case CLOCK -> out.i32(this.signals[0]).i32(this.signals[1]).i32(this.signals[2]);
			default -> {
			}
			}
		}
	}

	/** Settings of lamps, switches, speakers and panels besides their {@link Control}. */
	public sealed interface Device {
		void write(Bytes.Out out);

		static Device read(Bytes.In in) {
			int kind = in.u8();
			return switch (kind) {
			case 0 -> new Plain();
			case 1 -> {
				Lamp l = new Lamp();
				l.alwaysOn = in.bool();
				l.coloured = in.bool();
				l.mode = in.u8();
				l.colour = in.i32();
				yield l;
			}
			case 2 -> {
				Speaker s = new Speaker();
				s.instrument = in.u16();
				s.note = in.u16();
				s.pitched = in.bool();
				s.stop = in.bool();
				s.polyphony = in.bool();
				s.volume = in.u16();
				s.volumeFrom = in.i32();
				s.reach = in.u8();
				s.alert = in.bool();
				s.onMap = in.bool();
				s.icon = in.i32();
				s.text = in.string();
				yield s;
			}
			case 3 -> {
				Panel p = new Panel();
				p.alwaysShow = in.bool();
				p.onMap = in.bool();
				p.messages = in.list(Message::read);
				yield p;
			}
			case 4 -> {
				Switch s = new Switch();
				s.closed = in.bool();
				yield s;
			}
			default -> throw new IllegalArgumentException("device settings " + kind);
			};
		}
	}

	public static final class Plain implements Device {
		@Override
		public void write(Bytes.Out out) {
			out.u8(0);
		}
	}

	public static final class Lamp implements Device {
		public static final List<String> MODES = List.of("First colour signal", "Red, green, blue", "Packed colour");
		public boolean alwaysOn;
		public boolean coloured;
		public int mode;
		public int colour;

		@Override
		public void write(Bytes.Out out) {
			out.u8(1).bool(this.alwaysOn).bool(this.coloured).u8(this.mode).i32(this.colour);
		}
	}

	public static final class Speaker implements Device {
		public static final List<String> REACH = List.of("Nearby", "Its surface", "Everywhere");
		public int instrument;
		public int note;
		public boolean pitched;
		public boolean stop;
		public boolean polyphony;
		/** Basis points. */
		public int volume;
		public int volumeFrom = NO_SIGNAL;
		public int reach;
		public boolean alert;
		public boolean onMap;
		public int icon = NO_SIGNAL;
		public String text = "";

		@Override
		public void write(Bytes.Out out) {
			out.u8(2).u16(this.instrument).u16(this.note).bool(this.pitched).bool(this.stop).bool(this.polyphony).u16(this.volume)
					.i32(this.volumeFrom).u8(this.reach).bool(this.alert).bool(this.onMap).i32(this.icon).string(this.text);
		}
	}

	public static final class Message {
		public Condition when = new Condition();
		public int icon = NO_SIGNAL;
		public String text = "";

		static Message read(Bytes.In in) {
			Message m = new Message();
			m.when = Condition.read(in);
			m.icon = in.i32();
			m.text = in.string();
			return m;
		}

		void write(Bytes.Out out) {
			this.when.write(out);
			out.i32(this.icon).string(this.text);
		}
	}

	public static final class Panel implements Device {
		public boolean alwaysShow;
		public boolean onMap;
		public List<Message> messages = new ArrayList<>();

		@Override
		public void write(Bytes.Out out) {
			out.u8(3).bool(this.alwaysShow).bool(this.onMap).list(this.messages, Message::write);
		}
	}

	public static final class Switch implements Device {
		public boolean closed;

		@Override
		public void write(Bytes.Out out) {
			out.u8(4).bool(this.closed);
		}
	}
}
