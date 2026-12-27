package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiFunction;
import org.jspecify.annotations.Nullable;

/** The core's prototype tables, read once per world. Row index is the id. */
public final class Protos {
	public record TileProto(String name, int ground) {
	}

	public record ItemProto(String name, int stackSize) {
	}

	public record EntityProto(String name, int w, int h, int height, int flags) {
		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}
	}

	public record SurfaceProto(String name, int spawnX, int spawnZ) {
	}

	public final List<TileProto> tiles;
	public final List<ItemProto> items;
	public final List<EntityProto> entities;
	public final List<SurfaceProto> surfaces;
	private final Map<String, Integer> itemIds = new HashMap<>();

	public Protos(NativeWorld w) {
		this.tiles = rows(w.protoTable(Layout.TABLE_TILES), (n, s) -> new TileProto(n, u8(s, 0)));
		this.items = rows(w.protoTable(Layout.TABLE_ITEMS), (n, s) -> new ItemProto(n, s.get(Layout.I32, 0)));
		this.entities = rows(w.protoTable(Layout.TABLE_ENTITIES), (n, s) -> new EntityProto(n, u8(s, 0), u8(s, 1), u8(s, 2), u8(s, 3)));
		this.surfaces = rows(w.protoTable(Layout.TABLE_SURFACES), (n, s) -> new SurfaceProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4)));

		for (int i = 0; i < this.items.size(); i++) {
			this.itemIds.put(this.items.get(i).name(), i);
		}
	}

	private static int u8(MemorySegment s, long o) {
		return Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o));
	}

	private static <T> List<T> rows(MemorySegment s, BiFunction<String, MemorySegment, T> row) {
		List<T> out = new ArrayList<>();

		if (s.byteSize() < 4) {
			return List.of();
		}

		long o = 4;

		for (int i = s.get(Layout.I32, 0); i > 0; i--) {
			int len = Short.toUnsignedInt(s.get(Layout.U16, o));
			int nameLen = Short.toUnsignedInt(s.get(Layout.U16, o + 2));
			String name = new String(s.asSlice(o + 4, nameLen).toArray(ValueLayout.JAVA_BYTE), StandardCharsets.UTF_8);
			out.add(row.apply(name, s.asSlice(o + 4 + nameLen, len - 2 - nameLen)));
			o += 2 + len;
		}

		return List.copyOf(out);
	}

	public @Nullable EntityProto entity(int id) {
		return id < this.entities.size() ? this.entities.get(id) : null;
	}

	public @Nullable ItemProto item(int id) {
		return id < this.items.size() ? this.items.get(id) : null;
	}

	/** -1 when the name is unknown to this world. */
	public int itemId(String name) {
		return this.itemIds.getOrDefault(name, -1);
	}
}
