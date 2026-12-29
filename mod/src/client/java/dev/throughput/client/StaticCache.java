package dev.throughput.client;

import dev.throughput.client.render.OreField;
import dev.throughput.nat.ChunkData;
import dev.throughput.world.Scale;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;
import net.minecraft.client.Minecraft;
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
	/** What was true of chunks that an event has dropped, until they are read again. */
	private final ConcurrentHashMap<Key, SimClient.Statics> before = new ConcurrentHashMap<>();
	private final AtomicInteger version = new AtomicInteger();
	/** Chunks with ore, in the order in which they are looked at again, and which those are. */
	private final ConcurrentLinkedQueue<Key> mined = new ConcurrentLinkedQueue<>();
	private final Set<Key> watched = ConcurrentHashMap.newKeySet();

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
					SimClient.Statics s = this.sim.chunk(surface, cx, cz);
					mine.complete(s);

					// Not if it has been dropped again meanwhile.
					if (this.chunks.get(key) == mine) {
						this.before.remove(key);
					}

					if (s.left() != null && this.watched.add(key)) {
						this.mined.add(key);
					}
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

	/**
	 * Like {@link #peek}, but while a chunk is being read again after an event, what was true before it. For whoever
	 * keeps in mind what they have asked for, and must not take a chunk that is just being read for an empty one.
	 */
	public SimClient.@Nullable Statics latest(int surface, int cx, int cz) {
		// First, for reading takes it away once the new one is there.
		SimClient.Statics old = this.before.get(new Key(surface, cx, cz));
		SimClient.Statics now = peek(surface, cx, cz);
		return now != null ? now : old;
	}

	public ChunkData.@Nullable Entity at(int surface, int x, int z) {
		return at(chunk(surface, x >> 5, z >> 5), x, z);
	}

	/** The entity a block belongs to; null too while the chunk is not at hand. */
	public ChunkData.@Nullable Entity peekAt(int surface, BlockPos block) {
		return peekAt(surface, Scale.tile(block.getX()), Scale.tile(block.getZ()));
	}

	static ChunkData.@Nullable Entity at(SimClient.Statics s, int x, int z) {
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

	/** Told on the client thread of a chunk of the game's, in its own count, in which ore looks different now. */
	interface Dwindled {
		void at(int surface, int chunkX, int chunkZ);
	}

	/**
	 * Looks at one more chunk with ore, aside. The core tells of a tile only when it is
	 * used up, and how rich one looks changes over many minutes, so it does to go round.
	 */
	void dwindle(Dwindled told) {
		Key key = this.mined.poll();
		CompletableFuture<SimClient.Statics> found = key == null ? null : this.chunks.get(key);

		if (found == null) {
			if (key != null) {
				this.watched.remove(key);
			}

			return;
		}

		Util.backgroundExecutor().execute(() -> {
			try {
				SimClient.Statics old = found.join();
				SimClient.Statics now = this.sim.fresh(key.surface, key.cx, key.cz);
				int changed = this.sim.protos() == null ? 0 : OreField.changed(this.sim.protos(), old, now);

				// Fails if an event has dropped it meanwhile, and then the next one to need it reads it.
				if (changed != 0 && this.chunks.replace(key, found, CompletableFuture.completedFuture(now))) {
					this.version.incrementAndGet();
					Minecraft.getInstance().execute(() -> {
						for (int i = 0; i < 16; i++) {
							if ((changed >> i & 1) != 0) {
								told.at(key.surface, key.cx * 4 + i % 4, key.cz * 4 + i / 4);
							}
						}
					});
				}

				this.mined.add(key);
			} catch (RuntimeException e) {
				// The sim has closed, or reading it failed as it will for whoever needs it next.
				this.watched.remove(key);
			}
		});
	}

	void invalidate(int surface, int minX, int minZ, int maxX, int maxZ) {
		for (int cz = minZ >> 5; cz <= maxZ >> 5; cz++) {
			for (int cx = minX >> 5; cx <= maxX >> 5; cx++) {
				Key key = new Key(surface, cx, cz);
				CompletableFuture<SimClient.Statics> was = this.chunks.get(key);

				// Kept before it is dropped, so that at no moment there is neither.
				if (was != null && was.isDone() && !was.isCompletedExceptionally()) {
					this.before.put(key, was.join());
				}

				this.chunks.remove(key);
			}
		}

		this.version.incrementAndGet();
	}
}
