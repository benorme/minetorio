package dev.throughput.nat;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

/**
 * What a requester or buffer chest asks robots for, as {@code robots.rs} saves it, or a hub or landing pad rockets and platforms,
 * as {@code space.rs} does. Mutable, like {@link Circuit}.
 */
public final class Requests {
	/** A {@link Filter#max} of none. */
	public static final int NO_MAX = -1;
	/** A {@link Section#multiplier} of one. */
	public static final int ONE = 1 << 16;

	private Requests() {
	}

	public static final class Filter {
		public int item;
		public int quality;
		public int min;
		/** Unsigned; more than this goes to the trash. */
		public int max = NO_MAX;
		// Of hubs and landing pads: the smallest delivery, 0 for the usual; the one place it may come from, or -1; and who may bring it.
		public int load;
		public int from = -1;
		public boolean rockets = true;
		public boolean platforms;

		public Filter(int item, int quality, int min, int max) {
			this.item = item;
			this.quality = quality;
			this.min = min;
			this.max = max;
		}

		static Filter read(Bytes.In in) {
			return new Filter(in.u16(), in.u8(), in.i32(), in.i32());
		}

		void write(Bytes.Out out) {
			out.u16(this.item).u8(this.quality).i32(this.min).i32(this.max);
		}

		static Filter readDock(Bytes.In in) {
			int key = in.i32();
			Filter f = new Filter(key & 0xFFFF, key >> 16 & 0xFF, in.i32(), NO_MAX);
			f.load = in.i32();
			f.from = in.id16();
			f.rockets = in.bool();
			f.platforms = in.bool();
			return f;
		}

		void writeDock(Bytes.Out out) {
			out.i32(this.quality << 16 | this.item).i32(this.min).i32(this.load).u16(this.from).bool(this.rockets).bool(this.platforms);
		}
	}

	public static final class Section {
		public boolean active = true;
		public int multiplier = ONE;
		/** Sections of one name share their filters; empty for one of its own. */
		public String group = "";
		public List<Filter> filters = new ArrayList<>();

		public static Section read(Bytes.In in) {
			return read(in, Filter::read);
		}

		static Section readDock(Bytes.In in) {
			return read(in, Filter::readDock);
		}

		private static Section read(Bytes.In in, Function<Bytes.In, Filter> filter) {
			Section s = new Section();
			s.active = in.bool();
			s.multiplier = in.i32();
			s.group = in.string();
			s.filters = in.list(filter);
			return s;
		}

		public void write(Bytes.Out out) {
			out.bool(this.active).i32(this.multiplier).string(this.group).list(this.filters, Filter::write);
		}

		public void writeDock(Bytes.Out out) {
			out.bool(this.active).i32(this.multiplier).string(this.group).list(this.filters, Filter::writeDock);
		}
	}

	public static final class Rules {
		public boolean fromBuffers;
		public boolean exact;
		public boolean trashUnrequested;

		static Rules read(Bytes.In in) {
			Rules r = new Rules();
			r.fromBuffers = in.bool();
			r.exact = in.bool();
			r.trashUnrequested = in.bool();
			return r;
		}

		public void write(Bytes.Out out) {
			out.bool(this.fromBuffers).bool(this.exact).bool(this.trashUnrequested);
		}
	}
}
