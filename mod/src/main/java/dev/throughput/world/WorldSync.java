package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import it.unimi.dsi.fastutil.longs.LongIterator;
import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import it.unimi.dsi.fastutil.longs.LongSet;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;

/**
 * Keeps blocks in step with the sim. The sim is the truth, so there is one
 * operation: compare a Minecraft chunk with the sim and fix what differs.
 * Entity events mark the chunks they touch, and a chunk is marked when it
 * loads, which covers everything that changed while it was unloaded.
 */
public final class WorldSync {
	private static final int FLAGS = Block.UPDATE_CLIENTS | Block.UPDATE_KNOWN_SHAPE | Block.UPDATE_SUPPRESS_DROPS;
	/** Spreads the work after a teleport or a reopen over several ticks. */
	private static final int CHUNKS_PER_TICK = 64;

	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final MinecraftServer server;
	private final SimHost host;
	private final List<LongSet> dirty = new ArrayList<>();

	public WorldSync(MinecraftServer server, SimHost host) {
		this.server = server;
		this.host = host;

		for (int i = 0; i < Surfaces.POOL; i++) {
			this.dirty.add(new LongOpenHashSet());
		}
	}

	public void markLoaded(int surface, ChunkPos pos) {
		this.dirty.get(surface).add(pos.pack());
	}

	public void markAllLoaded() {
		for (int i = 0; i < Surfaces.POOL; i++) {
			ServerLevel level = this.server.getLevel(Surfaces.dimension(i));

			if (level != null) {
				LongSet set = this.dirty.get(i);
				level.getChunkSource().chunkMap.forEachReadyToSendChunk(c -> set.add(c.getPos().pack()));
			}
		}
	}

	public void onEntity(SimEvent.EntityEvent event) {
		Protos.EntityProto p = this.host.protos().entity(event.entity().proto());

		if (p == null) {
			return;
		}

		ChunkData.Entity e = event.entity();
		markTiles(event.surface(), e.minX(p), e.minZ(p), e.width(p), e.depth(p));
	}

	/** Marks every chunk that a rectangle of tiles lies in. */
	public void markTiles(int surface, int x, int z, int width, int depth) {
		if (surface >= Surfaces.POOL) {
			return;
		}

		for (int cz = Scale.gameChunk(z); cz <= Scale.gameChunk(z + depth - 1); cz++) {
			for (int cx = Scale.gameChunk(x); cx <= Scale.gameChunk(x + width - 1); cx++) {
				this.dirty.get(surface).add(ChunkPos.pack(cx, cz));
			}
		}
	}

	public void flush() {
		int budget = CHUNKS_PER_TICK;

		for (int surface = 0; surface < Surfaces.POOL; surface++) {
			ServerLevel level = this.server.getLevel(Surfaces.dimension(surface));
			LongIterator it = this.dirty.get(surface).iterator();

			while (it.hasNext() && budget-- > 0) {
				long key = it.nextLong();
				it.remove();
				LevelChunk chunk = level == null ? null : level.getChunkSource().getChunkNow(ChunkPos.getX(key), ChunkPos.getZ(key));

				// Not loaded: it is marked again when it loads.
				if (chunk != null) {
					reconcile(surface, level, chunk);
				}
			}
		}
	}

	private void reconcile(int surface, ServerLevel level, LevelChunk chunk) {
		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		Tiles tiles = this.host.chunk(surface, Scale.chunk(x0), Scale.chunk(z0));
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		BlockState[] stack = new BlockState[Volume.LEVELS];
		// Above this nothing stands yet, so there is nothing to clear away.
		int most = Volume.LEVELS;

		while (most > 0 && chunk.getSection(chunk.getSectionIndex(Surfaces.PART_Y + most - 1)).hasOnlyAir()) {
			most--;
		}

		for (int z = z0; z < z0 + Scale.GAME_CHUNK; z++) {
			for (int x = x0; x < x0 + Scale.GAME_CHUNK; x++) {
				set(level, chunk, pos.set(x, Surfaces.GROUND_Y, z), tiles.ground(x, z));
				int n = tiles.stack(x, z, stack);

				for (int up = 0; up < Math.max(n, most); up++) {
					set(level, chunk, pos.set(x, Surfaces.PART_Y + up, z), up < n ? stack[up] : AIR);
				}
			}
		}
	}

	private static void set(ServerLevel level, LevelChunk chunk, BlockPos pos, BlockState want) {
		if (chunk.getBlockState(pos) != want) {
			level.setBlock(pos, want, FLAGS);
		}
	}
}
