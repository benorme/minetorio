package dev.throughput.nat;

import static java.lang.foreign.ValueLayout.ADDRESS;
import static java.lang.foreign.ValueLayout.JAVA_BYTE;
import static java.lang.foreign.ValueLayout.JAVA_INT;
import static java.lang.foreign.ValueLayout.JAVA_LONG;
import static java.lang.foreign.ValueLayout.JAVA_SHORT;

import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

/**
 * Every binding to the core, one method per C function, nothing else. Use
 * {@link NativeWorld} instead: it owns the handle and makes closing safe.
 */
final class Native {
	private static final MemoryLayout[] NO_ARGS = {};

	private final Linker linker = Linker.nativeLinker();
	private final SymbolLookup lookup;

	private final MethodHandle lastError;
	private final MethodHandle exportAssemble;
	private final MethodHandle worldFromBundle;
	private final MethodHandle worldLoad;
	private final MethodHandle worldForm;
	private final MethodHandle worldOpen;
	private final MethodHandle worldTold;
	private final MethodHandle worldFresh;
	private final MethodHandle worldFree;
	private final MethodHandle worldCopy;
	private final MethodHandle copyWrite;
	private final MethodHandle copyFree;
	private final MethodHandle tick;
	private final MethodHandle now;
	private final MethodHandle checksum;
	private final MethodHandle actionPush;
	private final MethodHandle eventsDrain;
	private final MethodHandle viewSet;
	private final MethodHandle frameAcquire;
	private final MethodHandle queryChunk;
	private final MethodHandle queryPlanned;
	private final MethodHandle queryEntity;
	private final MethodHandle queryForce;
	private final MethodHandle queryMarks;
	private final MethodHandle queryMarksOf;
	private final MethodHandle queryWiring;
	private final MethodHandle queryCopying;
	private final MethodHandle protoTable;
	private final MethodHandle playerForce;
	private final MethodHandle querySeen;
	private final MethodHandle stats;
	private final MethodHandle landReach;
	private final MethodHandle landPatches;
	private final MethodHandle landPatch;
	private final MethodHandle landChunk;
	private final MethodHandle statistics;

	Native(Path library) {
		this.lookup = SymbolLookup.libraryLookup(library, Arena.global());

		int abi;

		try {
			abi = (int) bind("tp_abi_version", FunctionDescriptor.of(JAVA_INT, NO_ARGS), true).invokeExact();
		} catch (Throwable t) {
			throw rethrow(t);
		}

		if (abi != Layout.ABI_VERSION) {
			throw new IllegalStateException("Core ABI " + abi + ", expected " + Layout.ABI_VERSION);
		}

		FunctionDescriptor open = FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS);
		FunctionDescriptor buffer = FunctionDescriptor.of(JAVA_INT, ADDRESS, ADDRESS, JAVA_INT);
		FunctionDescriptor keyed = FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS, JAVA_INT);
		this.lastError = bind("tp_last_error", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT), false);
		this.exportAssemble = bind("tp_export_assemble", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS, JAVA_INT, ADDRESS, JAVA_INT, ADDRESS), false);
		this.worldFromBundle = bind("tp_world_from_bundle", open, false);
		this.worldLoad = bind("tp_world_load", open, false);
		this.worldForm = bind("tp_world_form", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT), false);
		this.worldOpen = bind("tp_world_open", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS, ADDRESS), false);
		this.worldTold = bind("tp_world_told", buffer, false);
		this.worldFresh = bind("tp_world_fresh", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS), false);
		this.worldFree = bind("tp_world_free", FunctionDescriptor.ofVoid(ADDRESS), false);
		this.worldCopy = bind("tp_world_copy", FunctionDescriptor.of(JAVA_INT, ADDRESS, ADDRESS), false);
		this.copyWrite = bind("tp_copy_write", buffer, false);
		this.copyFree = bind("tp_copy_free", FunctionDescriptor.ofVoid(ADDRESS), false);
		this.tick = bind("tp_tick", FunctionDescriptor.of(JAVA_INT, ADDRESS), false);
		// Critical calls skip the thread-state change, which also stalls GC
		// safepoints while they run: only for calls that never take a lock.
		this.now = bind("tp_now", FunctionDescriptor.of(JAVA_LONG, ADDRESS), true);
		this.frameAcquire = bind("tp_frame_acquire", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS, ADDRESS), true);
		this.checksum = bind("tp_checksum", FunctionDescriptor.of(JAVA_LONG, ADDRESS), false);
		this.actionPush = bind("tp_action_push", buffer, false);
		this.eventsDrain = bind("tp_events_drain", buffer, false);
		this.viewSet = bind("tp_view_set",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_SHORT, JAVA_INT, JAVA_INT, JAVA_SHORT, JAVA_SHORT), false);
		this.queryChunk = bind("tp_query_chunk",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_SHORT, JAVA_INT, JAVA_INT, ADDRESS, JAVA_INT), false);
		this.queryPlanned = bind("tp_query_planned",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_SHORT, JAVA_INT, JAVA_INT, ADDRESS, JAVA_INT), false);
		this.queryEntity = bind("tp_query_entity", keyed, false);
		this.queryForce = bind("tp_query_force", keyed, false);
		this.queryMarks = bind("tp_query_marks",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_SHORT, JAVA_INT, JAVA_INT, ADDRESS, JAVA_INT), false);
		this.queryMarksOf = bind("tp_query_marks_of", FunctionDescriptor.of(JAVA_INT, ADDRESS, ADDRESS, JAVA_INT, ADDRESS, JAVA_INT), false);
		this.queryWiring = bind("tp_query_wiring", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_INT, JAVA_INT, ADDRESS, JAVA_INT), false);
		this.queryCopying = bind("tp_query_copying", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_INT), false);
		this.protoTable = bind("tp_proto_table", keyed, false);
		this.playerForce = bind("tp_player_force", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_SHORT), false);
		this.querySeen = bind("tp_query_seen", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_BYTE, JAVA_SHORT, ADDRESS, JAVA_INT), false);
		this.stats = bind("tp_stats", buffer, false);
		// They take no lock and some microseconds, and write straight into arrays.
		this.landReach = onArrays("tp_land_reach", FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, ADDRESS));
		this.landPatches = onArrays("tp_land_patches",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_INT, JAVA_INT, JAVA_INT, JAVA_INT, ADDRESS, JAVA_INT));
		this.landPatch = onArrays("tp_land_patch",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_LONG, JAVA_INT, JAVA_INT, JAVA_INT, JAVA_INT, ADDRESS, ADDRESS, JAVA_INT));
		this.landChunk = onArrays("tp_land_chunk",
				FunctionDescriptor.of(JAVA_INT, ADDRESS, JAVA_INT, JAVA_INT, JAVA_INT, ADDRESS, ADDRESS, ADDRESS, JAVA_INT));
		this.statistics = bind("tp_statistics", FunctionDescriptor.of(JAVA_INT, ADDRESS, ADDRESS, JAVA_INT, ADDRESS, JAVA_INT), false);
	}

	private MethodHandle bind(String name, FunctionDescriptor type, boolean critical) {
		MemorySegment symbol = this.lookup.findOrThrow(name);
		return critical
				? this.linker.downcallHandle(symbol, type, Linker.Option.critical(false))
				: this.linker.downcallHandle(symbol, type);
	}

	private MethodHandle onArrays(String name, FunctionDescriptor type) {
		return this.linker.downcallHandle(this.lookup.findOrThrow(name), type, Linker.Option.critical(true));
	}

	/** Downcalls declare Throwable but only ever throw unchecked. */
	private static RuntimeException rethrow(Throwable t) {
		if (t instanceof Error e) {
			throw e;
		}

		return t instanceof RuntimeException r ? r : new IllegalStateException(t);
	}

	/** Text of the last failed call on this thread, so ask right after it. */
	String lastError() {
		try (Arena arena = Arena.ofConfined()) {
			MemorySegment buf = arena.allocate(4096);
			int n = (int) this.lastError.invokeExact(buf, (int) buf.byteSize());
			return new String(buf.asSlice(0, n).toArray(JAVA_BYTE), StandardCharsets.UTF_8);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int landReach(MemorySegment settings, MemorySegment out) {
		try {
			return (int) this.landReach.invokeExact(settings, (int) settings.byteSize(), out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int landPatches(MemorySegment settings, int x0, int z0, int x1, int z1, MemorySegment buf) {
		try {
			return (int) this.landPatches.invokeExact(settings, (int) settings.byteSize(), x0, z0, x1, z1, buf, (int) buf.byteSize());
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int landPatch(MemorySegment settings, long id, int x0, int z0, int x1, int z1, MemorySegment amounts, MemorySegment wells) {
		try {
			return (int) this.landPatch.invokeExact(settings, (int) settings.byteSize(), id, x0, z0, x1, z1, amounts, wells, (int) wells.byteSize());
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int landChunk(MemorySegment settings, int cx, int cz, MemorySegment kinds, MemorySegment amounts, MemorySegment wells) {
		try {
			return (int) this.landChunk.invokeExact(settings, (int) settings.byteSize(), cx, cz, kinds, amounts, wells, (int) wells.byteSize());
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldFromBundle(MemorySegment path, int len, MemorySegment out) {
		try {
			return (int) this.worldFromBundle.invokeExact(path, len, out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldFresh(MemorySegment world, int researched, MemorySegment out) {
		try {
			return (int) this.worldFresh.invokeExact(world, researched, out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int exportAssemble(MemorySegment raw, MemorySegment scriptOutput, MemorySegment bundle, MemorySegment watch) {
		try {
			return (int) this.exportAssemble.invokeExact(raw, (int) raw.byteSize(), scriptOutput, (int) scriptOutput.byteSize(), bundle, (int) bundle.byteSize(), watch);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldLoad(MemorySegment path, int len, MemorySegment out) {
		try {
			return (int) this.worldLoad.invokeExact(path, len, out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldForm(MemorySegment path, int len) {
		try {
			return (int) this.worldForm.invokeExact(path, len);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldOpen(MemorySegment path, int len, MemorySegment rules, MemorySegment out) {
		try {
			return (int) this.worldOpen.invokeExact(path, len, rules, out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldTold(MemorySegment world, MemorySegment out, int cap) {
		try {
			return (int) this.worldTold.invokeExact(world, out, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int worldCopy(MemorySegment world, MemorySegment out) {
		try {
			return (int) this.worldCopy.invokeExact(world, out);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int copyWrite(MemorySegment copy, MemorySegment path, int len) {
		try {
			return (int) this.copyWrite.invokeExact(copy, path, len);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	void copyFree(MemorySegment copy) {
		try {
			this.copyFree.invokeExact(copy);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	void worldFree(MemorySegment w) {
		try {
			this.worldFree.invokeExact(w);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int tick(MemorySegment w) {
		try {
			return (int) this.tick.invokeExact(w);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	long now(MemorySegment w) {
		try {
			return (long) this.now.invokeExact(w);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	long checksum(MemorySegment w) {
		try {
			return (long) this.checksum.invokeExact(w);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int actionPush(MemorySegment w, MemorySegment buf, int len) {
		try {
			return (int) this.actionPush.invokeExact(w, buf, len);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int eventsDrain(MemorySegment w, MemorySegment buf, int cap) {
		try {
			return (int) this.eventsDrain.invokeExact(w, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int viewSet(MemorySegment w, int view, short surface, int cx, int cz, short near, short far) {
		try {
			return (int) this.viewSet.invokeExact(w, view, surface, cx, cz, near, far);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int frameAcquire(MemorySegment w, int view, MemorySegment ptr, MemorySegment len) {
		try {
			return (int) this.frameAcquire.invokeExact(w, view, ptr, len);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryChunk(MemorySegment w, short surface, int cx, int cz, MemorySegment buf, int cap) {
		try {
			return (int) this.queryChunk.invokeExact(w, surface, cx, cz, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryPlanned(MemorySegment w, short surface, int cx, int cz, MemorySegment buf, int cap) {
		try {
			return (int) this.queryPlanned.invokeExact(w, surface, cx, cz, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryMarks(MemorySegment w, short surface, int cx, int cz, MemorySegment buf, int cap) {
		try {
			return (int) this.queryMarks.invokeExact(w, surface, cx, cz, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryMarksOf(MemorySegment w, MemorySegment ids, int n, MemorySegment buf, int cap) {
		try {
			return (int) this.queryMarksOf.invokeExact(w, ids, n, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryWiring(MemorySegment w, int kind, int from, int to, MemorySegment buf, int cap) {
		try {
			return (int) this.queryWiring.invokeExact(w, kind, from, to, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryCopying(MemorySegment w, int from, int to) {
		try {
			return (int) this.queryCopying.invokeExact(w, from, to);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryEntity(MemorySegment w, int entity, MemorySegment buf, int cap) {
		try {
			return (int) this.queryEntity.invokeExact(w, entity, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int queryForce(MemorySegment w, int force, MemorySegment buf, int cap) {
		try {
			return (int) this.queryForce.invokeExact(w, force, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int protoTable(MemorySegment w, int kind, MemorySegment buf, int cap) {
		try {
			return (int) this.protoTable.invokeExact(w, kind, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int querySeen(MemorySegment w, byte force, short surface, MemorySegment buf, int cap) {
		try {
			return (int) this.querySeen.invokeExact(w, force, surface, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int playerForce(MemorySegment w, short player) {
		try {
			return (int) this.playerForce.invokeExact(w, player);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int statistics(MemorySegment w, MemorySegment question, int len, MemorySegment buf, int cap) {
		try {
			return (int) this.statistics.invokeExact(w, question, len, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}

	int stats(MemorySegment w, MemorySegment buf, int cap) {
		try {
			return (int) this.stats.invokeExact(w, buf, cap);
		} catch (Throwable t) {
			throw rethrow(t);
		}
	}
}
