package dev.throughput.world;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.saveddata.SavedDataType;

/** Tiles of an ordinary world whose ore was used up while nobody was near: the blocks are changed when their chunk loads. */
final class Spent extends SavedData {
	/** {@code y} is where the drill stands. */
	record Tile(int x, int z, int y, String resource) {
		private static final Codec<Tile> CODEC = RecordCodecBuilder.create(i -> i.group(Codec.INT.fieldOf("x").forGetter(Tile::x), Codec.INT.fieldOf("z").forGetter(Tile::z),
				Codec.INT.fieldOf("y").forGetter(Tile::y), Codec.STRING.fieldOf("resource").forGetter(Tile::resource)).apply(i, Tile::new));
	}

	private static final SavedDataType<Spent> TYPE = new SavedDataType<>(Throughput.id("spent"), Spent::new, Tile.CODEC.listOf().xmap(Spent::new, Spent::all), null);

	private final Map<Long, List<Tile>> chunks = new HashMap<>();

	private Spent() {
	}

	private Spent(List<Tile> all) {
		all.forEach(this::put);
	}

	static Spent of(ServerLevel level) {
		return level.getDataStorage().computeIfAbsent(TYPE);
	}

	private List<Tile> all() {
		return this.chunks.values().stream().flatMap(List::stream).toList();
	}

	private void put(Tile t) {
		this.chunks.computeIfAbsent(ChunkPos.pack(Scale.gameChunk(t.x), Scale.gameChunk(t.z)), k -> new ArrayList<>()).add(t);
	}

	void add(Tile t) {
		put(t);
		setDirty();
	}

	/** Those of a chunk, which are then forgotten here. */
	List<Tile> take(ChunkPos pos) {
		List<Tile> found = this.chunks.isEmpty() ? null : this.chunks.remove(pos.pack());

		if (found == null) {
			return List.of();
		}

		setDirty();
		return found;
	}
}
