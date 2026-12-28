package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

/** What others left lying: ruins and wrecks, whose blocks the art gives as a table. */
class SolidTest {
	private static final Path MODELS = Path.of("src/main/resources/assets/throughput/tpmodels");

	private static List<String> names() throws IOException {
		try (Stream<Path> files = Files.list(MODELS)) {
			return files.map(f -> f.getFileName().toString().replace(".json", "")).filter(n -> n.contains("-ruin-") || n.startsWith("crash-site-spaceship")).sorted().toList();
		}
	}

	private static Protos.EntityProto proto(String name) {
		ModelInfo m = ModelInfo.of(name);
		return new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
	}

	/** On the grid, its first tile at {@code x}, {@code z}. */
	private static ChunkData.Entity at(Protos.EntityProto p, int x, int z) {
		return new ChunkData.Entity(1, 0, x * Layout.FX + p.w() * Layout.FX / 2, z * Layout.FX + p.h() * Layout.FX / 2, 0, 0, 0);
	}

	/** Turned as {@code WildModel} turns what it draws, a block is filled as the model says of where it was. */
	@Test
	void blocksTurnWithTheDrawing() throws IOException {
		assertEquals(22, names().size());

		for (String name : names()) {
			Protos.EntityProto p = proto(name);
			Volume v = Volume.filled(p);
			Wild wild = ModelInfo.of(name).wild();
			JsonElement solid = JsonParser.parseString(Files.readString(MODELS.resolve(name + ".json"))).getAsJsonObject().get("solid");
			Set<Integer> seen = new HashSet<>();

			for (int n = 0; n < 60; n++) {
				ChunkData.Entity e = at(p, n * 7 - 200, 90 - n * 5);
				int look = wild.look(e.x(), e.z(), 0);
				double turn = 2 * Math.PI * wild.turn(e.x(), e.z()) / wild.turns();
				JsonArray rows = solid.getAsJsonObject().getAsJsonArray(Integer.toString(look));
				int w = rows.get(0).getAsJsonArray().size();
				double top = 0;
				seen.add(look * 8 + wild.turn(e.x(), e.z()));

				for (int i = 0; i < w * rows.size(); i++) {
					double px = i % w + 0.5 - w / 2.0;
					double pz = i / w + 0.5 - rows.size() / 2.0;
					int x = (int) Math.floor(Scale.blocks(e.x() / 256.0) + px * Math.cos(turn) - pz * Math.sin(turn));
					int z = (int) Math.floor(Scale.blocks(e.z() / 256.0) + px * Math.sin(turn) + pz * Math.cos(turn));
					JsonElement want = rows.get(i / w).getAsJsonArray().get(i % w);
					double up = want.isJsonArray() ? want.getAsJsonArray().get(1).getAsDouble() : want.getAsDouble();
					long column = v.column(e, p, x, z);
					top = Math.max(top, up);
					assertEquals(up, Volume.top(column), name);

					for (int y = 0; want.isJsonArray() && y < 2; y++) {
						assertEquals(0, Volume.quarters(column, y), name + ": one stands under a roof");
					}
				}

				assertEquals(top, v.top(e), name);
			}

			assertEquals(wild.looks() * wild.turns(), seen.size(), name);
		}
	}

	/** Through the hall one walks from end to end, on the ground. */
	@Test
	void theHallIsOpen() {
		Protos.EntityProto p = proto("fulgoran-ruin-vault");
		Volume v = Volume.filled(p);
		ChunkData.Entity e = at(p, 0, 0);
		int w = Scale.block(p.w());
		int h = Scale.block(p.h());
		boolean[] been = new boolean[w * h];
		ArrayDeque<Integer> next = new ArrayDeque<>();

		for (int z = 1; z < h - 1; z++) {
			next.add(z * w);
		}

		while (!next.isEmpty()) {
			int i = next.pop();
			int x = i % w;
			int z = i / w;
			long column = v.column(e, p, x, z);

			// A block's height at most to step or jump up, and room for two above it.
			if (been[i] || z == 0 || z == h - 1 || Volume.quarters(column, 1) > 0 || Volume.quarters(column, 0) > 0 && Volume.quarters(column, 2) > 0) {
				continue;
			}

			been[i] = true;

			for (int o : new int[] {i - w, i + w, x > 0 ? i - 1 : i, x < w - 1 ? i + 1 : i}) {
				next.add(o);
			}
		}

		int out = 0;

		for (int z = 0; z < h; z++) {
			out += been[z * w + w - 1] ? 1 : 0;
		}

		assertTrue(out > 2, "ways out at the other end: " + out);
	}

	/** Free ground stays the planet's own, but for the block a thing is drawn from. */
	@Test
	void theGroundInsideIsLeftAlone() {
		Protos.EntityProto p = proto("fulgoran-ruin-vault");
		Volume v = Volume.filled(p);
		ChunkData.Entity e = at(p, 0, 0);
		long[] all = new long[Scale.block(p.w()) * Scale.block(p.h())];
		Arrays.setAll(all, i -> v.column(e, p, i % Scale.block(p.w()), i / Scale.block(p.w())));
		assertTrue(Arrays.stream(all).filter(c -> c == 0).count() > 40);
	}

	/** What lies over a chunk is drawn from the first tile a thing has there, by the lowest block of it: under a roof, too. */
	@Test
	void aBlockStandsWhereverItIsDrawnFrom() throws IOException {
		for (String name : names()) {
			Protos.EntityProto p = proto(name);
			Volume v = Volume.filled(p);

			for (int at = 0; at < 64; at++) {
				int fx = at % 8;
				int fz = at / 8 - 8;
				ChunkData.Entity e = at(p, fx, fz);
				Wild.Own own = at % 3 != 0 ? (x, z) -> true : (x, z) -> z != fz || x > fx + 1;
				int more = 0;

				for (int i = 0; i < p.w() * p.h(); i++) {
					int x = fx + i % p.w();
					int z = fz + i / p.w();
					boolean draws = own.at(x, z) && Wild.first(own, fx, fz, p.w(), p.h(), Math.floorDiv(x, 8) * 8, Math.floorDiv(z, 8) * 8, x, z);
					long column = v.column(e, p, own, Scale.block(x), Scale.block(z));
					assertTrue(!draws || Volume.quarters(column, 0) > 0, name + " at " + x + " " + z);
					more += own.at(x, z) && column != v.column(e, p, Scale.block(x), Scale.block(z)) ? 1 : 0;
				}

				assertTrue(more <= 6, name + ": one for each chunk at most, not " + more);
			}
		}
	}
}
