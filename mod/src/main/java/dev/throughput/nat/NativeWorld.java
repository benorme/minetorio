package dev.throughput.nat;

import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.ToIntFunction;
import java.util.function.ToLongFunction;
import org.jspecify.annotations.Nullable;

/**
 * Owns one core handle. Every call holds the read side of a lock and
 * {@link #close} takes the write side, so the handle cannot be freed under a
 * running call on another thread. Calls after closing return empty results.
 *
 * <p>If the core fails internally it refuses everything from then on. Calls then
 * return empty results too, and {@link #failure} says what happened.
 */
public final class NativeWorld implements AutoCloseable {
	private static volatile Native lib;

	private final ReentrantReadWriteLock lock = new ReentrantReadWriteLock();
	private MemorySegment handle;
	private volatile @Nullable String failure;

	/** Must be called once before any world is opened. */
	public static synchronized void loadLibrary(Path cacheDir) throws IOException {
		if (lib == null) {
			lib = new Native(NativeLibrary.extract(cacheDir));
		}
	}

	/** Whether there is a core at all: without its library the mod does nothing. */
	public static boolean loaded() {
		return lib != null;
	}

	static Native library() {
		Native l = lib;

		if (l == null) {
			throw new IllegalStateException("The native core is not loaded");
		}

		return l;
	}

	private NativeWorld(MemorySegment handle) {
		this.handle = handle;
	}

	/** The path {@code demo} opens the built-in demo world. */
	public static NativeWorld fromBundle(String path) throws IOException {
		return open(path, true);
	}

	/** A stored world of any form that opens. What the rules of an older one lack have the values that the core states for them. */
	public static NativeWorld load(Path path) throws IOException {
		return open(path.toString(), false);
	}

	/** The form of a stored world if it is older than today's, else 0. An error says why it does not open. */
	public static int form(Path path) throws IOException {
		if (lib == null) {
			throw new IOException("The native core is not loaded");
		}

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment p = utf8(arena, path.toString());
			return opened(lib.worldForm(p, (int) p.byteSize()));
		}
	}

	/** As {@link #load(Path)}, but what the rules of an older world lack is taken from those of {@code rules}, by name. */
	public static NativeWorld load(Path path, @Nullable NativeWorld rules) throws IOException {
		if (rules == null) {
			return load(path);
		}

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment p = utf8(arena, path.toString());
			MemorySegment out = arena.allocate(ValueLayout.ADDRESS);
			opened(rules.call(w -> lib.worldOpen(p, (int) p.byteSize(), w, out)));
			return new NativeWorld(out.get(ValueLayout.ADDRESS, 0));
		}
	}

	private static int opened(int rc) throws IOException {
		if (rc < 0) {
			throw new IOException("The core could not open the factory: " + lib.lastError());
		}

		return rc;
	}

	/** What was done to a world of an older form when it was opened: lines for the log. */
	public String told() {
		return new String(query(4096, (w, buf, cap) -> lib.worldTold(w, buf, cap)).toArray(ValueLayout.JAVA_BYTE), StandardCharsets.UTF_8);
	}

	/** A new world with the prototypes of this one and nothing built. With {@code open} all can be built in it, at its plain speed; else nothing is known. */
	public NativeWorld fresh(boolean open) throws IOException {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment out = arena.allocate(ValueLayout.ADDRESS);

			if (call(w -> lib.worldFresh(w, open ? 1 : 0, out)) < 0) {
				throw new IOException("The core could not begin a factory: " + lib.lastError());
			}

			return new NativeWorld(out.get(ValueLayout.ADDRESS, 0));
		}
	}

	private static NativeWorld open(String path, boolean bundle) throws IOException {
		if (lib == null) {
			throw new IOException("The native core is not loaded");
		}

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment p = utf8(arena, path);
			MemorySegment out = arena.allocate(ValueLayout.ADDRESS);
			int len = (int) p.byteSize();
			opened(bundle ? lib.worldFromBundle(p, len, out) : lib.worldLoad(p, len, out));
			return new NativeWorld(out.get(ValueLayout.ADDRESS, 0));
		}
	}

	private static MemorySegment utf8(Arena arena, String s) {
		return arena.allocateFrom(ValueLayout.JAVA_BYTE, s.getBytes(StandardCharsets.UTF_8));
	}

	@Override
	public void close() {
		this.lock.writeLock().lock();

		try {
			if (this.handle != null) {
				lib.worldFree(this.handle);
				this.handle = null;
			}
		} finally {
			this.lock.writeLock().unlock();
		}
	}

	private int call(ToIntFunction<MemorySegment> f) {
		this.lock.readLock().lock();

		try {
			return this.handle == null ? 0 : check(f.applyAsInt(this.handle));
		} finally {
			this.lock.readLock().unlock();
		}
	}

	/** Remembers the first sign of a failed core. On the calling thread. */
	private int check(int rc) {
		if (rc == Layout.E_POISONED && this.failure == null) {
			this.failure = lib.lastError();
		}

		return rc;
	}

	/** Why the core stopped for good, or null while it works. */
	public @Nullable String failure() {
		return this.failure;
	}

	/** What a save of the world holds as it stands now. The world waits for this call only. */
	public Copy copy() throws IOException {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment out = arena.allocate(ValueLayout.ADDRESS);

			if (call(w -> lib.worldCopy(w, out)) < 0) {
				throw new IOException("the core has failed: " + lib.lastError());
			}

			MemorySegment copy = out.get(ValueLayout.ADDRESS, 0);

			if (copy.address() == 0) {
				throw new IOException("the factory is closed");
			}

			return new Copy(copy);
		}
	}

	/** A world as it stood between two ticks. It outlives the world, and one thread at a time may use it. */
	public static final class Copy implements AutoCloseable {
		private MemorySegment handle;

		private Copy(MemorySegment handle) {
			this.handle = handle;
		}

		/** Writes the save into a file; what an error leaves behind is not whole. */
		public void write(Path file) throws IOException {
			try (Arena arena = Arena.ofConfined()) {
				MemorySegment p = utf8(arena, file.toString());

				if (lib.copyWrite(this.handle, p, (int) p.byteSize()) < 0) {
					throw new IOException(lib.lastError());
				}
			}
		}

		@Override
		public void close() {
			lib.copyFree(this.handle);
			this.handle = MemorySegment.NULL;
		}
	}

	/** Runs exactly one tick; false once the core has failed. Tick thread only. */
	public boolean tick() {
		return call(w -> lib.tick(w)) >= 0;
	}

	/** The next tick to run; 0 when closed or failed. */
	public long now() {
		return number(w -> lib.now(w));
	}

	/** 0 when closed or failed. */
	public long checksum() {
		return number(w -> lib.checksum(w));
	}

	private long number(ToLongFunction<MemorySegment> f) {
		this.lock.readLock().lock();

		try {
			long v = this.handle == null ? 0 : f.applyAsLong(this.handle);

			if (v == Layout.E_POISONED) {
				check(Layout.E_POISONED);
				return 0;
			}

			return v;
		} finally {
			this.lock.readLock().unlock();
		}
	}

	/** One encoded action. False if the core could not read it. */
	public boolean pushAction(byte[] action) {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment a = arena.allocateFrom(ValueLayout.JAVA_BYTE, action);
			return call(w -> lib.actionPush(w, a, action.length)) >= 0;
		}
	}

	/** Bytes of whole events written to {@code buf}; 0 when there are none. */
	public int drainEvents(MemorySegment buf) {
		return call(w -> lib.eventsDrain(w, buf, (int) buf.byteSize()));
	}

	/** Radii in chunks: {@code near} for arms, machines and robots, {@code items} for belt items, at most {@code near}. */
	public void setView(int view, int surface, int cx, int cz, int near, int items) {
		call(w -> lib.viewSet(w, view, (short) surface, cx, cz, (short) near, (short) items));
	}

	/**
	 * Brings {@code into} up to the latest frame, copying what changed. One thread
	 * per view, and one {@code SectionFrame} per view.
	 */
	public void copySections(int view, SectionFrame into) {
		this.lock.readLock().lock();

		try {
			if (this.handle == null || check(lib.frameAcquire(this.handle, view, into.ptrOut, into.lenOut)) < 0) {
				into.clear();
				return;
			}

			long len = Integer.toUnsignedLong(into.lenOut.get(ValueLayout.JAVA_INT, 0));
			into.update(into.ptrOut.get(ValueLayout.ADDRESS, 0).reinterpret(len));
		} finally {
			this.lock.readLock().unlock();
		}
	}

	/** The same as flat lists; see {@link Frame} for what that costs. */
	public void copyFrame(int view, Frame into) {
		copySections(view, into.sections);

		if (into.sections.sections.length == 0) {
			into.clear();
		} else {
			into.flatten();
		}
	}

	@FunctionalInterface
	private interface Query {
		int run(MemorySegment w, MemorySegment buf, int cap);
	}

	/** Room for the fullest chunk of a big base, so that hardly any is asked for twice. */
	private static final int MARKS_GUESS = 1 << 15;

	/** Grows until the answer fits. Empty when closed or not found. */
	private MemorySegment query(int guess, Query q) {
		for (int cap = guess;; cap *= 2) {
			MemorySegment buf = Arena.ofAuto().allocate(cap);
			int size = cap;
			int n = call(w -> q.run(w, buf, size));

			if (n >= 0) {
				return buf.asSlice(0, n);
			} else if (n != Layout.E_SMALL) {
				return MemorySegment.NULL;
			}
		}
	}

	public ChunkData queryChunk(int surface, int cx, int cz) {
		return ChunkData.parse(cx, cz, query(8192, (w, buf, cap) -> lib.queryChunk(w, (short) surface, cx, cz, buf, cap)));
	}

	/** What is to be built and taken away in a sim chunk; {@link dev.throughput.sim.SimEvent.PlansChanged} tells when it is another. */
	public Planned queryPlanned(int surface, int cx, int cz) {
		return Planned.parse(query(1024, (w, buf, cap) -> lib.queryPlanned(w, (short) surface, cx, cz, buf, cap)));
	}

	/** What a GUI shows about one entity; null when there is no such entity. */
	public @Nullable EntityDetail queryEntity(int entity) {
		MemorySegment s = query(1024, (w, buf, cap) -> lib.queryEntity(w, entity, buf, cap));
		return s.byteSize() == 0 ? null : EntityDetail.parse(s);
	}

	/** What a force has seen of a surface. Waits for a tick in progress. */
	public Seen querySeen(int force, int surface) {
		return Seen.parse(query(8192, (w, buf, cap) -> lib.querySeen(w, (byte) force, (short) surface, buf, cap)));
	}

	/** What a force has researched and what its players can make by hand; null when there is no such force. */
	public @Nullable ForceDetail queryForce(int force) {
		MemorySegment s = query(4096, (w, buf, cap) -> lib.queryForce(w, force, buf, cap));
		return s.byteSize() == 0 ? null : ForceDetail.parse(force, s);
	}

	/** What the Alt view shows in a sim chunk, or null if that still has the sum {@code known}. */
	public @Nullable Marks queryMarks(int surface, int cx, int cz, long known) {
		return Marks.parse(query(MARKS_GUESS, (w, buf, cap) -> lib.queryMarks(w, (short) surface, cx, cz, buf, cap)), known);
	}

	/** The same for entities by id. */
	public @Nullable Marks queryMarksOf(int[] ids, long known) {
		MemorySegment in = Arena.ofAuto().allocateFrom(ValueLayout.JAVA_INT, ids);
		return Marks.parse(query(MARKS_GUESS, (w, buf, cap) -> lib.queryMarksOf(w, in, ids.length, buf, cap)), known);
	}

	/**
	 * Where the entity {@code to} takes a wire of a kind ({@code Layout.WIRE_*}), and what a click there would do if the wire has begun
	 * at {@code from}, -1 if it has not. Null when there is no such entity.
	 */
	public @Nullable WirePlaces queryWiring(int kind, int from, int to) {
		MemorySegment s = query(64, (w, buf, cap) -> lib.queryWiring(w, kind, from, to, buf, cap));
		return s.byteSize() == 0 ? null : WirePlaces.parse(s);
	}

	/** Whether anything set on the one goes over to the other: 1 or 0; negative if one of them is gone. Of one and itself: whether it has anything set. */
	public int queryCopying(int from, int to) {
		this.lock.readLock().lock();

		try {
			return this.handle == null ? -1 : check(lib.queryCopying(this.handle, from, to));
		} finally {
			this.lock.readLock().unlock();
		}
	}

	/** The force a player belongs to, a row of {@link Protos#forces}; -1 when closed or failed. */
	public int playerForce(int player) {
		this.lock.readLock().lock();

		try {
			return this.handle == null ? -1 : Math.max(-1, check(lib.playerForce(this.handle, (short) player)));
		} finally {
			this.lock.readLock().unlock();
		}
	}

	MemorySegment protoTable(int kind) {
		return query(65536, (w, buf, cap) -> lib.protoTable(w, kind, buf, cap));
	}

	/**
	 * Times are per {@code tp_tick} call; {@code stageNanos} are totals since the
	 * world was opened, over {@code ticksRun} ticks, in {@link #STAGES} order.
	 */
	public record Stats(long tick, int entities, int beltItems, long lastTickNanos, long avgTickNanos, int frameBytes, int pendingEvents,
			long avgFrameNanos, long ticksRun, long timersFired, long woken, long deferred, long popped, long[] stageNanos) {
		static final Stats EMPTY = new Stats(0, 0, 0, 0, 0, 0);

		/** For worlds that are not simulated. */
		public Stats(long tick, int entities, int beltItems, long lastTickNanos, long avgTickNanos, int frameBytes) {
			this(tick, entities, beltItems, lastTickNanos, avgTickNanos, frameBytes, 0, 0, 0, 0, 0, 0, 0, new long[0]);
		}
	}

	public static final List<String> STAGES = List.of("actions", "power", "deadlines", "belts", "wake", "fluids", "circuits", "trains", "robots",
			"combat", "space", "statistics");

	/**
	 * The answer to a question about the statistics, as JSON; how to ask is in {@code scripts/README.md}. Waits for a tick that is
	 * running, so not for the threads that draw or tick.
	 *
	 * @throws IllegalArgumentException for a question it does not understand, saying why
	 */
	public String statistics(String question) {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment q = utf8(arena, question);

			for (int cap = 1 << 18;; cap *= 4) {
				MemorySegment buf = arena.allocate(cap);
				int size = cap;
				int n = call(w -> lib.statistics(w, q, (int) q.byteSize(), buf, size));

				if (n >= 0) {
					return n == 0 ? "{}" : new String(buf.asSlice(0, n).toArray(ValueLayout.JAVA_BYTE), StandardCharsets.UTF_8);
				} else if (n != Layout.E_SMALL) {
					throw new IllegalArgumentException(lib.lastError());
				}
			}
		}
	}

	public Stats stats() {
		MemorySegment s = query(256, (w, buf, cap) -> lib.stats(w, buf, cap));

		if (s.byteSize() < Layout.STATS) {
			return Stats.EMPTY;
		}

		long[] stages = new long[s.get(Layout.I32, 88)];
		MemorySegment.copy(s, Layout.I64, Layout.STATS, stages, 0, stages.length);
		return new Stats(s.get(Layout.I64, 0), s.get(Layout.I32, 8), s.get(Layout.I32, 12), s.get(Layout.I64, 16), s.get(Layout.I64, 24),
				s.get(Layout.I32, 32), s.get(Layout.I32, 36), s.get(Layout.I64, 40), s.get(Layout.I64, 48), s.get(Layout.I64, 56),
				s.get(Layout.I64, 64), s.get(Layout.I64, 72), s.get(Layout.I64, 80), stages);
	}
}
