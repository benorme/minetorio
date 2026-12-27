package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import java.util.concurrent.ConcurrentHashMap;
import org.jspecify.annotations.Nullable;

/**
 * Which entity covers a tile, for chunk meshing threads. Sim chunks are read on
 * first use and dropped when an event touches them. An event is only seen after
 * its tick, and removal waits for a fill in progress, so a fill can never
 * leave data behind that is older than the last event.
 */
public final class StaticCache {
	private record Key(int surface, int cx, int cz) {
	}

	private record Entry(ChunkData data, short[] coverage) {
	}

	private final SimClient sim;
	private final ConcurrentHashMap<Key, Entry> chunks = new ConcurrentHashMap<>();

	StaticCache(SimClient sim) {
		this.sim = sim;
	}

	public Protos protos() {
		return this.sim.protos();
	}

	public ChunkData.@Nullable Entity at(int surface, int x, int z) {
		Key key = new Key(surface, x >> 5, z >> 5);
		Entry e = this.chunks.get(key);

		if (e == null) {
			e = this.chunks.computeIfAbsent(key, k -> {
				ChunkData data = this.sim.chunk(k.surface, k.cx, k.cz);
				return new Entry(data, data.coverage(this.sim.protos()));
			});
		}

		int i = e.coverage[ChunkData.index(x, z)];
		return i == 0 ? null : e.data.entities[i - 1];
	}

	/** Static entities of a sim chunk; ones on a border appear in each chunk. */
	public ChunkData.Entity[] entities(int surface, int cx, int cz) {
		at(surface, cx << 5, cz << 5);
		Entry e = this.chunks.get(new Key(surface, cx, cz));
		return e == null ? new ChunkData.Entity[0] : e.data.entities;
	}

	void invalidate(int surface, int minX, int minZ, int maxX, int maxZ) {
		for (int cz = minZ >> 5; cz <= maxZ >> 5; cz++) {
			for (int cx = minX >> 5; cx <= maxX >> 5; cx++) {
				this.chunks.remove(new Key(surface, cx, cz));
			}
		}
	}
}
