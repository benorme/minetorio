package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import org.jspecify.annotations.Nullable;

/** What the Alt view shows of some entities, as {@code tp_query_marks} gives it. {@code sum} tells one answer from another. */
public record Marks(long sum, Entity[] entities) {
	/** {@code x} and {@code z} are the middle of its footprint in 1/256 tile. */
	public record Entity(int id, int proto, int x, int z, int dir, int quality, Mark[] marks) {
	}

	/** {@code place}, {@code kind} and what {@code id} means are {@code Layout.MARK_*}; {@code quality} is -1 for the ordinary one. */
	public record Mark(int place, int kind, int quality, int flags, int id, @Nullable String text) {
		public boolean leave() {
			return (this.flags & Layout.MARK_LEAVE) != 0;
		}
	}

	/** Null if there is nothing new in it, or nothing at all. */
	static @Nullable Marks parse(MemorySegment s, long known) {
		if (s.byteSize() < Layout.MARKS_HEADER || s.get(Layout.I64, 0) == known) {
			return null;
		}

		Entity[] all = new Entity[s.get(Layout.I32, 8)];
		int texts = s.get(Layout.I32, 12);
		long o = Layout.MARKS_HEADER;

		for (int i = 0; i < all.length; i++) {
			Mark[] marks = new Mark[s.get(Layout.I32, o + 16)];

			for (int k = 0; k < marks.length; k++) {
				long at = o + Layout.MARKED + k * Layout.MARK;
				int kind = u8(s, at + 1);
				int quality = u8(s, at + 2);
				int id = s.get(Layout.I32, at + 4);
				marks[k] = new Mark(u8(s, at), kind, quality == 0xFF ? -1 : quality, u8(s, at + 3), id,
						kind == Layout.MARK_TEXT ? text(s, texts + id) : null);
			}

			all[i] = new Entity(s.get(Layout.I32, o), Short.toUnsignedInt(s.get(Layout.U16, o + 12)), s.get(Layout.I32, o + 4), s.get(Layout.I32, o + 8),
					u8(s, o + 14), u8(s, o + 15), marks);
			o += Layout.MARKED + marks.length * Layout.MARK;
		}

		return new Marks(s.get(Layout.I64, 0), all);
	}

	private static int u8(MemorySegment s, long o) {
		return Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o));
	}

	private static String text(MemorySegment s, long o) {
		return new String(s.asSlice(o + 2, Short.toUnsignedInt(s.get(Layout.U16, o))).toArray(ValueLayout.JAVA_BYTE), StandardCharsets.UTF_8);
	}
}
