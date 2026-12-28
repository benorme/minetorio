package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.world.Scale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import net.minecraft.core.BlockPos;
import net.minecraft.util.Util;
import org.jspecify.annotations.Nullable;

/**
 * Which entity covers a tile, for chunk meshing threads. Sim chunks are read on
 * first use and dropped when an event touches them. An event is only seen after
 * its tick, and dropping a chunk also drops a read in progress, so what stays
 * here is never older than the last event.
 */
public final class StaticCache {
	private record Key(int surface, int cx, int cz) {
	}

	private final SimClient sim;
	/** Futures, so that dropping a chunk never waits for one being read. */
	private final ConcurrentHashMap<Key, CompletableFuture<SimClient.Statics>> chunks = new ConcurrentHashMap<>();
	private final AtomicInteger version = new AtomicInteger();

	StaticCache(SimClient sim) {
		this.sim = sim;
	}

	/** Waits for the core if need be: for meshing threads. */
	public SimClient.Statics chunk(int surface, int cx, int cz) {
		Key key = new Key(surface, cx, cz);
		CompletableFuture<SimClient.Statics> found = this.chunks.get(key);

		if (found == null) {
			CompletableFuture<SimClient.Statics> mine = new CompletableFuture<>();
			found = this.chunks.putIfAbsent(key, mine);

			if (found == null) {
				found = mine;

				try {
					mine.complete(this.sim.chunk(surface, cx, cz));
				} catch (RuntimeException e) {
					this.chunks.remove(key, mine);
					mine.completeExceptionally(e);
				}
			}
		}

		return found.join();
	}

	/**
	 * What is at hand, or null: for the render thread, which must not wait. What
	 * is missing is fetched, and {@link #version} changes when it is there.
	 */
	public SimClient.@Nullable Statics peek(int surface, int cx, int cz) {
		CompletableFuture<SimClient.Statics> found = this.chunks.get(new Key(surface, cx, cz));

		if (found == null) {
			Util.backgroundExecutor().execute(() -> {
				chunk(surface, cx, cz);
				this.version.incrementAndGet();
			});
		} else if (found.isDone() && !found.isCompletedExceptionally()) {
			return found.join();
		}

		return null;
	}

	public ChunkData.@Nullable Entity at(int surface, int x, int z) {
		return at(chunk(surface, x >> 5, z >> 5), x, z);
	}

	/** The entity a block belongs to; null too while the chunk is not at hand. */
	public ChunkData.@Nullable Entity peekAt(int surface, BlockPos block) {
		return peekAt(surface, Scale.tile(block.getX()), Scale.tile(block.getZ()));
	}

	private static ChunkData.@Nullable Entity at(SimClient.Statics s, int x, int z) {
		int i = s.coverage()[ChunkData.index(x, z)];
		return i == 0 ? null : s.entities()[i - 1];
	}

	/** Like {@link #at}, but null too while the chunk is not at hand. */
	public ChunkData.@Nullable Entity peekAt(int surface, int x, int z) {
		SimClient.Statics s = peek(surface, x >> 5, z >> 5);
		return s == null ? null : at(s, x, z);
	}

	/** The resource lying on a tile, or -1. */
	public int ore(int surface, int x, int z) {
		return chunk(surface, x >> 5, z >> 5).ore()[ChunkData.index(x, z)] - 1;
	}

	/** Changes whenever anything read from here may have. */
	public int version() {
		return this.version.get();
	}

	void invalidate(int surface, int minX, int minZ, int maxX, int maxZ) {
		for (int cz = minZ >> 5; cz <= maxZ >> 5; cz++) {
			for (int cx = minX >> 5; cx <= maxX >> 5; cx++) {
				this.chunks.remove(new Key(surface, cx, cz));
			}
		}

		this.version.incrementAndGet();
	}
}
