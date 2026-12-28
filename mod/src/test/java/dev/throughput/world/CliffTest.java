package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CliffTest {
	private static final List<String> SIDES = List.of("north", "east", "south", "west", "none");

	private static JsonArray answers(String rule) throws IOException {
		return JsonParser.parseString(Files.readString(Path.of("../art/field/laying.json"))).getAsJsonObject().getAsJsonArray(rule);
	}

	/** As the core tells it, see {@code layout.rs}. */
	private static int way(String way) {
		String[] sides = way.split("-to-");
		int from = SIDES.indexOf(sides[0]);
		int to = SIDES.indexOf(sides[1]);
		return 1 + from * 4 + to - (to > from ? 1 : 0);
	}

	private static ChunkData.Entity at(int x, int z, int shape) {
		return new ChunkData.Entity(1, 0, x * Layout.FX, z * Layout.FX + 128, 0, 0, shape);
	}

	@Test
	void piecesAreChosenAsTheArtChooses() throws IOException {
		Cliff c = ModelInfo.of("cliff-vulcanus").cliff();
		Set<Integer> seen = new HashSet<>();

		for (JsonElement el : answers("cliffs")) {
			JsonObject o = el.getAsJsonObject();
			String[] sides = o.get("way").getAsString().split("-to-");
			JsonArray ends = o.getAsJsonArray("ends");
			// The core tells of a loose end only where the cliff goes on at all.
			int loose = (ends.get(0).getAsBoolean() || sides[0].equals("none") ? 0 : Layout.SHAPE_CLIFF_LOOSE_FROM)
					+ (ends.get(1).getAsBoolean() || sides[1].equals("none") ? 0 : Layout.SHAPE_CLIFF_LOOSE_TO);
			int piece = c.piece(at(o.get("x").getAsInt(), o.get("z").getAsInt(), way(o.get("way").getAsString()) + loose));
			assertEquals(o.get("shape").getAsInt() | o.get("direction").getAsInt() << 8, piece, o.toString());
			seen.add(piece & 7);
		}

		assertEquals(6, seen.size(), "straight, two turns, beginning, ending and alone");
		Cliff rim = ModelInfo.of("crater-cliff").cliff();

		for (JsonElement el : answers("craters")) {
			JsonObject o = el.getAsJsonObject();
			int piece = rim.piece(at(o.get("x").getAsInt(), o.get("z").getAsInt(), way(o.get("way").getAsString()) + 96));
			assertEquals(o.get("shape").getAsInt() | o.get("direction").getAsInt() << 8, piece, o.toString());
		}
	}

	/** The blocks turn with the drawing: a point is turned as {@code WildModel} turns it, and the block it lands in is looked up. */
	@Test
	void blocksTurnWithTheDrawing() {
		for (String name : List.of("cliff", "cliff-vulcanus", "cliff-gleba", "cliff-fulgora", "crater-cliff")) {
			Cliff c = ModelInfo.of(name).cliff();
			Set<Integer> turns = new HashSet<>();
			int half = c.side() / 2;

			for (int way = 1; way <= Layout.SHAPE_CLIFF_WAYS; way++) {
				ChunkData.Entity e = at(4 * way - 38, 6 - 4 * way, way);
				int piece = c.piece(e);
				int turn = piece >> 8;
				long[] table = c.solid().columns()[(piece & 255) + (turn % 4 == 0 ? 0 : 16)];
				double a = turn / 4 * Math.PI / 2;
				turns.add(turn);

				for (int i = 0; i < table.length; i++) {
					double px = i % c.side() + 0.5 - half;
					double pz = i / c.side() + 0.5 - half;
					int x = c.middle(e.x()) + (int) Math.floor(px * Math.cos(a) - pz * Math.sin(a));
					int z = c.middle(e.z()) + (int) Math.floor(px * Math.sin(a) + pz * Math.cos(a));
					assertEquals(table[i], c.column(e, x, z), name + " way " + way);
				}
			}

			assertTrue(turns.size() == (c.rim() ? 8 : 4), name + " is turned in " + turns);
		}
	}

	/** A cell is 4 tiles wide, on a grid that chunks share, so that none but a rim lies in two chunks. */
	@Test
	void cliffsFillTheirCell() {
		Cliff c = ModelInfo.of("cliff-vulcanus").cliff();
		assertEquals(8, c.side());

		for (int x = -70; x < 70; x += 4) {
			assertEquals(Scale.block(x - 2), c.first(x * Layout.FX));
			assertEquals(Scale.block(x - 2), c.first(x * Layout.FX + 128));
		}
	}
}
