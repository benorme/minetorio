package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

/** What is to be built in a sim chunk, and the entities there that are to be taken away. What reaches over its edge is in the next one too. */
public record Planned(Ghost[] ghosts, int[] marked) {
	/** Something to be built. {@code entity} has the ghost's own number, {@code item} builds it, and it is to make {@code recipe}, -1 for none. */
	public record Ghost(ChunkData.Entity entity, int item, int recipe, int force) {
	}

	public static final Planned NONE = new Planned(new Ghost[0], new int[0]);

	public boolean isEmpty() {
		return this.ghosts.length == 0 && this.marked.length == 0;
	}

	static Planned parse(MemorySegment s) {
		if (s.byteSize() < 8) {
			return NONE;
		}

		Ghost[] ghosts = new Ghost[s.get(Layout.I32, 0)];
		long o = 4;

		for (int i = 0; i < ghosts.length; i++, o += Layout.PLANNED) {
			int recipe = Short.toUnsignedInt(s.get(Layout.U16, o + Layout.ENTITY + 2));
			ghosts[i] = new Ghost(ChunkData.Entity.read(s, o), Short.toUnsignedInt(s.get(Layout.U16, o + Layout.ENTITY)), recipe == 0xFFFF ? -1 : recipe,
					Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o + Layout.ENTITY + 4)));
		}

		int[] marked = new int[s.get(Layout.I32, o)];
		MemorySegment.copy(s, Layout.I32, o + 4, marked, 0, marked.length);
		return ghosts.length == 0 && marked.length == 0 ? NONE : new Planned(ghosts, marked);
	}
}
