package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Finds the track that lies somewhere. Client thread. */
public final class Tracks {
	private Tracks() {
	}

	/** How far a piece may be, in tiles. */
	private static final int ROUND = 4;

	/** The pieces of track round a place, in tiles. */
	public static List<ChunkData.Rail> near(ThroughputClient.View view, double x, double z) {
		List<ChunkData.Rail> near = new ArrayList<>();

		for (int i = 0; i < 4; i++) {
			// Of a piece that lies in several chunks each has it.
			SimClient.Statics s = view.statics().peek(view.surface(), (int) Math.floor(x + (i & 1) * 4 - 2) >> 5, (int) Math.floor(z + (i >> 1) * 4 - 2) >> 5);

			for (ChunkData.Rail r : s == null ? new ChunkData.Rail[0] : s.rails()) {
				if (Math.min(r.ax(), r.bx()) <= (x + ROUND) * 256 && Math.max(r.ax(), r.bx()) >= (x - ROUND) * 256 && Math.min(r.az(), r.bz()) <= (z + ROUND) * 256
						&& Math.max(r.az(), r.bz()) >= (z - ROUND) * 256 && near.stream().noneMatch(o -> o.entity() == r.entity()) && there(view, r)) {
					near.add(r);
				}
			}
		}

		return near;
	}

	/**
	 * Whether a piece that some chunk lists is still there. A chunk lists the track of those beside it as well, but is read again only
	 * when something changes in it or right beside it. So the chunk a piece lies in has the last word, if it is at hand.
	 */
	private static boolean there(ThroughputClient.View view, ChunkData.Rail r) {
		SimClient.Statics s = view.statics().peek(view.surface(), Math.floorDiv(r.ax() + r.bx(), 512) >> 5, Math.floorDiv(r.az() + r.bz(), 512) >> 5);
		return s == null || Arrays.stream(s.rails()).anyMatch(o -> o.entity() == r.entity());
	}
}
