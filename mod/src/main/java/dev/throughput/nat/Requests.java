package dev.throughput.nat;

import java.util.ArrayList;
import java.util.List;

/** What a requester or buffer chest asks robots for, as {@code robots.rs} saves it. Mutable, like {@link Circuit}. */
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
	}

	public static final class Section {
		public boolean active = true;
		public int multiplier = ONE;
		/** Sections of one name share their filters; empty for one of its own. */
		public String group = "";
		public List<Filter> filters = new ArrayList<>();

		public static Section read(Bytes.In in) {
			Section s = new Section();
			s.active = in.bool();
			s.multiplier = in.i32();
			s.group = in.string();
			s.filters = in.list(Filter::read);
			return s;
		}

		public void write(Bytes.Out out) {
			out.bool(this.active).i32(this.multiplier).string(this.group).list(this.filters, Filter::write);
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
