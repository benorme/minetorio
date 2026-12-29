package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import it.unimi.dsi.fastutil.longs.LongIterator;
import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import it.unimi.dsi.fastutil.longs.LongSet;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.network.protocol.game.ClientboundLevelChunkWithLightPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.ThreadedLevelLightEngine;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.VegetationBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import org.jspecify.annotations.Nullable;

/**
 * Keeps blocks in step with the sim. The sim is the truth about machines and
 * about which tile is what, so there is one operation: compare a Minecraft chunk
 * with the sim and fix what differs. What players dig and build beside that is
 * the world's own, and stays. Entity events mark the chunks they touch, and a
 * chunk is marked when it loads, which covers everything that changed while it
 * was unloaded.
 */
public final class WorldSync {
	/** Without placing effects, or water would start to look for somewhere to flow. */
	private static final int FLAGS = Block.UPDATE_CLIENTS | Block.UPDATE_KNOWN_SHAPE | Block.UPDATE_SUPPRESS_DROPS | Block.UPDATE_SKIP_ON_PLACE;
	/** Spreads the work after a teleport or a reopen over several ticks. */
	private static final int CHUNKS_PER_TICK = 64;

	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final MinecraftServer server;
	private final SimHost host;
	private final List<LongSet> dirty = new ArrayList<>();
	/** Per surface, blocks at the height of lakes that have been emptied since the last tick. */
	private final List<LongSet> emptied = new ArrayList<>();
	/** Per surface, tiles where something that is not the sim's has come or gone, and the sim has not been told. */
	private final List<LongSet> touched = new ArrayList<>();
	/**
	 * Tiles the sim has been told of in ordinary worlds, where nobody else tells it of any. Not asked of the
	 * sim each time: of two pumps built in one tick, the second would take the water from the first.
	 */
	private final Map<SimChunk, int[]> shores = new HashMap<>();
	/** More tiles than this are told in several actions. */
	private static final int TOLD_AT_ONCE = 2048;
	private final BlockState[] column = new BlockState[Volume.LEVELS];
	/** Per surface, chunks whose tiles have changed, but nothing that stands on them. */
	private final List<LongSet> grounds = new ArrayList<>();
	/** Per surface, chunks near a shore that has moved. They wait, so that whoever fills a lake in one go has its bed laid again a few times a second and not with every tile. */
	private final List<LongSet> beds = new ArrayList<>();
	private static final int BEDS_EVERY = 5;
	/** Blocks of lake beds a tick may change; what is left has its turn later. */
	private static final int BED_BLOCKS = 6000;
	/** While this puts blocks right, their changes need no putting right. */
	private boolean busy;
	/** In a land that the core makes up: sim chunks it has been asked to open since it runs, and those still to be asked for. */
	private final LongSet asked = new LongOpenHashSet();
	private final LongSet wanted = new LongOpenHashSet();
	/** The core takes no more at once. */
	private static final int ASKED_AT_ONCE = 1024;
	/** Whether there is anything in those lists, so that a tick in which nothing happened looks at none of them. */
	private boolean waiting;

	/** Ore used up while its chunk, which is here again, was not. */
	private final List<Gone> gone = new ArrayList<>();

	private record Gone(ServerLevel level, Spent.Tile tile) {
	}

	private record SimChunk(int surface, int cx, int cz) {
	}

	public WorldSync(MinecraftServer server, SimHost host) {
		this.server = server;
		this.host = host;

		for (int i = 0; i < Surfaces.MOST; i++) {
			this.dirty.add(new LongOpenHashSet());
			this.emptied.add(new LongOpenHashSet());
			this.touched.add(new LongOpenHashSet());
			this.grounds.add(new LongOpenHashSet());
			this.beds.add(new LongOpenHashSet());
		}
	}

	private void mark(int surface, long chunk) {
		this.dirty.get(surface).add(chunk);
		this.waiting = true;
	}

	/** Told of every chunk that loads, in any world. */
	public void loaded(ServerLevel level, ChunkPos pos) {
		int own = Surfaces.of(level);

		if (own >= 0) {
			mark(own, pos.pack());

			if (FactoryLand.wild(own)) {
				want(ChunkPos.pack(Scale.chunk(pos.getMinBlockX()), Scale.chunk(pos.getMinBlockZ())));
			}
		}

		List<Surfaces.Sheet> sheets = Surfaces.in(level);
		sheets.forEach(s -> mark(s.surface(), pos.pack()));

		if (!sheets.isEmpty()) {
			// Not now: the chunk is not in its place yet.
			Spent.of(level).take(pos).forEach(t -> this.gone.add(new Gone(level, t)));
		}
	}

	/** One of the core's chunks is about to be seen. It stays open for good, so once is enough. */
	private void want(long chunk) {
		if (this.asked.add(chunk)) {
			this.wanted.add(chunk);
			this.waiting = true;
		}
	}

	private void open() {
		LongSet some = new LongOpenHashSet();

		for (long chunk : this.wanted) {
			some.add(chunk);

			if (some.size() == ASKED_AT_ONCE) {
				this.host.tell(Action.openChunks(FactoryLand.SURFACE, some));
				some.clear();
			}
		}

		if (!some.isEmpty()) {
			this.host.tell(Action.openChunks(FactoryLand.SURFACE, some));
		}

		this.wanted.clear();
	}

	public void markAllLoaded() {
		for (ServerLevel level : this.server.getAllLevels()) {
			if (Surfaces.shown(level)) {
				level.getChunkSource().chunkMap.forEachReadyToSendChunk(c -> loaded(level, c.getPos()));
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
		if (surface >= Surfaces.MOST) {
			return;
		}

		for (int cz = Scale.gameChunk(z); cz <= Scale.gameChunk(z + depth - 1); cz++) {
			for (int cx = Scale.gameChunk(x); cx <= Scale.gameChunk(x + width - 1); cx++) {
				mark(surface, ChunkPos.pack(cx, cz));
			}
		}
	}

	/** Tiles somewhere in a sim chunk are others now. */
	public void onTiles(int surface, int cx, int cz) {
		if (surface < Surfaces.MOST) {
			chunks(this.grounds.get(surface), cx * Layout.CHUNK, cz * Layout.CHUNK, (cx + 1) * Layout.CHUNK - 1, (cz + 1) * Layout.CHUNK - 1);
		}
	}

	/** Adds the chunks that a rectangle of tiles lies in. */
	private void chunks(LongSet to, int x0, int z0, int x1, int z1) {
		this.waiting = true;

		for (int z = Scale.gameChunk(z0); z <= Scale.gameChunk(z1); z++) {
			for (int x = Scale.gameChunk(x0); x <= Scale.gameChunk(x1); x++) {
				to.add(ChunkPos.pack(x, z));
			}
		}
	}

	/** Told of every block that changes on the server, in any world; most are nothing to us. */
	public static void changed(ServerLevel level, BlockPos pos, BlockState old, BlockState now) {
		SimHost host = SimHost.active();

		if (host == null) {
			return;
		}

		int surface = Surfaces.of(level);

		if (surface >= 0) {
			host.sync().changed(surface, pos, old, now);
			return;
		}

		for (Surfaces.Sheet s : Surfaces.in(level)) {
			host.sync().changed(s, pos, old, now);
		}
	}

	/** In an ordinary world, for each of its sheets. */
	private void changed(Surfaces.Sheet s, BlockPos pos, BlockState old, BlockState now) {
		int up = pos.getY() - s.y();

		if (up == -1 && old.getBlock() instanceof FieldBlock && !(now.getBlock() instanceof FieldBlock)) {
			dug(s, Scale.tile(pos.getX()), Scale.tile(pos.getZ()));
		}

		// A machine may be another sheet's, and then it is in the way here.
		if (up >= 0 && up < Obstacles.LEVELS && (Obstacles.stands(old) != Obstacles.stands(now) || Obstacles.ours(old) != Obstacles.ours(now))) {
			touch(s.surface(), Scale.tile(pos.getX()), Scale.tile(pos.getZ()), 1, 1);
		}

		if (!this.busy && up >= 0 && up < Volume.LEVELS && (Obstacles.ours(old) || now.isAir() && wanted(s.surface(), pos, up))) {
			mark(s.surface(), ChunkPos.pack(pos.getX() >> 4, pos.getZ() >> 4));
		}
	}

	/** A block of a field is no longer there, and with it goes its share of what the sim has in the tile, if a drill has been near. */
	private void dug(Surfaces.Sheet s, int x, int z) {
		ServerLevel level = this.server.getLevel(s.dimension());
		int at = ChunkData.index(x, z);

		if (level == null || this.host.chunk(s.surface(), x >> 5, z >> 5).ore()[at] == 0) {
			return;
		}

		for (ChunkData.Ore o : this.host.read(s.surface(), x >> 5, z >> 5).data().ore) {
			if (o.tile() == at) {
				int left = Lode.left(level, s.y(), x, z);
				this.host.tell(Action.setOre(s.surface(), List.of(new Action.OreTile(x, z, o.resource(), (int) ((long) o.amount() * left / (left + 1))))));
			}
		}
	}

	/** A piece of a field was dug by hand where drills stand at {@code y}. False if the sim knows nothing of that tile. */
	boolean dugOne(ServerLevel level, int y, int x, int z) {
		for (Surfaces.Sheet s : Surfaces.in(level)) {
			if (s.y() != y || this.host.chunk(s.surface(), x >> 5, z >> 5).ore()[ChunkData.index(x, z)] == 0) {
				continue;
			}

			for (ChunkData.Ore o : this.host.read(s.surface(), x >> 5, z >> 5).data().ore) {
				if (o.tile() == ChunkData.index(x, z)) {
					this.host.tell(Action.setOre(s.surface(), List.of(new Action.OreTile(x, z, o.resource(), Math.max(0, o.amount() - 1)))));

					if (o.amount() <= 1) {
						spent(s.surface(), x, z, this.host.protos().resources.get(o.resource()).name());
					}

					return true;
				}
			}
		}

		return false;
	}

	private void changed(int surface, BlockPos pos, BlockState old, BlockState now) {
		int up = pos.getY() - Surfaces.PART_Y;

		if (up >= 0 && up < Obstacles.LEVELS && Obstacles.stands(old) != Obstacles.stands(now)) {
			touch(surface, Scale.tile(pos.getX()), Scale.tile(pos.getZ()), 1, 1);
		}

		if (this.busy) {
			return;
		}

		// A machine that something else has taken the place of comes back, and so does ore when the ground is cleared.
		if (up >= 0 && up < Volume.LEVELS && (Obstacles.ours(old) || now.isAir() && wanted(surface, pos, up))) {
			mark(surface, ChunkPos.pack(pos.getX() >> 4, pos.getZ() >> 4));
		}

		if (pos.getY() >= Terrain.SOIL_Y && pos.getY() <= Surfaces.GROUND_Y && (now.isAir() || !now.getFluidState().isEmpty() && !now.getFluidState().isSource())) {
			this.emptied.get(surface).add(pos.asLong());
			this.waiting = true;
		}
	}

	/** Whether the sim has something in a block. */
	private boolean wanted(int surface, BlockPos pos, int up) {
		Tiles tiles = this.host.chunk(surface, Scale.chunk(pos.getX()), Scale.chunk(pos.getZ()));
		int n = Surfaces.sheet(surface) == null ? tiles.stack(pos.getX(), pos.getZ(), this.column) : tiles.machine(pos.getX(), pos.getZ(), this.column);
		return up < n && !this.column[up].isAir();
	}

	/** Has the sim told how things stand on a rectangle of tiles. */
	public void touch(int surface, int x, int z, int width, int depth) {
		this.waiting = true;

		for (int i = 0; i < width * depth; i++) {
			this.touched.get(surface).add(ChunkPos.pack(x + i % width, z + i / width));
		}
	}

	/** In an ordinary world: has the sim told what ore lies below a drill about to be built. */
	public void prospect(int surface, ChunkData.Entity e, int across) {
		Surfaces.Sheet s = Surfaces.sheet(surface);
		ServerLevel level = s == null ? null : this.server.getLevel(s.dimension());

		if (level != null && across > 0) {
			List<Action.OreTile> found = Lode.below(level, s.y(), e.x() - across * 128 >> 8, e.z() - across * 128 >> 8, across,
					this.host.protos().resources, (x, z) -> this.host.chunk(surface, x >> 5, z >> 5).ore()[ChunkData.index(x, z)] != 0);

			if (!found.isEmpty()) {
				this.host.tell(Action.setOre(surface, found));
			}
		}
	}

	/** In an ordinary world: has the sim told whether there is water before a pump about to be built or turned. */
	public void draw(int surface, ChunkData.Entity e) {
		Surfaces.Sheet s = Surfaces.sheet(surface);
		ServerLevel level = s == null ? null : this.server.getLevel(s.dimension());
		int water = this.host.protos().tiles.stream().map(Protos.TileProto::name).toList().indexOf(Shore.WATER);

		if (level == null || water < 0) {
			return;
		}

		int x = Shore.intakeX(e);
		int z = Shore.intakeZ(e);
		int is = Shore.wet(level, s.y(), e) ? water : Layout.TILE_NONE;
		int[] tiles = this.shores.computeIfAbsent(new SimChunk(surface, x >> 5, z >> 5), k -> {
			ChunkData known = this.host.chunk(surface, k.cx, k.cz).data();
			return IntStream.range(0, Layout.CHUNK * Layout.CHUNK).map(i -> known.tile(k.cx * Layout.CHUNK + i % Layout.CHUNK, k.cz * Layout.CHUNK + i / Layout.CHUNK)).toArray();
		});

		if (tiles[ChunkData.index(x, z)] != is) {
			tiles[ChunkData.index(x, z)] = is;
			this.host.tell(Action.setTiles(surface, x >> 5, z >> 5, tiles));
		}
	}

	/** A tile has nothing left; in an ordinary world the blocks of ore below it are stone from now on, and a field is bare ground. */
	public void spent(int surface, int x, int z, String resource) {
		Surfaces.Sheet s = Surfaces.sheet(surface);
		ServerLevel level = s == null ? null : this.server.getLevel(s.dimension());

		if (level == null) {
			return;
		}

		Spent.Tile tile = new Spent.Tile(x, z, s.y(), resource);

		if (level.getChunkSource().getChunkNow(Scale.gameChunk(x), Scale.gameChunk(z)) == null) {
			Spent.of(level).add(tile);
		} else {
			spent(level, tile);
		}
	}

	private static void spent(ServerLevel level, Spent.Tile t) {
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int i = 0; i < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; i++) {
			for (int y = t.y() - 1; y >= level.getMinY(); y--) {
				BlockState now = Lode.spent(level.getBlockState(pos.set(Scale.block(t.x()) + i % Scale.BLOCKS_PER_TILE, y, Scale.block(t.z()) + i / Scale.BLOCKS_PER_TILE)), t.resource());

				if (now != null) {
					level.setBlock(pos, now, Block.UPDATE_CLIENTS);
				}
			}
		}
	}

	private Obstacles.Own own(int surface) {
		return (x, z) -> this.host.at(surface, x, z) != null;
	}

	/** Tells the sim which of the tiles touched are taken and which are free. */
	public void tell(int surface) {
		LongSet set = this.touched.get(surface);
		ServerLevel level = set.isEmpty() ? null : this.server.getLevel(Surfaces.dimension(surface));

		if (level == null) {
			return;
		}

		List<Action.Obstacle> tiles = new ArrayList<>(Math.min(set.size(), TOLD_AT_ONCE));

		for (long key : set) {
			int x = ChunkPos.getX(key);
			int z = ChunkPos.getZ(key);

			// Not loaded: it is looked through when it loads.
			if (level.getChunkSource().getChunkNow(Scale.gameChunk(x), Scale.gameChunk(z)) == null) {
				continue;
			}

			tiles.add(new Action.Obstacle(x, z, Obstacles.on(level, Surfaces.partY(surface), x, z, own(surface))));

			if (tiles.size() == TOLD_AT_ONCE) {
				this.host.tell(Action.setObstacles(surface, tiles));
				tiles.clear();
			}
		}

		if (!tiles.isEmpty()) {
			this.host.tell(Action.setObstacles(surface, tiles));
		}

		set.clear();
	}

	/** What the core calls water stays water: a bucket or a sponge takes some, and the lake closes over the hole. */
	private void refill(int surface, ServerLevel level) {
		LongSet set = this.emptied.get(surface);

		if (set.isEmpty()) {
			return;
		}

		for (long at : set.toLongArray()) {
			BlockPos pos = BlockPos.of(at);
			LevelChunk chunk = level.getChunkSource().getChunkNow(pos.getX() >> 4, pos.getZ() >> 4);
			BlockState is = chunk == null ? null : chunk.getBlockState(pos);

			if (is != null && (is.isAir() || !is.getFluidState().isEmpty() && !is.getFluidState().isSource())) {
				Terrain terrain = terrain(surface, pos.getX(), pos.getZ());
				terrain.look(pos.getX(), pos.getZ());

				if (terrain.fluid != null && pos.getY() > terrain.solid) {
					level.setBlock(pos, terrain.fluid, FLAGS);
				}
			}
		}

		set.clear();
	}

	private Terrain terrain(int surface, int x, int z) {
		int cx = Scale.chunk(x);
		int cz = Scale.chunk(z);
		return new Terrain(this.host.rules().planet(surface), this.host.relief(surface, cx, cz), this.host.chunk(surface, cx, cz));
	}

	public void flush() {
		if (!this.waiting) {
			return;
		}

		this.waiting = false;
		this.busy = true;

		try {
			work();
		} finally {
			this.busy = false;
		}
	}

	private void work() {
		this.gone.forEach(g -> spent(g.level, g.tile));
		this.gone.clear();
		int budget = CHUNKS_PER_TICK;

		if (!this.wanted.isEmpty()) {
			open();
		}

		for (int surface = 0; surface < Surfaces.MOST; surface++) {
			if (this.dirty.get(surface).isEmpty() && this.emptied.get(surface).isEmpty() && this.touched.get(surface).isEmpty()
					&& this.grounds.get(surface).isEmpty() && this.beds.get(surface).isEmpty()) {
				continue;
			}

			ServerLevel level = this.server.getLevel(Surfaces.dimension(surface));
			Surfaces.Sheet sheet = Surfaces.sheet(surface);
			LongIterator it = this.dirty.get(surface).iterator();

			if (level != null && sheet == null) {
				refill(surface, level);
			}

			if (level == null || sheet != null) {
				this.grounds.get(surface).clear();
				this.beds.get(surface).clear();
			}

			LongSet changed = this.grounds.get(surface);

			if (!changed.isEmpty()) {
				for (long key : changed.toLongArray()) {
					LevelChunk chunk = level.getChunkSource().getChunkNow(ChunkPos.getX(key), ChunkPos.getZ(key));

					if (chunk != null) {
						ground(surface, level, chunk);
					}
				}

				changed.clear();
			}

			while (it.hasNext() && budget-- > 0) {
				long key = it.nextLong();
				it.remove();
				LevelChunk chunk = level == null ? null : level.getChunkSource().getChunkNow(ChunkPos.getX(key), ChunkPos.getZ(key));

				// Not loaded: it is marked again when it loads.
				if (chunk != null && sheet == null) {
					reconcile(surface, level, chunk);
				} else if (chunk != null) {
					reconcile(sheet, level, chunk);
				}
			}

			if (this.server.getTickCount() % BEDS_EVERY == 0 && !this.beds.get(surface).isEmpty()) {
				LongIterator near = this.beds.get(surface).iterator();

				for (int left = BED_BLOCKS; near.hasNext() && left > 0; ) {
					long key = near.nextLong();
					LevelChunk chunk = level.getChunkSource().getChunkNow(ChunkPos.getX(key), ChunkPos.getZ(key));
					int blocks = chunk == null ? 0 : bed(surface, level, chunk);

					if (blocks >= 0) {
						near.remove();
						left -= blocks;
					}
				}
			}

			this.waiting |= !this.dirty.get(surface).isEmpty() || !this.beds.get(surface).isEmpty();
			tell(surface);
		}
	}

	private void reconcile(int surface, ServerLevel level, LevelChunk chunk) {
		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		Tiles tiles = this.host.chunk(surface, Scale.chunk(x0), Scale.chunk(z0));
		GroundMark laid = chunk.getAttached(GroundMark.TYPE);
		int stamp = this.host.rules().stamp;

		if (laid == null || !laid.by(stamp)) {
			lay(surface, level, chunk);
			return;
		}

		ground(surface, level, chunk);

		// Also what was done nearby while this chunk was not loaded.
		if (bed(surface, level, chunk) < 0) {
			this.beds.get(surface).add(chunk.getPos().pack());
		}

		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		BlockState[] stack = new BlockState[Volume.LEVELS];
		// Above this nothing stands yet, so there is nothing to clear away.
		int most = Volume.LEVELS;

		while (most > 0 && chunk.getSection(chunk.getSectionIndex(Surfaces.PART_Y + most - 1)).hasOnlyAir()) {
			most--;
		}

		for (int z = z0; z < z0 + Scale.GAME_CHUNK; z++) {
			for (int x = x0; x < x0 + Scale.GAME_CHUNK; x++) {
				int n = tiles.stack(x, z, stack);

				for (int up = 0; up < Math.max(n, most); up++) {
					BlockState want = up < n ? stack[up] : AIR;
					BlockState is = chunk.getBlockState(pos.set(x, Surfaces.PART_Y + up, z));

					if (is == want) {
						continue;
					}

					// The sim may not know of what stands here yet, as after a crash.
					if (up < Obstacles.LEVELS && Obstacles.stands(is)) {
						touch(surface, Scale.tile(x), Scale.tile(z), 1, 1);
					}

					if (makeWay(level, pos, is, want, up) || up == 0 && tiles.bent(x, z) && grows(is)) {
						if (up == 0 && want.is(Throughput.PART)) {
							footing(surface, level, chunk, x, z);
						}

						level.setBlock(pos, want, FLAGS);
					}
				}
			}
		}
	}

	/**
	 * Whether the sim may have a block. Where it has nothing, only what stood for the sim goes: the
	 * rest is the world's. So is what lies on ore, and a roof over a machine.
	 */
	private static boolean makeWay(ServerLevel level, BlockPos pos, BlockState is, BlockState want, int up) {
		if (Obstacles.ours(is) || is.isAir()) {
			return true;
		}

		if (!want.is(Throughput.PART) || up >= Obstacles.LEVELS && Obstacles.stands(is)) {
			return false;
		}

		if (!is.canBeReplaced()) {
			level.destroyBlock(pos, true);
		}

		return true;
	}

	/** In an ordinary world all but the machines is the world's, and changes there are changes like any other. */
	private void reconcile(Surfaces.Sheet sheet, ServerLevel level, LevelChunk chunk) {
		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		Tiles tiles = this.host.chunk(sheet.surface(), Scale.chunk(x0), Scale.chunk(z0));
		int most = 0;

		for (int up = 0; up < Volume.LEVELS && sheet.y() + up <= level.getMaxY(); up++) {
			if (up == 0 || (sheet.y() + up & 15) == 0) {
				if (chunk.getSection(chunk.getSectionIndex(sheet.y() + up)).maybeHas(Obstacles::ours)) {
					most = Volume.LEVELS;
				}
			}
		}

		if (most == 0 && tiles.bare()) {
			return;
		}

		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		BlockState[] stack = new BlockState[Volume.LEVELS];

		for (int z = z0; z < z0 + Scale.GAME_CHUNK; z++) {
			for (int x = x0; x < x0 + Scale.GAME_CHUNK; x++) {
				int n = tiles.machine(x, z, stack);

				for (int up = 0; up < Math.max(n, most) && sheet.y() + up <= level.getMaxY(); up++) {
					BlockState want = up < n ? stack[up] : AIR;
					BlockState is = chunk.getBlockState(pos.set(x, sheet.y() + up, z));

					// A bend beside its piece lies there like ore: what grows gives way to it, and what somebody built does not.
					if (is != want && (want.is(Throughput.PART) ? makeWay(level, pos, is, want, up)
							: Obstacles.ours(is) ? !elsewhere(level, sheet, pos) : !want.isAir() && (is.isAir() || grows(is)))) {
						level.setBlock(pos, want, Block.UPDATE_ALL);
					}
				}
			}
		}
	}

	/** Whether a block is part of a machine on another sheet. */
	private boolean elsewhere(ServerLevel level, Surfaces.Sheet sheet, BlockPos pos) {
		for (Surfaces.Sheet s : Surfaces.in(level)) {
			int up = pos.getY() - s.y();

			if (s != sheet && up >= 0 && up < Volume.LEVELS && wanted(s.surface(), pos, up)) {
				return true;
			}
		}

		return false;
	}

	/** A machine built over a hole that somebody dug closes it. */
	private void footing(int surface, ServerLevel level, LevelChunk chunk, int x, int z) {
		BlockPos at = new BlockPos(x, Surfaces.GROUND_Y, z);

		if (chunk.getBlockState(at).isAir()) {
			Terrain terrain = terrain(surface, x, z);
			terrain.look(x, z);
			level.setBlock(at, terrain.at(Surfaces.GROUND_Y), FLAGS);
		}
	}

	/** Whether something is only what grows on the ground, and goes with it when a floor or landfill is laid. */
	static boolean grows(BlockState s) {
		return !s.isAir() && s.getFluidState().isEmpty()
				&& (s.canBeReplaced() || s.getBlock() instanceof VegetationBlock || s.is(Blocks.MOSS_CARPET) || s.is(Blocks.PALE_MOSS_CARPET));
	}

	/** The blocks of a loaded chunk at the place that {@link #at} was last given. */
	private static final class Pillar implements Bed.Column {
		final ServerLevel level;
		final LevelChunk chunk;
		final BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		Pillar(ServerLevel level, LevelChunk chunk) {
			this.level = level;
			this.chunk = chunk;
		}

		Pillar at(int x, int z) {
			this.pos.set(x, Surfaces.GROUND_Y, z);
			return this;
		}

		@Override
		public BlockState get(int y) {
			return this.chunk.getBlockState(this.pos.setY(y));
		}

		@Override
		public void set(int y, BlockState now) {
			this.level.setBlock(this.pos.setY(y), now, FLAGS);
		}
	}

	/** Puts right the ground of tiles that have become others since it was laid. */
	private void ground(int surface, ServerLevel level, LevelChunk chunk) {
		GroundMark laid = chunk.getAttached(GroundMark.TYPE);
		Terrain.Rules rules = this.host.rules();

		if (laid == null || !laid.by(rules.stamp)) {
			// Not ours yet; all of it is laid when it has its turn.
			return;
		}

		int tx = Scale.tile(chunk.getPos().getMinBlockX());
		int tz = Scale.tile(chunk.getPos().getMinBlockZ());
		Tiles tiles = this.host.chunk(surface, tx >> 5, tz >> 5);
		boolean space = rules.planet(surface) == Planet.SPACE;
		Terrain terrain = null;
		Pillar at = null;
		// The tiles where a shore has moved.
		int x0 = Integer.MAX_VALUE;
		int z0 = Integer.MAX_VALUE;
		int x1 = Integer.MIN_VALUE;
		int z1 = Integer.MIN_VALUE;

		for (int i = 0; i < GroundMark.TILES * GroundMark.TILES; i++) {
			int x = tx + i % GroundMark.TILES;
			int z = tz + i / GroundMark.TILES;
			int is = tiles.data().tile(x, z);

			if (laid.tile(i) == is) {
				continue;
			}

			if (terrain == null) {
				terrain = terrain(surface, Scale.block(x), Scale.block(z));
				at = new Pillar(level, chunk);
			}

			Ground old = rules.ground(laid.tile(i));
			Ground now = rules.ground(is);

			if (!space && (old == null || now == null || old.wet() || now.wet())) {
				x0 = Math.min(x0, x);
				z0 = Math.min(z0, z);
				x1 = Math.max(x1, x);
				z1 = Math.max(z1, z);
			}

			// On firm ground only its top is another one: there may be a cellar below.
			boolean firm = space || old != null && now != null && !old.wet() && !now.wet();

			for (int j = 0; j < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; j++) {
				column(terrain, rules, old, at, Scale.block(x) + j % Scale.BLOCKS_PER_TILE, Scale.block(z) + j / Scale.BLOCKS_PER_TILE, firm);
			}
		}

		if (terrain != null) {
			// The beds beside them are still as they lay.
			chunk.setAttached(GroundMark.TYPE, GroundMark.from(rules.stamp, tiles.data(), chunk.getPos(), laid.shape()));
		}

		if (x0 <= x1) {
			chunks(this.beds.get(surface), x0 - Relief.CAP, z0 - Relief.CAP, x1 + Relief.CAP, z1 + Relief.CAP);
		}
	}

	private static void column(Terrain terrain, Terrain.Rules rules, @Nullable Ground old, Pillar at, int x, int z, boolean firm) {
		at.at(x, z);
		// What somebody built in a lake stays under the new ground.
		int built = old != null && old.wet() ? Bed.built(terrain, old, x, z, at) : 0;
		terrain.look(x, z);
		// A hill nobody could build on goes when the land turns out to be flat.
		int most = old == null ? Surfaces.GROUND_Y + Relief.HIGHEST : Surfaces.GROUND_Y;

		for (int y = firm ? Surfaces.GROUND_Y : Terrain.SOIL_Y; y <= most; y++) {
			BlockState want = terrain.at(y);
			BlockState is = at.get(y);

			if (is == want || y < Surfaces.GROUND_Y && (built >> y - Terrain.SOIL_Y & 1) != 0) {
				continue;
			}

			if (y == Surfaces.GROUND_Y && old != null && rules.foreign(is)) {
				at.level.destroyBlock(at.pos.setY(y), true);
			}

			at.set(y, want);
		}

		// Two blocks of it, as grass may be tall.
		for (int up = 0; up < 2 && grows(at.get(Surfaces.PART_Y + up)); up++) {
			at.set(Surfaces.PART_Y + up, AIR);
		}
	}

	/** Lays the beds of a chunk's lakes again if a shore has moved nearby. Returns how many blocks changed, or -1 if somebody dives there and it has to wait. */
	private int bed(int surface, ServerLevel level, LevelChunk chunk) {
		GroundMark laid = chunk.getAttached(GroundMark.TYPE);
		Terrain.Rules rules = this.host.rules();
		boolean wet = false;

		for (int i = 0; laid != null && laid.by(rules.stamp) && i < GroundMark.TILES * GroundMark.TILES && !wet; i++) {
			Ground g = rules.ground(laid.tile(i));
			wet = g != null && g.wet();
		}

		if (!wet) {
			return 0;
		}

		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		Relief relief = this.host.relief(surface, Scale.chunk(x0), Scale.chunk(z0));
		int shape = relief.shape(Scale.tile(x0), Scale.tile(z0), GroundMark.TILES);

		if (shape == laid.shape()) {
			return 0;
		}

		AABB water = new AABB(x0, Terrain.SOIL_Y, z0, x0 + Scale.GAME_CHUNK, Surfaces.GROUND_Y, z0 + Scale.GAME_CHUNK);

		for (ServerPlayer p : level.players()) {
			if (!p.isSpectator() && p.getBoundingBox().intersects(water)) {
				return -1;
			}
		}

		Terrain terrain = terrain(surface, x0, z0);
		Pillar at = new Pillar(level, chunk);
		int blocks = 0;

		for (int i = 0; i < Scale.GAME_CHUNK * Scale.GAME_CHUNK; i++) {
			int x = x0 + i % Scale.GAME_CHUNK;
			int z = z0 + i / Scale.GAME_CHUNK;

			if (relief.kind(Scale.tile(x), Scale.tile(z)).wet() && !relief.unknown(Scale.tile(x), Scale.tile(z))) {
				blocks += Bed.settle(terrain, x, z, at.at(x, z));
			}
		}

		chunk.setAttached(GroundMark.TYPE, laid.with(shape));
		return blocks;
	}

	/** Lays a chunk that was made without this factory, or by other rules, as if it were new. */
	private void lay(int surface, ServerLevel level, LevelChunk chunk) {
		for (BlockPos at : List.copyOf(chunk.getBlockEntities().keySet())) {
			chunk.removeBlockEntity(at);
		}

		if (level.getChunkSource().getGenerator() instanceof SimChunkGenerator g) {
			Planet planet = this.host.rules().planet(surface);
			ChunkPos pos = chunk.getPos();
			Terrain.biomes(chunk, planet, this.host.relief(surface, Scale.chunk(pos.getMinBlockX()), Scale.chunk(pos.getMinBlockZ())), g);
		}

		// Whatever stood here goes with the old ground.
		for (int i = 0; i < GroundMark.TILES * GroundMark.TILES; i++) {
			int x = Scale.tile(chunk.getPos().getMinBlockX()) + i % GroundMark.TILES;
			int z = Scale.tile(chunk.getPos().getMinBlockZ()) + i / GroundMark.TILES;

			if (Obstacles.on(chunk, Surfaces.PART_Y, x, z, (tx, tz) -> true)) {
				touch(surface, x, z, 1, 1);
			}
		}

		SimChunkGenerator.lay(this.host, surface, chunk);
		Heightmap.primeHeightmaps(chunk, ChunkStatus.FINAL_HEIGHTMAPS);
		chunk.initializeLightSources();
		chunk.markUnsaved();
		relight(level, chunk);
	}

	/** Lights a chunk from nothing, then shows it to whoever has it already. */
	private void relight(ServerLevel level, LevelChunk chunk) {
		ThreadedLevelLightEngine light = level.getChunkSource().getLightEngine();
		ChunkPos pos = chunk.getPos();

		for (int y = light.getMinLightSection(); y < light.getMaxLightSection(); y++) {
			light.queueSectionData(LightLayer.BLOCK, SectionPos.of(pos, y), null);
			light.queueSectionData(LightLayer.SKY, SectionPos.of(pos, y), null);
		}

		for (int i = 0; i < chunk.getSectionsCount(); i++) {
			light.updateSectionStatus(SectionPos.of(pos, chunk.getSectionYFromSectionIndex(i)), chunk.getSection(i).hasOnlyAir());
		}

		light.initializeLight(chunk, false).thenCompose(c -> light.lightChunk(c, false)).thenRunAsync(() -> {
			for (ServerPlayer player : level.getChunkSource().chunkMap.getPlayers(pos, false)) {
				player.connection.send(new ClientboundLevelChunkWithLightPacket(chunk, light, null, null));
			}
		}, this.server);
	}
}
