package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Not a check but a measurement: how far what one bumps into is from what one sees, for everything that can be placed,
 * and what picking a thing gives. {@code THROUGHPUT_QA=<folder>} is where the tables go, {@code THROUGHPUT_WORLD=<file.tps>}
 * the world whose things are measured; without them it does nothing.
 *
 * <p>Somebody 0.6 wide and 1.8 high walks at each side of a thing, an eighth of a block apart. They are stopped where
 * the first block is that is more than a step high. That is held against the first thing they would see themselves touch.
 */
class BumpReport {
	/** Cells to a block. */
	private static final int N = 8;
	private static final float UNIT = ModelBox.UNITS / (float) Scale.BLOCKS_PER_TILE / N;
	/** Cells round the footprint in which a model may stand out. */
	private static final int ROUND = 2 * N;
	private static final int TALL = 15;
	private static final int STEP = 5;
	private static final int HALF = 2;

	@TempDir
	static Path dir;

	/** Of one thing, a cell being an eighth of a block. */
	private static final class Shape {
		final int w;
		final int d;
		final int h;
		final boolean[] seen;
		final boolean[] solid;

		Shape(Protos.EntityProto p, List<ModelBox> boxes, Volume v) {
			this.w = Scale.block(p.w()) * N + 2 * ROUND;
			this.d = Scale.block(p.h()) * N + 2 * ROUND;
			this.h = Volume.LEVELS * N;
			this.seen = new boolean[this.w * this.d * this.h];
			this.solid = new boolean[this.w * this.d * this.h];
			Vector3f q = new Vector3f();

			for (ModelBox b : boxes) {
				float[] all = b.bounds();
				Matrix4f back = b.turn() == null ? new Matrix4f() : new Matrix4f(b.turn()).invert();

				for (int y = Math.max(0, (int) (all[1] / UNIT)); y < Math.min(this.h, Math.ceil(all[4] / UNIT)); y++) {
					for (int z = Math.max(0, (int) Math.floor(all[2] / UNIT) + ROUND); z < Math.min(this.d, Math.ceil(all[5] / UNIT) + ROUND); z++) {
						for (int x = Math.max(0, (int) Math.floor(all[0] / UNIT) + ROUND); x < Math.min(this.w, Math.ceil(all[3] / UNIT) + ROUND); x++) {
							if (b.holds(back.transformPosition((x - ROUND + 0.5f) * UNIT, (y + 0.5f) * UNIT, (z - ROUND + 0.5f) * UNIT, q), UNIT / 2)) {
								this.seen[at(x, y, z)] = true;
							}
						}
					}
				}
			}

			for (int z = 0; z < this.d - 2 * ROUND; z++) {
				for (int x = 0; x < this.w - 2 * ROUND; x++) {
					long column = v.at(x / N, z / N);

					for (int y = 0; y < this.h; y++) {
						this.solid[at(x + ROUND, y, z + ROUND)] = (y % N) < Volume.quarters(column, y / N) * N / 4;
					}
				}
			}
		}

		int at(int x, int y, int z) {
			return (y * this.d + z) * this.w + x;
		}

		/** The first cell somebody touches who comes from a side, or -1. */
		int first(boolean[] what, int side, int across, int from) {
			int far = side < 2 ? this.w : this.d;
			int wide = side < 2 ? this.d : this.w;

			for (int i = 0; i < far; i++) {
				int along = (side & 1) == 0 ? i : far - 1 - i;

				for (int a = Math.max(0, across - HALF); a <= Math.min(wide - 1, across + HALF); a++) {
					for (int y = from; y < TALL; y++) {
						if (what[side < 2 ? at(along, y, a) : at(a, y, along)]) {
							return i;
						}
					}
				}
			}

			return -1;
		}

		int top(boolean[] what, int x, int z) {
			for (int y = this.h - 1; y >= 0; y--) {
				if (what[at(x, y, z)]) {
					return y + 1;
				}
			}

			return 0;
		}
	}

	/** The boxes of what stands there by itself: of its first shape, its arm at rest and included. */
	private static List<ModelBox> drawn(String name) throws IOException {
		try (InputStream in = BumpReport.class.getResourceAsStream("/assets/throughput/tpmodels/" + name + ".json")) {
			if (in == null) {
				return null;
			}

			JsonObject m = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
			List<ModelBox> out = new ArrayList<>();

			for (JsonElement e : m.getAsJsonArray("parts")) {
				JsonObject part = e.getAsJsonObject();

				if (!part.has("shapes") || part.getAsJsonArray("shapes").asList().stream().anyMatch(i -> i.getAsInt() == 0)) {
					part.getAsJsonArray("boxes").forEach(b -> out.add(ModelBox.read(b.getAsJsonObject(), ModelBox.unit(m))));
				}
			}

			return out;
		}
	}

	private static String line(Protos.EntityProto p, Shape s) {
		int walks = 0;
		int early = 0;
		int nothing = 0;
		int into = 0;
		double gaps = 0;
		int mostGap = 0;
		int mostInto = 0;

		for (int side = 0; side < 4; side++) {
			int wide = (side < 2 ? s.d : s.w) - 2 * ROUND;

			for (int a = 0; a < wide; a++) {
				int stop = s.first(s.solid, side, a + ROUND, STEP);
				int see = s.first(s.seen, side, a + ROUND, STEP);
				walks++;

				if (stop >= 0) {
					int gap = (see < 0 ? (side < 2 ? s.w : s.d) - ROUND : see) - stop;
					nothing += see < 0 ? 1 : 0;
					early += gap > N / 4 ? 1 : 0;
					gaps += Math.max(0, gap);
					mostGap = Math.max(mostGap, gap);
					mostInto = Math.max(mostInto, -gap);
					into += -gap > 1 ? 1 : 0;
				} else if (see >= 0) {
					into++;
					mostInto = Math.max(mostInto, (side < 2 ? s.w : s.d) - ROUND - see);
				}
			}
		}

		int stands = 0;
		int hovers = 0;
		int sinks = 0;
		double most = 0;
		double deepest = 0;

		for (int z = ROUND; z < s.d - ROUND; z++) {
			for (int x = ROUND; x < s.w - ROUND; x++) {
				int solid = s.top(s.solid, x, z);
				int seen = 0;

				// Feet are wide: they rest on the highest thing under them.
				for (int k = 0; k < 25; k++) {
					seen = Math.max(seen, s.top(s.seen, x + k % 5 - 2, z + k / 5 - 2));
				}

				stands++;
				hovers += solid - seen > N / 4 ? 1 : 0;
				sinks += seen - solid > N / 4 ? 1 : 0;
				most = Math.max(most, solid - seen);
				deepest = Math.max(deepest, seen - solid);
			}
		}

		return String.format(Locale.ROOT, "%s\t%dx%d\t%.0f\t%.2f\t%.2f\t%.0f\t%.0f\t%.2f\t%.0f\t%.2f\t%.0f\t%.2f", p.name(), p.w(), p.h(), 100.0 * early / walks,
				gaps / walks / N, mostGap / (double) N, 100.0 * nothing / walks, 100.0 * into / walks, mostInto / (double) N, 100.0 * hovers / stands, most / N,
				100.0 * sinks / stands, deepest / N);
	}

	@Test
	void report() throws IOException {
		String out = System.getenv("THROUGHPUT_QA");
		String world = System.getenv("THROUGHPUT_WORLD");
		assumeTrue(out != null && world != null, "only on demand");
		NativeWorld.loadLibrary(dir.resolve("cache"));
		List<String> bumps = new ArrayList<>(List.of("name\ttiles\tstopped early %\tmean gap\tworst gap\tnothing there %\tinto it %\tdeepest\thover %\tworst hover\tsink %\tdeepest sink"));
		List<String> picks = new ArrayList<>(List.of("entity\tclass\titems that build it"));

		try (NativeWorld w = NativeWorld.load(Path.of(world))) {
			Protos protos = new Protos(w);

			for (int id = 0; id < protos.entities.size(); id++) {
				Protos.EntityProto p = protos.entities.get(id);
				int proto = id;
				List<String> items = protos.items.stream().filter(i -> i.places() == proto).map(Protos.ItemProto::name).toList();
				picks.add(p.name() + "\t" + p.entityClass() + "\t" + String.join(" ", items));
				ModelInfo m = ModelInfo.of(p.name());

				if (items.isEmpty() || m == null || m.wild() != null) {
					continue;
				}

				// Another name for a model that is measured under its own.
				List<ModelBox> drawn = drawn(p.name());

				if (drawn != null) {
					bumps.add(line(p, new Shape(p, drawn, Volume.filled(p))));
				}
			}
		}

		assertTrue(bumps.size() > 50, "too few were measured");
		Files.createDirectories(Path.of(out));
		Files.write(Path.of(out, "bump.tsv"), bumps);
		Files.write(Path.of(out, "pick.tsv"), picks);
	}
}
