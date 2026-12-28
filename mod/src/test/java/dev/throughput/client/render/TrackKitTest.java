package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.blaze3d.platform.NativeImage;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.Scale;
import dev.throughput.world.TrackPath;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import net.minecraft.client.renderer.texture.SpriteContents;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.metadata.animation.FrameSize;
import net.minecraft.resources.Identifier;
import org.junit.jupiter.api.Test;

/** Track is laid as the rule in {@code art/field} lays it. */
class TrackKitTest {
	private static final float[] SIZE = {512, 352};

	private static JsonObject read(String path) throws IOException {
		return JsonParser.parseString(Files.readString(Path.of(path))).getAsJsonObject();
	}

	private static JsonObject rule() throws IOException {
		JsonObject rule = read("src/main/resources/assets/throughput/track.json");
		assertEquals(read("../art/field/track.json"), rule);
		return rule;
	}

	private static void collect(List<float[]> out, TrackKit.Faces f) {
		for (int i = 0; i < f.quads().length; i++) {
			BakedTpModel.BakedQuad q = f.quads()[i];
			float[] v = new float[20];

			for (int c = 0; c < 4; c++) {
				for (int k = 0; k < 3; k++) {
					v[c * 5 + k] = q.pos()[c * 3 + k] * 32 / Scale.BLOCKS_PER_TILE + (k == 1 ? 0 : f.tiles()[i * 2 + k / 2] * 32);
				}

				v[c * 5 + 3] = q.uv()[c * 2] * SIZE[0];
				v[c * 5 + 4] = q.uv()[c * 2 + 1] * SIZE[1];
			}

			out.add(v);
		}
	}

	/** Every corner and texel of the pieces that the rule was written down for. */
	@Test
	void piecesAreTheWrittenOnes() throws IOException {
		JsonObject rule = rule();
		TrackKit kit = new TrackKit(rule, (TextureAtlasSprite) null);

		for (JsonElement el : read("../art/field/laying.json").getAsJsonArray("track")) {
			JsonObject want = el.getAsJsonObject();
			JsonObject kind = null;

			for (JsonElement p : rule.getAsJsonArray("pieces")) {
				if (p.getAsJsonObject().get("name").equals(want.get("piece")) && p.getAsJsonObject().get("direction").equals(want.get("direction"))) {
					kind = p.getAsJsonObject();
				}
			}

			int turns = want.get("turns").getAsInt() * 4;
			JsonArray ends = kind.getAsJsonArray("ends");
			TrackKit.Piece piece = kit.piece(ends.get(0).getAsJsonArray().get(2).getAsInt() + turns & 15, ends.get(1).getAsJsonArray().get(2).getAsInt() + turns & 15,
					want.get("raised").getAsBoolean());
			assertNotNull(piece);
			List<float[]> got = new ArrayList<>();
			collect(got, piece.always());

			for (int i = want.getAsJsonArray("left_out").get(0).getAsInt(); i < piece.sleepers().length - want.getAsJsonArray("left_out").get(1).getAsInt(); i++) {
				collect(got, piece.sleepers()[i]);
			}

			for (int end = 0; end < 2; end++) {
				if (want.getAsJsonArray("free_ends").get(end).getAsBoolean()) {
					collect(got, piece.closing()[end]);
				}
			}

			assertEquals(want.getAsJsonArray("quads").size(), got.size());

			for (JsonElement q : want.getAsJsonArray("quads")) {
				float[] v = new float[20];

				for (int c = 0; c < 4; c++) {
					for (int k = 0; k < 5; k++) {
						v[c * 5 + k] = q.getAsJsonObject().getAsJsonArray(k < 3 ? "pos" : "uv").get(c).getAsJsonArray().get(k < 3 ? k : k - 3).getAsFloat();
					}
				}

				assertTrue(got.removeIf(g -> same(g, v)), want.get("piece") + " has no " + q);
			}
		}
	}

	private static boolean same(float[] a, float[] b) {
		for (int i = 0; i < a.length; i++) {
			if (Math.abs(a[i] - b[i]) > 5e-3) {
				return false;
			}
		}

		return true;
	}

	/** Blocks are put under the same line that the faces are laid along. */
	@Test
	void theLineIsTheWrittenOne() throws IOException {
		for (JsonElement el : rule().getAsJsonArray("pieces")) {
			JsonObject p = el.getAsJsonObject();
			int[][] e = new int[2][3];

			for (int i = 0; i < 6; i++) {
				e[i / 3][i % 3] = p.getAsJsonArray("ends").get(i / 3).getAsJsonArray().get(i % 3).getAsInt();
			}

			boolean ramp = p.get("name").getAsString().equals("ramp");
			TrackPath path = new TrackPath(new ChunkData.Rail(0, e[0][0] * Layout.FX, e[0][1] * Layout.FX, e[1][0] * Layout.FX, e[1][1] * Layout.FX, e[0][2], e[1][2], false, ramp, 0));
			JsonArray line = p.getAsJsonArray("line");

			for (int i = 0; i < line.size() && !ramp; i++) {
				TrackPath.At at = path.at(path.length() * i / (line.size() - 1));
				JsonArray want = line.get(i).getAsJsonArray();
				assertEquals(want.get(0).getAsDouble() / 32, at.x(), 2e-3);
				assertEquals(want.get(2).getAsDouble() / 32, at.z(), 2e-3);
			}
		}
	}

	private static ChunkData.Rail rail(int id, int ax, int az, int aDir, int bx, int bz, int bDir) {
		return new ChunkData.Rail(id, ax * Layout.FX, az * Layout.FX, bx * Layout.FX, bz * Layout.FX, aDir, bDir, false, false, 0);
	}

	/** Where a curve leaves a straight line, the line keeps its sleepers and the curve gives up those beside them. */
	@Test
	void aTurnoutHasNoDoubleSleepers() throws IOException {
		TrackKit kit = new TrackKit(rule(), (TextureAtlasSprite) null);
		ChunkData.Rail straight = rail(1, 10, 20, 8, 10, 18, 0);
		ChunkData.Rail curve = rail(2, 10, 20, 8, 9, 15, 15);
		int alone = count(kit.tiles(new ChunkData.Rail[] {curve}, null, 0, 0));
		int line = count(kit.tiles(new ChunkData.Rail[] {straight}, null, 0, 0));
		int both = count(kit.tiles(new ChunkData.Rail[] {straight, curve}, null, 0, 0));
		TrackKit.Piece piece = kit.piece(8, 15, false);
		int gone = piece.leftOut().get(0).get("straight");
		assertTrue(gone >= 4);
		// Both are closed by each other at the shared end.
		assertEquals(alone + line - gone * piece.sleepers()[0].quads().length - piece.closing()[0].quads().length * 2, both);
	}

	private static float lowest(Map<Integer, BakedTpModel.BakedQuad[]> tiles) {
		float y = Float.MAX_VALUE;

		for (BakedTpModel.BakedQuad[] quads : tiles.values()) {
			for (BakedTpModel.BakedQuad q : quads) {
				for (int i = 1; i < 12; i += 3) {
					y = Math.min(y, q.pos()[i]);
				}
			}
		}

		return y * 32 / Scale.BLOCKS_PER_TILE;
	}

	/** Two faces in one plane flicker: curves side by side in a yard lie over each other and look alike. */
	@Test
	void curvesSideBySideHaveLevelsOfTheirOwn() throws IOException {
		TrackKit kit = new TrackKit(rule(), (TextureAtlasSprite) null);
		float a = lowest(kit.tiles(new ChunkData.Rail[] {rail(1, 10, 20, 8, 9, 15, 15)}, null, 0, 0));
		float aside = lowest(kit.tiles(new ChunkData.Rail[] {rail(1, 14, 20, 8, 13, 15, 15)}, null, 0, 0));
		float above = lowest(kit.tiles(new ChunkData.Rail[] {rail(1, 10, 18, 8, 9, 13, 15)}, null, 0, 0));
		float turned = lowest(kit.tiles(new ChunkData.Rail[] {rail(1, 10, 10, 0, 11, 15, 7)}, null, 0, 0));
		assertEquals(1 / 64f, Math.abs(a - aside), 1e-4);
		assertEquals(1 / 64f, Math.abs(a - above), 1e-4);
		assertTrue(Math.min(Math.abs(a - turned), Math.abs(aside - turned)) > 1 / 65f);
	}

	/** Track marks the tiles that hold a block for it. A face given to any other would not be drawn. */
	@Test
	void everyFaceHasABlockToCarryIt() throws IOException {
		TrackKit kit = new TrackKit(rule(), (TextureAtlasSprite) null);
		TpModel model = TpModel.parse(read("src/main/resources/assets/throughput/tpmodels/rail-ramp.json"));
		Identifier id = Identifier.parse("throughput:blank");
		TextureAtlasSprite blank = new TextureAtlasSprite(id, new SpriteContents(id, new FrameSize(16, 16), new NativeImage(16, 16, true)), 16, 16, 0, 0, 0) {
		};
		BakedTpModel ramp = new BakedTpModel(model.fitted(TrackKit.RAMP_WIDTH, TrackKit.RAMP_LENGTH, 1), i -> blank);
		int all = ramp.faces(0).size();
		assertTrue(all > 300);

		for (JsonElement el : rule().getAsJsonArray("pieces")) {
			JsonObject p = el.getAsJsonObject();
			boolean climbs = p.get("name").getAsString().equals("ramp");

			for (int turns = 0; turns < 4; turns++) {
				int[][] e = new int[2][];

				for (int i = 0; i < 2; i++) {
					JsonArray end = p.getAsJsonArray("ends").get(i).getAsJsonArray();
					int x = end.get(0).getAsInt();
					int z = end.get(1).getAsInt();

					for (int k = 0; k < turns; k++) {
						int was = x;
						x = -z;
						z = was;
					}

					e[i] = new int[] {x, z, end.get(2).getAsInt() + turns * 4 & 15};
				}

				// In the middle of a chunk and across the corner of four.
				for (int at : new int[] {16, 30}) {
					for (boolean high : climbs ? new boolean[] {true} : new boolean[] {false, true}) {
						ChunkData.Rail[] r = {new ChunkData.Rail(1, (e[0][0] + at) * Layout.FX, (e[0][1] + at) * Layout.FX, (e[1][0] + at) * Layout.FX, (e[1][1] + at) * Layout.FX,
								e[0][2], e[1][2], high && !climbs, high, 0)};
						int laid = 0;

						for (int cz = -1; cz <= 2; cz++) {
							for (int cx = -1; cx <= 2; cx++) {
								boolean[] marked = new boolean[Layout.CHUNK * Layout.CHUNK];
								TrackPath.mark(marked, r[0], cx, cz);
								Map<Integer, BakedTpModel.BakedQuad[]> tiles = kit.tiles(r, ramp, cx, cz);
								tiles.forEach((tile, quads) -> assertTrue(quads.length == 0 || marked[tile], p.get("name") + " puts faces where it has no block"));
								laid += count(tiles);
							}
						}

						assertTrue(climbs ? laid == all : laid > 0, p.get("name") + " has " + laid + " faces");
					}
				}
			}
		}
	}

	/** A piece named from its other end is the same piece. */
	@Test
	void whichEndComesFirstDoesNotMatter() throws IOException {
		TrackKit kit = new TrackKit(rule(), (TextureAtlasSprite) null);
		Map<Integer, BakedTpModel.BakedQuad[]> a = kit.tiles(new ChunkData.Rail[] {rail(1, 10, 20, 8, 9, 15, 15)}, null, 0, 0);
		Map<Integer, BakedTpModel.BakedQuad[]> b = kit.tiles(new ChunkData.Rail[] {rail(1, 9, 15, 15, 10, 20, 8)}, null, 0, 0);
		assertEquals(a.keySet(), b.keySet());
		assertEquals(count(a), count(b));
		assertTrue(a.containsKey(19 * Layout.CHUNK + 9) || a.containsKey(19 * Layout.CHUNK + 10));
	}

	private static int count(Map<Integer, BakedTpModel.BakedQuad[]> tiles) {
		return tiles.values().stream().mapToInt(q -> q.length).sum();
	}
}
