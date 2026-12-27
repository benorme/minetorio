package dev.throughput.sim;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.function.Consumer;

/** Decoded side effects of the sim. */
public sealed interface SimEvent {
	/** {@code entity} is the record after the event, or as it was if removed. */
	record EntityEvent(byte kind, int surface, ChunkData.Entity entity) implements SimEvent {
	}

	record GiveItems(int player, int item, int quality, int count) implements SimEvent {
	}

	static void decode(MemorySegment s, Consumer<SimEvent> out) {
		for (long o = 0; o < s.byteSize();) {
			byte kind = s.get(ValueLayout.JAVA_BYTE, o);
			long p = o + Layout.EVENT_HEADER;
			o = p + Short.toUnsignedInt(s.get(Layout.U16, o + 2));

			switch (kind) {
			case Layout.EV_BUILT, Layout.EV_REMOVED, Layout.EV_CHANGED ->
				out.accept(new EntityEvent(kind, Short.toUnsignedInt(s.get(Layout.U16, p)), ChunkData.Entity.read(s, p + 2)));
			case Layout.EV_GIVE_ITEMS -> out.accept(new GiveItems(Short.toUnsignedInt(s.get(Layout.U16, p)),
					Short.toUnsignedInt(s.get(Layout.U16, p + 2)), s.get(ValueLayout.JAVA_BYTE, p + 4), s.get(Layout.I32, p + 6)));
			default -> {
				// A newer core may add kinds; the length lets us step over them.
			}
			}
		}
	}
}
