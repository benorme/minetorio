package dev.throughput.client;

import dev.throughput.nat.ChunkData;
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

	private final SimClient sim;
	private final ConcurrentHashMap<Key, SimClient.Statics> chunks = new ConcurrentHashMap<>();
	private volatile int version;

	StaticCache(SimClient sim) {
		this.sim = sim;
	}

	private SimClient.Statics chunk(int surface, int cx, int cz) {
		Key key = new Key(surface, cx, cz);
		SimClient.Statics s = this.chunks.get(key);
		return s != null ? s : this.chunks.computeIfAbsent(key, k -> this.sim.chunk(k.surface, k.cx, k.cz));
	}

	public ChunkData.@Nullable Entity at(int surface, int x, int z) {
		SimClient.Statics s = chunk(surface, x >> 5, z >> 5);
		int i = s.coverage()[ChunkData.index(x, z)];
		return i == 0 ? null : s.entities()[i - 1];
	}

	/** The resource lying on a tile, or -1. */
	public int ore(int surface, int x, int z) {
		return chunk(surface, x >> 5, z >> 5).ore()[ChunkData.index(x, z)] - 1;
	}

	/** Static entities of a sim chunk; ones on a border appear in each chunk. */
	public ChunkData.Entity[] entities(int surface, int cx, int cz) {
		return chunk(surface, cx, cz).entities();
	}

	/** Changes whenever anything read from here may have. Client thread. */
	public int version() {
		return this.version;
	}

	void invalidate(int surface, int minX, int minZ, int maxX, int maxZ) {
		for (int cz = minZ >> 5; cz <= maxZ >> 5; cz++) {
			for (int cx = minX >> 5; cx <= maxX >> 5; cx++) {
				this.chunks.remove(new Key(surface, cx, cz));
			}
		}

		this.version++;
	}
}
