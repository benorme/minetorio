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

		if (p == null || event.surface() >= Surfaces.POOL) {
			return;
		}

		ChunkData.Entity e = event.entity();
		int x0 = e.minX(p);
		int z0 = e.minZ(p);

		for (int cz = z0 >> 4; cz <= (z0 + e.depth(p) - 1) >> 4; cz++) {
			for (int cx = x0 >> 4; cx <= (x0 + e.width(p) - 1) >> 4; cx++) {
				this.dirty.get(event.surface()).add(ChunkPos.pack(cx, cz));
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
		Tiles tiles = new Tiles(this.host.chunk(surface, x0 >> 5, z0 >> 5), this.host.protos());
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int z = z0; z < z0 + 16; z++) {
			for (int x = x0; x < x0 + 16; x++) {
				set(level, chunk, pos.set(x, Surfaces.GROUND_Y, z), tiles.ground(x, z));
				BlockState part = AIR;

				for (int up = 0; up < Volume.LEVELS; up++) {
					part = part == null ? null : tiles.part(x, up, z);
					set(level, chunk, pos.set(x, Surfaces.PART_Y + up, z), part == null ? AIR : part);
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
