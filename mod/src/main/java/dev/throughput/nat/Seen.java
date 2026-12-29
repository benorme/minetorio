package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.util.HashMap;
import java.util.Map;

/** The sim chunks of a surface that a force has seen, a bit for each, in regions of 32 by 32. */
public final class Seen {
	private static final ValueLayout.OfInt I32 = ValueLayout.JAVA_INT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
	private static final int BYTES = 8 + 4 * Layout.SEEN_REGION;
	private final Map<Long, int[]> regions = new HashMap<>();

	private Seen() {
	}

	static Seen parse(MemorySegment s) {
		Seen seen = new Seen();

		for (long at = 0; at < s.byteSize(); at += BYTES) {
			seen.regions.put(key(s.get(I32, at), s.get(I32, at + 4)), s.asSlice(at + 8, BYTES - 8).toArray(I32));
		}

		return seen;
	}

	private static long key(int x, int z) {
		return (long) x << 32 | z & 0xFFFFFFFFL;
	}

	public boolean has(int cx, int cz) {
		int[] rows = this.regions.get(key(Math.floorDiv(cx, Layout.SEEN_REGION), Math.floorDiv(cz, Layout.SEEN_REGION)));
		return rows != null && (rows[Math.floorMod(cz, Layout.SEEN_REGION)] >>> Math.floorMod(cx, Layout.SEEN_REGION) & 1) == 1;
	}

	public interface Each {
		void at(int cx, int cz);
	}

	public void forEach(Each f) {
		this.regions.forEach((k, rows) -> {
			for (int i = 0; i < rows.length * Integer.SIZE; i++) {
				if ((rows[i / Integer.SIZE] >>> i % Integer.SIZE & 1) == 1) {
					f.at((int) (k >> 32) * Layout.SEEN_REGION + i % Integer.SIZE, (int) (long) k * Layout.SEEN_REGION + i / Integer.SIZE);
				}
			}
		});
	}

	public int count() {
		return this.regions.values().stream().flatMapToInt(java.util.Arrays::stream).map(Integer::bitCount).sum();
	}
}
