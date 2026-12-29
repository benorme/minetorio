package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import java.util.ArrayList;
import java.util.List;

/** Finds the track that lies somewhere. Client thread. */
public final class Tracks {
	private Tracks() {
	}

	/** The pieces of track round a place, in tiles. */
	public static List<ChunkData.Rail> near(ThroughputClient.View view, double x, double z) {
		List<ChunkData.Rail> near = new ArrayList<>();

		for (int i = 0; i < 4; i++) {
			// Of a piece that lies in several chunks each has it.
			SimClient.Statics s = view.statics().peek(view.surface(), (int) Math.floor(x + (i & 1) * 4 - 2) >> 5, (int) Math.floor(z + (i >> 1) * 4 - 2) >> 5);

			for (ChunkData.Rail r : s == null ? new ChunkData.Rail[0] : s.rails()) {
				if (near.stream().noneMatch(o -> o.entity() == r.entity())) {
					near.add(r);
				}
			}
		}

		return near;
	}
}
