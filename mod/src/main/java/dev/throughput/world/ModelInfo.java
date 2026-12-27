package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.Throughput;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import javax.imageio.ImageIO;
import net.minecraft.util.GsonHelper;

/**
 * What the server side needs to know of a {@code tpmodel}: its size, its shape
 * codes and its colour from afar. Read from the mod's own jar, so both sides
 * of a connection agree.
 */
public record ModelInfo(String name, int w, int h, int height, String shapeKey, List<Integer> shapes, int variants, boolean arm, boolean animated, Look look, float scale,
		List<float[]> boxes) {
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
			for (Map.Entry<String, JsonElement> e : json("tpmodels/index.json").getAsJsonObject("families").entrySet()) {
				out.put(e.getKey(), e.getValue().getAsJsonArray().asList().stream().map(JsonElement::getAsString).toList());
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
		List<float[]> boxes = new ArrayList<>();
		Set<String> reaching = new HashSet<>();

		for (JsonElement el : m.getAsJsonArray("parts")) {
			JsonObject p = el.getAsJsonObject();

			boolean reaches = p.has("anim") && p.getAsJsonObject("anim").get("driver").getAsString().startsWith("arm_")
					|| p.has("parent") && reaching.contains(p.get("parent").getAsString());

			if (reaches) {
				reaching.add(p.get("name").getAsString());
			}

			for (JsonElement b : p.getAsJsonArray("boxes")) {
				if (!reaches) {
					boxes.add(corners(b.getAsJsonObject()));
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

		return new ModelInfo(name, footprint.get(0).getAsInt(), footprint.get(1).getAsInt(), (m.get("height").getAsInt() + 15) / 16,
				GsonHelper.getAsString(m, "shape_key", "none"), new ArrayList<>(shapes),
				GsonHelper.getAsInt(m, "variants", 0), arm, animated, look(m), scale, List.copyOf(boxes));
	}

	private static float[] corners(JsonObject box) {
		float[] out = new float[6];

		for (int i = 0; i < 6; i++) {
			out[i] = box.getAsJsonArray(i < 3 ? "from" : "to").get(i % 3).getAsFloat();
		}

		return out;
	}

	/** The mean colour from straight above: of the topmost face over each pixel of the footprint. */
	private static Look look(JsonObject m) throws IOException {
		int w = m.getAsJsonArray("footprint").get(0).getAsInt() * 16;
		int h = m.getAsJsonArray("footprint").get(1).getAsInt() * 16;
		int[] height = new int[w * h];
		int[] color = new int[w * h];
		Map<String, BufferedImage> images = new HashMap<>();

		for (JsonElement el : m.getAsJsonArray("parts")) {
			JsonObject p = el.getAsJsonObject();

			if (p.has("shapes") && p.getAsJsonArray("shapes").asList().stream().noneMatch(s -> s.getAsInt() == 0)) {
				continue;
			}

			String texture = p.has("strip") ? m.getAsJsonObject("strips").getAsJsonObject(p.get("strip").getAsString()).get("texture").getAsString()
					: m.get("texture").getAsString();
			BufferedImage image = images.containsKey(texture) ? images.get(texture) : image(texture);
			images.put(texture, image);

			for (JsonElement b : p.getAsJsonArray("boxes")) {
				JsonArray uv = b.getAsJsonObject().getAsJsonObject("faces").getAsJsonArray("up");
				float[] c = corners(b.getAsJsonObject());

				for (int z = Math.max(0, (int) c[2]); image != null && uv != null && z < Math.min(h, c[5]); z++) {
					for (int x = Math.max(0, (int) c[0]); x < Math.min(w, c[3]); x++) {
						int texel = image.getRGB(uv.get(0).getAsInt() + x - (int) c[0], uv.get(1).getAsInt() + z - (int) c[2]);

						if (texel >>> 24 != 0 && c[4] > height[z * w + x]) {
							height[z * w + x] = (int) c[4];
							color[z * w + x] = texel;
						}
					}
				}
			}
		}

		long r = 0;
		long g = 0;
		long b = 0;
		long n = 0;

		for (int i = 0; i < color.length; i++) {
			if (height[i] > 0) {
				r += color[i] >> 16 & 255;
				g += color[i] >> 8 & 255;
				b += color[i] & 255;
				n++;
			}
		}

		return n == 0 ? Look.plain() : Look.nearest((int) (r / n) << 16 | (int) (g / n) << 8 | (int) (b / n));
	}

	private static BufferedImage image(String texture) throws IOException {
		try (InputStream in = open("textures/" + texture.substring(texture.indexOf(':') + 1) + ".png")) {
			return in == null ? null : ImageIO.read(in);
		}
	}
}
