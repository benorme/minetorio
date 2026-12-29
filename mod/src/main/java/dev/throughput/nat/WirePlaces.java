package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.ArrayList;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * Where a machine takes a wire of one kind, and what a click there would do, as the core has it. {@code toPoles} and
 * {@code toRest} say how far a wire from where it has begun can go, in 1/256 tile: from its middle to that of a pole, and from its
 * edges to those of anything else.
 */
public record WirePlaces(int toPoles, int toRest, List<Place> places) {
	/** One of them, in 1/256 tile: the part of the machine's tiles that stands for it. {@code from}: a {@code Layout.WIRING_*} for each end of the other. */
	public record Place(int side, int from0, int from1, int x, int z, int w, int d) {
		public int from(int end) {
			return end == 0 ? this.from0 : this.from1;
		}

		/** How far a point is from it, squared, in tiles. */
		double off(double px, double pz) {
			double dx = Math.max(0, Math.max(this.x / 256.0 - px, px - (this.x + this.w) / 256.0));
			double dz = Math.max(0, Math.max(this.z / 256.0 - pz, pz - (this.z + this.d) / 256.0));
			return dx * dx + dz * dz;
		}
	}

	static WirePlaces parse(MemorySegment s) {
		int n = s.get(Layout.I32, 8);
		List<Place> places = new ArrayList<>(n);

		for (int i = 0, o = Layout.WIRING_HEADER; i < n; i++, o += Layout.WIRING_PLACE) {
			places.add(new Place(s.get(ValueLayout.JAVA_BYTE, o), s.get(ValueLayout.JAVA_BYTE, o + 1), s.get(ValueLayout.JAVA_BYTE, o + 2), s.get(Layout.I32, o + 4), s.get(Layout.I32, o + 8),
					s.get(Layout.I32, o + 12), s.get(Layout.I32, o + 16)));
		}

		return new WirePlaces(s.get(Layout.I32, 0), s.get(Layout.I32, 4), List.copyOf(places));
	}

	/** The one pointed at, at a place in tiles; null if it takes no such wire at all. */
	public @Nullable Place at(double x, double z) {
		Place best = null;

		for (Place p : this.places) {
			if (best == null || p.off(x, z) < best.off(x, z)) {
				best = p;
			}
		}

		return best;
	}

	public @Nullable Place side(int side) {
		for (Place p : this.places) {
			if (p.side == side) {
				return p;
			}
		}

		return null;
	}
}
