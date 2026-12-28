package dev.throughput.nat;

import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

/** Puts what the exporter mod wrote and the game's own lists together into the folder that {@link NativeWorld#fromBundle} reads. Any thread may ask how far it is, or stop it. */
public final class Assembly implements AutoCloseable {
	private static final VarHandle INT = ValueLayout.JAVA_INT.varHandle();
	private final Arena arena = Arena.ofShared();
	private final MemorySegment watch = this.arena.allocate(8, 4);

	/** From 0 to 1. */
	public float done() {
		return (int) INT.getVolatile(this.watch, 0L) / 1000f;
	}

	public void stop() {
		INT.setVolatile(this.watch, 4L, 1);
	}

	/** False if it was stopped. What is in {@code bundle} is whole only after true. */
	public boolean run(Path raw, Path scriptOutput, Path bundle) throws IOException {
		try (Arena a = Arena.ofConfined()) {
			Native lib = NativeWorld.library();
			int rc = lib.exportAssemble(utf8(a, raw), utf8(a, scriptOutput), utf8(a, bundle), this.watch);

			if (rc < 0 && rc != Layout.E_STOPPED) {
				throw new IOException(lib.lastError());
			}

			return rc >= 0;
		}
	}

	private static MemorySegment utf8(Arena arena, Path p) {
		return arena.allocateFrom(ValueLayout.JAVA_BYTE, p.toString().getBytes(StandardCharsets.UTF_8));
	}

	/** Only once {@link #run} has returned and nobody asks any more. */
	@Override
	public void close() {
		this.arena.close();
	}
}
