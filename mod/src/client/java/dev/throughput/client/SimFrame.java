package dev.throughput.client;

import java.util.List;

/** Everything that moves at one tick, by sim chunk. Units are those of the C ABI's frame. */
public interface SimFrame {
	long tick();

	/** The object for a chunk stays the same while it is in view. */
	List<? extends SimSection> sections();

	/** Heading of a gun in turns clockwise from north. The core has none yet. */
	default float aim(int entity) {
		return 0;
	}

	/** Tiles a creature has moved. The core has none yet; rolling stock is followed by the renderer. */
	default float travel(int entity) {
		return 0;
	}
}
