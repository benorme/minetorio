package dev.throughput.nat;

import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.ToIntFunction;

/**
 * Owns one core handle. Every call holds the read side of a lock and
 * {@link #close} takes the write side, so the handle cannot be freed under a
 * running call on another thread. Calls after closing return empty results.
 */
public final class NativeWorld implements AutoCloseable {
	private static volatile Native lib;

	private final ReentrantReadWriteLock lock = new ReentrantReadWriteLock();
	private MemorySegment handle;

	/** Must be called once before any world is opened. */
	public static synchronized void loadLibrary(Path cacheDir) throws IOException {
		if (lib == null) {
			lib = new Native(NativeLibrary.extract(cacheDir));
		}
	}

	private NativeWorld(MemorySegment handle) {
		this.handle = handle;
	}

	public static NativeWorld fromBundle(String path) throws IOException {
		return open(path, true);
	}

	public static NativeWorld load(Path path) throws IOException {
		return open(path.toString(), false);
	}

	private static NativeWorld open(String path, boolean bundle) throws IOException {
		if (lib == null) {
			throw new IOException("The native core is not loaded");
		}

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment p = utf8(arena, path);
			MemorySegment out = arena.allocate(ValueLayout.ADDRESS);
			int len = (int) p.byteSize();
			int rc = bundle ? lib.worldFromBundle(p, len, out) : lib.worldLoad(p, len, out);

			if (rc < 0) {
				throw new IOException("The core could not open " + path + " (error " + rc + ")");
			}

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
			return this.handle == null ? 0 : f.applyAsInt(this.handle);
		} finally {
			this.lock.readLock().unlock();
		}
	}

	public void save(Path path) throws IOException {
		int rc;

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment p = utf8(arena, path.toString());
			rc = call(w -> lib.worldSave(w, p, (int) p.byteSize()));
		}

		if (rc < 0) {
			throw new IOException("The core could not save to " + path + " (error " + rc + ")");
		}
	}

	/** Runs exactly one tick. Only the tick thread may call this. */
	public void tick() {
		call(w -> lib.tick(w));
	}

	public long now() {
		this.lock.readLock().lock();

		try {
			return this.handle == null ? 0 : lib.now(this.handle);
		} finally {
			this.lock.readLock().unlock();
		}
	}

	public long checksum() {
		this.lock.readLock().lock();

		try {
			return this.handle == null ? 0 : lib.checksum(this.handle);
		} finally {
			this.lock.readLock().unlock();
		}
	}

	public int pushAction(byte[] action) {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment a = arena.allocateFrom(ValueLayout.JAVA_BYTE, action);
			return call(w -> lib.actionPush(w, a, action.length));
		}
	}

	/** Bytes of whole events written to {@code buf}; 0 when there are none. */
	public int drainEvents(MemorySegment buf) {
		return call(w -> lib.eventsDrain(w, buf, (int) buf.byteSize()));
	}

	public void setView(int view, int surface, int cx, int cz, int near, int far) {
		call(w -> lib.viewSet(w, view, (short) surface, cx, cz, (short) near, (short) far));
	}

	/** Copies the latest frame, so it outlives the handle. One thread per view. */
	public void copyFrame(int view, Frame into) {
		this.lock.readLock().lock();

		try {
			if (this.handle == null || lib.frameAcquire(this.handle, view, into.ptrOut, into.lenOut) < 0) {
				into.clear();
				return;
			}

			long len = Integer.toUnsignedLong(into.lenOut.get(ValueLayout.JAVA_INT, 0));
			into.set(into.ptrOut.get(ValueLayout.ADDRESS, 0).reinterpret(len));
		} finally {
			this.lock.readLock().unlock();
		}
	}

	@FunctionalInterface
	private interface Query {
		int run(MemorySegment w, MemorySegment buf, int cap);
	}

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

	/** Raw {@code tp_query_entity} record; empty when there is no such entity. */
	public MemorySegment queryEntity(int entity) {
		return query(256, (w, buf, cap) -> lib.queryEntity(w, entity, buf, cap));
	}

	MemorySegment protoTable(int kind) {
		return query(65536, (w, buf, cap) -> lib.protoTable(w, kind, buf, cap));
	}

	public record Stats(long tick, int entities, int beltItems, long lastTickNanos, long avgTickNanos, int frameBytes) {
		static final Stats EMPTY = new Stats(0, 0, 0, 0, 0, 0);
	}

	public Stats stats() {
		MemorySegment s = query(64, (w, buf, cap) -> lib.stats(w, buf, cap));
		return s.byteSize() < 40 ? Stats.EMPTY : new Stats(s.get(Layout.I64, 0), s.get(Layout.I32, 8), s.get(Layout.I32, 12),
				s.get(Layout.I64, 16), s.get(Layout.I64, 24), s.get(Layout.I32, 32));
	}
}
