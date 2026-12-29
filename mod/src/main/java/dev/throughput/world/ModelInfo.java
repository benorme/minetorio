package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.Throughput;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import it.unimi.dsi.fastutil.ints.IntArrayList;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.util.GsonHelper;
import net.minecraft.util.Mth;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * What the server side needs to know of a {@code tpmodel}: its size, its shape
 * codes and its colour from afar. Read from the mod's own jar, so both sides
 * of a connection agree. {@code rocks} is there for a rock: how each of its looks stands. {@code looks} has a bit for each
 * shape a box is there in.
 */
public record ModelInfo(String name, int w, int h, int height, String shapeKey, List<Integer> shapes, int variants, boolean arm, boolean animated, Look look, float scale,
		List<ModelBox> boxes, int[] looks, @Nullable Wild wild, ModelInfo.@Nullable Rock @Nullable [] rocks,
		@Nullable Solid solid, @Nullable Cliff cliff) {
	/** Model units to a block. */
	private static final int BLOCK = ModelBox.UNITS / Scale.BLOCKS_PER_TILE;
	private static final Map<String, Optional<ModelInfo>> CACHE = new ConcurrentHashMap<>();

	/** The art generator's name for its group, or "". */
	public String family() {
		return families().entrySet().stream().filter(f -> f.getValue().contains(this.name)).map(Map.Entry::getKey).findFirst().orElse("");
	}

	/** Null when no model ships for the prototype. */
	public static ModelInfo of(String name) {
		return CACHE.computeIfAbsent(name, n -> {
			try {
				return Optional.ofNullable(read(n));
			} catch (IOException | RuntimeException e) {
				Throughput.LOG.error("Unreadable tpmodel {}", n, e);
				return Optional.empty();
			}
		}).orElse(null);
	}

	/** Family names to model names, in the art generator's order. */
	public static Map<String, List<String>> families() {
		Map<String, List<String>> out = new LinkedHashMap<>();

		try {
			// The second is there only when art under review is added for a test.
			for (String index : new String[] {"tpmodels/index.json", "tpmodels/index-review.json"}) {
				JsonObject o = json(index);

				if (o != null) {
					o.getAsJsonObject("families").asMap()
							.forEach((k, v) -> out.put(k, v.getAsJsonArray().asList().stream().map(JsonElement::getAsString).toList()));
				}
			}
		} catch (IOException | RuntimeException e) {
			Throughput.LOG.error("Unreadable tpmodel index", e);
		}

		return out;
	}

	private static InputStream open(String path) {
		return ModelInfo.class.getResourceAsStream("/assets/" + Throughput.MOD_ID + "/" + path);
	}

	private static JsonObject json(String path) throws IOException {
		try (InputStream in = open(path)) {
			return in == null ? null : JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
		}
	}

	/** Which of {@code n} equal looks stands at a place; {@code shape} shifts the choice. */
	public static int variant(int x, int z, int shape, int n) {
		int h = (x >> 7) * 0x9E3779B1 ^ (z >> 7) * 0x85EBCA77;
		h = (h ^ h >>> 15) * 0x2C1B3C6D;
		return Math.floorMod((h >>> 16) + shape, n);
	}

	private static ModelInfo read(String name) throws IOException {
		JsonObject m = json("tpmodels/" + name + ".json");

		float scale = 1;

		if (m == null) {
			JsonObject alias = GsonHelper.getAsJsonObject(json("tpmodels/index.json"), "aliases", new JsonObject()).getAsJsonObject(name);
			m = alias == null ? null : json("tpmodels/" + alias.get("model").getAsString() + ".json");
			scale = alias == null ? 1 : GsonHelper.getAsFloat(alias, "scale", 1);
		}

		if (m == null) {
			return null;
		}

		JsonArray footprint = m.getAsJsonArray("footprint");
		TreeSet<Integer> shapes = new TreeSet<>(List.of(0));
		boolean arm = false;
		boolean animated = false;
		float unit = ModelBox.unit(m);
		Wild wild = Wild.read(m);
		Rock[] rocks = wild == null || !m.has("heights") ? null : rocks(m, wild.looks());
		Solid solid = Solid.read(m);
		List<ModelBox> boxes = new ArrayList<>();
		IntArrayList looks = new IntArrayList();
		Set<String> reaching = new HashSet<>();

		for (JsonElement el : m.getAsJsonArray("parts")) {
			JsonObject p = el.getAsJsonObject();

			boolean reaches = p.has("anim") && p.getAsJsonObject("anim").get("driver").getAsString().startsWith("arm_")
					|| p.has("parent") && reaching.contains(p.get("parent").getAsString());

			if (reaches) {
				reaching.add(p.get("name").getAsString());
			}

			int in = p.has("shapes") ? 0 : -1;

			for (int i = 0; in >= 0 && i < p.getAsJsonArray("shapes").size(); i++) {
				in |= 1 << p.getAsJsonArray("shapes").get(i).getAsInt();
			}

			for (JsonElement b : p.getAsJsonArray("boxes")) {
				ModelBox box = ModelBox.read(b.getAsJsonObject(), unit);

				// One walks through the leaves of a tree, not through its trunk.
				if (!reaches && rocks == null && solid == null && (wild == null || box.thick())) {
					boxes.add(box);
					looks.add(in);
				}
			}

			if (p.has("shapes")) {
				p.getAsJsonArray("shapes").forEach(s -> shapes.add(s.getAsInt()));
			}

			for (int i = 1; i < GsonHelper.getAsInt(m, "variants", 0); i++) {
				shapes.add(i);
			}

			if (p.has("anim")) {
				boolean isArm = p.getAsJsonObject("anim").get("driver").getAsString().startsWith("arm_");
				arm |= isArm;
				animated |= !isArm;
			}
		}

		return new ModelInfo(name, footprint.get(0).getAsInt(), footprint.get(1).getAsInt(), (int) Math.ceil(m.get("height").getAsInt() * unit / ModelBox.UNITS),
				GsonHelper.getAsString(m, "shape_key", "none"), new ArrayList<>(shapes),
				GsonHelper.getAsInt(m, "variants", 0), arm, animated, Look.of(m.get("name").getAsString()), scale, List.copyOf(boxes), looks.toIntArray(), wild, rocks, solid, Cliff.read(m, solid));
	}

	/**
	 * How high a rock is, and how high it stands over each cell of a square about its middle,
	 * row by row; 16 to a block, a cell being a quarter of one.
	 */
	public record Rock(int height, int side, byte[] over) {
		/** At a point from its middle, in blocks, as it was drawn. */
		public int at(float x, float z) {
			int i = Mth.floor(x * 4) + this.side / 2;
			int k = Mth.floor(z * 4) + this.side / 2;
			return i < 0 || k < 0 || i >= this.side || k >= this.side ? 0 : this.over[k * this.side + i] & 255;
		}
	}

	private static Rock[] rocks(JsonObject m, int looks) {
		Rock[] out = new Rock[looks];

		for (int i = 0; i < looks; i++) {
			String look = Integer.toString(i);
			JsonArray rows = m.getAsJsonObject("heights").getAsJsonArray(look);
			int side = rows.size();
			byte[] over = new byte[side * side];

			for (int k = 0; k < over.length; k++) {
				over[k] = (byte) rows.get(k / side).getAsJsonArray().get(k % side).getAsInt();
			}

			out[i] = new Rock(m.getAsJsonObject("solid").getAsJsonArray(look).get(1).getAsInt(), side, over);
		}

		return out;
	}

	/** The same of the boxes of something that grew, on a footprint of so many tiles; null if it has none. */
	static @Nullable Rock trunk(List<ModelBox> boxes, int w, int h) {
		int side = 0;
		float highest = 0;

		for (ModelBox b : boxes) {
			float[] all = b.bounds();
			float far = Math.max(Math.max(w * ModelBox.UNITS / 2f - all[0], all[3] - w * ModelBox.UNITS / 2f), Math.max(h * ModelBox.UNITS / 2f - all[2], all[5] - h * ModelBox.UNITS / 2f));
			side = Math.max(side, 2 * Mth.ceil(far * 4 / BLOCK));
			highest = Math.max(highest, all[4]);
		}

		byte[] over = new byte[side * side];
		Vector3f p = new Vector3f();

		for (ModelBox b : boxes) {
			Matrix4f back = b.turn() == null ? new Matrix4f() : new Matrix4f(b.turn()).invert();

			for (int k = 0; k < over.length; k++) {
				float x = (k % side - side / 2 + 0.5f) * BLOCK / 4 + w * ModelBox.UNITS / 2f;
				float z = (k / side - side / 2 + 0.5f) * BLOCK / 4 + h * ModelBox.UNITS / 2f;

				for (int y = Mth.ceil(highest) - 1; y >= 0; y--) {
					if (b.holds(back.transformPosition(x, y + 0.5f, z, p), 0.5f)) {
						over[k] = (byte) Math.max(over[k] & 255, Math.min(255, (y + 1) * 16 / BLOCK));
						break;
					}
				}
			}
		}

		return side == 0 ? null : new Rock(Math.min(255, Math.round(highest * 16 / BLOCK)), side, over);
	}
}
