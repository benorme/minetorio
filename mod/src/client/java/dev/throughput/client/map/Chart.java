package dev.throughput.client.map;

import dev.throughput.client.SimClient;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.world.Look;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.locks.LockSupport;
import java.util.function.Consumer;
import java.util.function.Consumer;
import java.util.function.Supplier;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.material.MapColor;
import org.jspecify.annotations.Nullable;

/**
 * The land of one world as both maps show it, a byte a tile. A factory's own comes from the core and is
 * only what the player's side has seen; of an ordinary world it is what the game has loaded, or had. It is
 * read aside, and only again when something changed. Client thread.
 */
final class Chart {
	/** Ticks until what was seen is asked for again, and a chunk no event told of: ore grows less. */
	private static final int SEEN_AGE = 20;
	private static final int AGE = 1200;
	/** The same in an ordinary world, where nothing tells of what is dug and built; one chunk at a time. */
	private static final int LOOK_AGE = 100;
	/** The most chunks in one go of questions, and after how long it ends anyway. */
	private static final int MOST = 128;
	private static final long LONGEST = 40_000_000;
	/** After so many chunks a rest, for a tick of the core waits for whoever reads; measured, see docs/MAP.md. */
	private static final int PACE = 8;
	private static final long PAUSE = 1_000_000;
	/** With more chunks than this in sight they are not looked through one by one, nor read again for their age. */
	private static final int FEW = 1024;
	/** Chunks kept of land the game has let go of. */
	private static final int KEPT = 8192;
	/** Steps down from the surface until there is something to see. */
	private static final int DEEP = 48;

	static final class Land {
		final int cx;
		final int cz;
		byte @Nullable [] dots;
		/** Changed since, or not all of it was there. */
		boolean stale = true;
		int asked = Integer.MIN_VALUE / 2;

		private Land(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
		}
	}

	/** Which chunks are wanted: those so far from the middle first, then the rest if {@code all} are. */
	record Want(double cx, double cz, double wide, double high, boolean all) {
		private double far(Land l) {
			return Math.max(Math.abs(l.cx + 0.5 - this.cx), Math.abs(l.cz + 0.5 - this.cz));
		}

		private boolean sees(Land l) {
			return Math.abs(l.cx + 0.5 - this.cx) <= this.wide + 0.5 && Math.abs(l.cz + 0.5 - this.cz) <= this.high + 0.5;
		}
	}

	private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput map");
		t.setDaemon(true);
		return t;
	});

	private static final Map<Object, Chart> ALL = new HashMap<>();
	private static @Nullable SimClient from;
	private static boolean busy;
	private static int now;
	private static long questions;
	private static long nanos;

	/** A surface's number, or a level of the game's. */
	final Object where;
	final @Nullable SimClient sim;
	private final Map<Long, Land> lands = new HashMap<>();
	private @Nullable Seen seen;
	private int seenAsked;
	/** Told of each chunk that looks different now. */
	final List<Consumer<Land>> news = new ArrayList<>();

	private Chart(Object where, @Nullable SimClient sim) {
		this.where = where;
		this.sim = sim;
	}

	/** Forgets all when another factory tells, or none and the player has left. */
	static void session(@Nullable SimClient sim, boolean there) {
		now++;

		if (sim != from || !there) {
			ALL.clear();
			from = sim;
		}
	}

	/** Of a surface with whoever tells of it, or of a level with null. */
	static Chart of(Object where, @Nullable SimClient sim) {
		return ALL.computeIfAbsent(where, k -> new Chart(k, sim));
	}

	static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	static long questions() {
		return questions;
	}

	/** What the last go took on its own thread, or a chunk of an ordinary world on the client's. */
	static double millis() {
		return nanos / 1e6;
	}

	Collection<Land> lands() {
		return this.lands.values();
	}

	@Nullable Land land(int cx, int cz) {
		return this.lands.get(key(cx, cz));
	}

	/** The colour of a tile, or 0. */
	int at(int x, int z) {
		Land l = land(Math.floorDiv(x, Layout.CHUNK), Math.floorDiv(z, Layout.CHUNK));
		return l == null || l.dots == null ? 0 : Colours.argb(drawn(l)[Math.floorMod(z, Layout.CHUNK) * Layout.CHUNK + Math.floorMod(x, Layout.CHUNK)]);
	}

	boolean known(int cx, int cz) {
		return this.sim == null || this.seen != null && this.seen.has(cx, cz);
	}

	@Nullable Seen seen() {
		return this.seen;
	}

	/** Whether all that is wanted has been read. */
	boolean settled(Want w) {
		return !busy && (this.sim == null || this.seen != null) && wanted(w).stream().noneMatch(l -> l.stale && known(l.cx, l.cz));
	}

	private static boolean few(Want w) {
		return w.wide * w.high * 4 <= FEW;
	}

	/** Those there are of them; in a small part of the world without a look at all others. */
	private Collection<Land> wanted(Want w) {
		if (w.all) {
			return this.lands.values();
		}

		if (!few(w)) {
			return this.lands.values().stream().filter(w::sees).toList();
		}

		List<Land> out = new ArrayList<>();

		for (int cz = (int) Math.floor(w.cz - w.high); cz <= Math.floor(w.cz + w.high); cz++) {
			for (int cx = (int) Math.floor(w.cx - w.wide); cx <= Math.floor(w.cx + w.wide); cx++) {
				Land l = land(cx, cz);

				if (l != null) {
					out.add(l);
				}
			}
		}

		return out;
	}

	/** Something on these tiles of a surface is different now. */
	static void changed(int surface, int x0, int z0, int x1, int z1) {
		Chart c = ALL.get(surface);

		if (c == null) {
			return;
		}

		for (int cz = Math.floorDiv(z0, Layout.CHUNK); cz <= Math.floorDiv(z1, Layout.CHUNK); cz++) {
			for (int cx = Math.floorDiv(x0, Layout.CHUNK); cx <= Math.floorDiv(x1, Layout.CHUNK); cx++) {
				Land l = c.land(cx, cz);

				if (l != null) {
					l.stale = true;
				}
			}
		}
	}

	/** Once a tick of the game's, of the chart that is looked at. */
	void tick(Minecraft mc, Want w) {
		if (few(w)) {
			for (int cz = (int) Math.floor(w.cz - w.high); cz <= Math.floor(w.cz + w.high); cz++) {
				for (int cx = (int) Math.floor(w.cx - w.wide); cx <= Math.floor(w.cx + w.wide); cx++) {
					int x = cx;
					int z = cz;
					this.lands.computeIfAbsent(key(cx, cz), k -> new Land(x, z));
				}
			}
		}

		if (mc.isPaused()) {
			return;
		}

		if (this.sim == null) {
			if (this.lands.size() > KEPT + 256) {
				this.lands.values().stream().sorted(Comparator.comparingDouble(w::far).reversed()).limit(256).toList().forEach(l -> this.lands.remove(key(l.cx, l.cz)));
			}

			if (mc.level != null && mc.level.dimension().equals(this.where)) {
				look(mc.level, w);
			}
		} else if (!busy) {
			ask(mc, w);
		}
	}

	// ---- from the core ----

	private List<Land> due(Want w, int most) {
		boolean few = few(w);
		// The last to be read comes out first, and gives way to a better one.
		Comparator<Land> order = Comparator.comparing((Land l) -> !w.sees(l)).thenComparing(l -> !l.stale).thenComparingDouble(w::far);
		PriorityQueue<Land> best = new PriorityQueue<>(order.reversed());

		for (Land l : wanted(w)) {
			if (!(l.stale || few && w.sees(l) && now - l.asked >= AGE) || !known(l.cx, l.cz)) {
				continue;
			}

			best.add(l);

			if (best.size() > most) {
				best.poll();
			}
		}

		return best.stream().sorted(order).toList();
	}

	/** One go of questions, and none before the last is answered. */
	private void ask(Minecraft mc, Want w) {
		SimClient sim = this.sim;
		int surface = (Integer) this.where;
		boolean look = this.seen == null || now - this.seenAsked >= SEEN_AGE;
		List<Land> due = due(w, MOST);

		if (!look && due.isEmpty()) {
			return;
		}

		due.forEach(l -> {
			l.stale = false;
			l.asked = now;
		});
		busy = true;

		if (look) {
			this.seenAsked = now;
			questions++;
		}

		READER.execute(() -> {
			byte[][] got = new byte[due.size()][];
			Seen known = null;
			long start = System.nanoTime();
			long read = 0;

			try {
				known = look ? sim.seen(surface) : null;

				for (int i = 0; i < got.length && System.nanoTime() - start < LONGEST; i++) {
					if (i > 0 && i % PACE == 0) {
						rest();
					}

					long from = System.nanoTime();
					got[i] = dots(sim.protos(), sim.bare(surface, due.get(i).cx, due.get(i).cz));
					read += System.nanoTime() - from;
				}
			} finally {
				Seen all = known;
				long took = read;
				mc.execute(() -> {
					busy = false;
					nanos = took;
					told(due, got, all);
				});
			}
		});
	}

	/** Asks on the map's own thread and tells on the client's; null if it could not be had. */
	static <T> void aside(Supplier<T> question, Consumer<@Nullable T> then) {
		READER.execute(() -> {
			T got = null;

			try {
				got = question.get();
			} finally {
				T answer = got;
				Minecraft.getInstance().execute(() -> then.accept(answer));
			}
		});
	}

	/** Between two questions of one that asks many, on the map's own thread. */
	static void rest() {
		LockSupport.parkNanos(PAUSE);
	}

	/** What the player's side has seen of every surface, to know which there are to look at. */
	static void survey(SimClient sim) {
		for (int i = 0; i < sim.protos().surfaces.size(); i++) {
			int surface = i;
			aside(() -> sim.seen(surface), seen -> {
				if (seen != null && seen.count() > 0 && sim == from) {
					of(surface, sim).told(List.of(), new byte[0][], seen);
				}
			});
		}
	}

	/** The surface that a level is, or -1. */
	int surface() {
		return this.where instanceof ResourceKey<?> k ? Surfaces.of(k.cast(Registries.DIMENSION).orElseThrow()) : (Integer) this.where;
	}

	/** All worlds there is anything of, in no order. What was kept of a level before the factory on it ran is not one of its own. */
	static List<Chart> all() {
		return ALL.values().stream().filter(c -> c.sim != null || !ALL.containsKey(c.surface())).filter(c -> c.sim == null ? c.lands.values().stream().anyMatch(l -> l.dots != null) : c.seen != null && c.seen.count() > 0).toList();
	}

	private void told(List<Land> due, byte[][] got, @Nullable Seen all) {
		if (all != null) {
			this.seen = all;
			all.forEach((cx, cz) -> this.lands.computeIfAbsent(key(cx, cz), k -> new Land(cx, cz)));
		}

		for (int i = 0; i < got.length; i++) {
			Land l = due.get(i);

			if (got[i] == null) {
				l.stale = true;
			} else {
				questions++;
				show(l, got[i]);
			}
		}
	}

	private void show(Land l, byte[] dots) {
		if (!Arrays.equals(dots, l.dots)) {
			byte[] before = l.dots;
			l.dots = dots;
			this.news.forEach(n -> n.accept(l));

			// The field of ore next door may end here, or go on.
			for (int i = 0; i < 9; i++) {
				int dx = i % 3 - 1;
				int dz = i / 3 - 1;
				Land o = land(l.cx + dx, l.cz + dz);

				if (i != 4 && o != null && o.dots != null && (Colours.reaches(o.dots, -dx, -dz) || Colours.reaches(before, dx, dz) || Colours.reaches(dots, dx, dz))) {
					this.news.forEach(n -> n.accept(o));
				}
			}
		}
	}

	/** What to draw of land that is known, tile by tile. */
	byte[] drawn(Land l) {
		byte[][] nine = new byte[9][];

		for (int i = 0; i < 9; i++) {
			Land o = land(l.cx + i % 3 - 1, l.cz + i / 3 - 1);
			nine[i] = o == null ? null : o.dots;
		}

		return Colours.drawn(nine);
	}

	/** Machines over ore over ground. A tree has one tile, but its crown is about three wide; ore it leaves in sight. */
	private static byte[] dots(Protos protos, SimClient.Statics s) {
		byte[] out = new byte[Layout.CHUNK * Layout.CHUNK];
		Map<Integer, Byte> ground = new HashMap<>();

		for (int i = 0; i < out.length; i++) {
			int on = s.coverage()[i];
			int ore = s.ore()[i];
			int tile = s.tile(i % Layout.CHUNK, i / Layout.CHUNK);

			if (on != 0) {
				Protos.EntityProto p = protos.entity(s.entities()[on - 1].proto());
				ModelInfo m = ModelInfo.of(p.name());

				if (p.entityClass() == Layout.CLASS_TREE) {
					crown(s, out, i);
				} else {
					out[i] = m != null && m.wild() != null ? Colours.wild(m.look()) : of(m);
				}
			} else if (out[i] == Colours.TREE) {
				continue;
			} else if (ore != 0) {
				out[i] = Colours.ore(protos.resources.get(ore - 1).name());
			} else {
				out[i] = tile == Layout.TILE_NONE ? Colours.NOTHING : ground.computeIfAbsent(tile, t -> Colours.ground(protos.tiles.get(t)));
			}
		}

		return out;
	}

	private static void crown(SimClient.Statics s, byte[] out, int at) {
		int x = at % Layout.CHUNK;
		int z = at / Layout.CHUNK;

		for (int oz = Math.max(0, z - 1); oz <= Math.min(Layout.CHUNK - 1, z + 1); oz++) {
			for (int ox = Math.max(0, x - 1); ox <= Math.min(Layout.CHUNK - 1, x + 1); ox++) {
				int i = oz * Layout.CHUNK + ox;

				if (i == at || s.coverage()[i] == 0 && s.ore()[i] == 0) {
					out[i] = Colours.TREE;
				}
			}
		}
	}

	private static byte of(@Nullable ModelInfo m) {
		return Colours.machine(m == null ? Look.plain() : m.look());
	}

	// ---- from what the game has loaded ----

	/**
	 * One chunk a tick at most. The one longest not looked at comes first, so that land
	 * which is not loaded keeps nothing else waiting.
	 */
	private void look(ClientLevel level, Want w) {
		List<Land> due = wanted(w).stream().filter(l -> now - l.asked >= (l.stale ? SEEN_AGE : LOOK_AGE))
				.sorted(Comparator.comparingInt((Land l) -> l.asked).thenComparingDouble(w::far)).toList();

		for (Land l : due) {
			l.asked = now;
			long start = System.nanoTime();
			byte[] dots = dots(level, l);

			if (dots != null) {
				nanos = System.nanoTime() - start;
				questions++;
				show(l, dots);
				return;
			}
		}
	}

	/** Null while none of it is loaded. What is missing stays as it was, and is looked for again soon. */
	private static byte @Nullable [] dots(ClientLevel level, Land l) {
		byte[] out = l.dots == null ? new byte[Layout.CHUNK * Layout.CHUNK] : l.dots.clone();
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		boolean any = false;
		l.stale = false;

		for (int part = 0; part < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE * 4; part++) {
			int x0 = Scale.block(l.cx * Layout.CHUNK) + part % (2 * Scale.BLOCKS_PER_TILE) * 16;
			int z0 = Scale.block(l.cz * Layout.CHUNK) + part / (2 * Scale.BLOCKS_PER_TILE) * 16;

			if (!(level.getChunkSource().getChunk(x0 >> 4, z0 >> 4, ChunkStatus.FULL, false) instanceof LevelChunk chunk)) {
				l.stale = true;
				continue;
			}

			any = true;

			for (int x = x0; x < x0 + 16; x += Scale.BLOCKS_PER_TILE) {
				int before = Integer.MIN_VALUE;

				for (int z = z0; z < z0 + 16; z += Scale.BLOCKS_PER_TILE) {
					int y = chunk.getHeight(Heightmap.Types.WORLD_SURFACE, x & 15, z & 15);
					BlockState s = chunk.getBlockState(pos.set(x, y, z));

					for (int k = 0; k < DEEP && Colours.color(s) == MapColor.NONE && y > level.getMinY(); k++) {
						s = chunk.getBlockState(pos.set(x, --y, z));
					}

					int deep = 0;

					while (deep < 10 && !chunk.getFluidState(pos.set(x, y - deep, z)).isEmpty()) {
						deep++;
					}

					// Like the game's maps: a slope to the north is dark, one to the south light, and deep water dark.
					MapColor.Brightness light = deep > 0 ? deep > 7 ? MapColor.Brightness.LOW : deep > 3 ? MapColor.Brightness.NORMAL : MapColor.Brightness.HIGH
							: before == Integer.MIN_VALUE || y == before ? MapColor.Brightness.NORMAL : y > before ? MapColor.Brightness.HIGH : MapColor.Brightness.LOW;
					before = y;
					out[Math.floorMod(Scale.tile(z), Layout.CHUNK) * Layout.CHUNK + Math.floorMod(Scale.tile(x), Layout.CHUNK)] = Colours.block(s, light);
				}
			}
		}

		return any ? out : null;
	}
}
