package dev.throughput.client;

import java.util.List;

/** Everything that moves at one tick, by sim chunk. Units are those of the C ABI's frame. */
public interface SimFrame {
	long tick();

	/** The object for a chunk stays the same while it is in view. */
	List<? extends SimSection> sections();
}
