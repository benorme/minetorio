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
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import javax.imageio.ImageIO;
import net.minecraft.util.GsonHelper;

/**
 * What the server side needs to know of a {@code tpmodel}: its size, its shape
 * codes and its colour from afar. Read from the mod's own jar, so both sides
 * of a connection agree.
 */
public record ModelInfo(String name, int w, int h, int height, String shapeKey, List<Integer> shapes, boolean arm, boolean animated, Look look) {
	private static final Map<String, Optional<ModelInfo>> CACHE = new ConcurrentHashMap<>();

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

	private static ModelInfo read(String name) throws IOException {
		JsonObject m = json("tpmodels/" + name + ".json");

		if (m == null) {
			return null;
		}

		JsonArray footprint = m.getAsJsonArray("footprint");
		TreeSet<Integer> shapes = new TreeSet<>(List.of(0));
		boolean arm = false;
		boolean animated = false;

		for (JsonElement el : m.getAsJsonArray("parts")) {
			JsonObject p = el.getAsJsonObject();

			if (p.has("shapes")) {
				p.getAsJsonArray("shapes").forEach(s -> shapes.add(s.getAsInt()));
			}

			if (p.has("anim")) {
				boolean isArm = p.getAsJsonObject("anim").get("driver").getAsString().startsWith("arm_");
				arm |= isArm;
				animated |= !isArm;
			}
		}

		return new ModelInfo(name, footprint.get(0).getAsInt(), footprint.get(1).getAsInt(), (m.get("height").getAsInt() + 15) / 16,
				GsonHelper.getAsString(m, "shape_key", "none"), new ArrayList<>(shapes), arm, animated, look(m));
	}

	/** The material that covers most of what faces up, as seen from far above. */
	private static Look look(JsonObject m) throws IOException {
		String texture = m.get("texture").getAsString();
		BufferedImage image;

		try (InputStream in = open("textures/" + texture.substring(texture.indexOf(':') + 1) + ".png")) {
			image = in == null ? null : ImageIO.read(in);
		}

		int[] votes = new int[Look.values().length];
		int most = Look.STEEL.ordinal();

		for (JsonElement el : m.getAsJsonArray("parts")) {
			JsonObject p = el.getAsJsonObject();

			if (image == null || p.has("strip")) {
				continue;
			}

			for (JsonElement box : p.getAsJsonArray("boxes")) {
				JsonArray uv = box.getAsJsonObject().getAsJsonObject("faces").getAsJsonArray("up");

				for (int y = uv == null ? 0 : uv.get(1).getAsInt(); uv != null && y < uv.get(3).getAsInt(); y++) {
					for (int x = uv.get(0).getAsInt(); x < uv.get(2).getAsInt(); x++) {
						int c = image.getRGB(x, y);

						if (c >>> 24 != 0) {
							votes[Look.nearest(c).ordinal()]++;
						}
					}
				}
			}
		}

		for (int i = 0; i < votes.length; i++) {
			most = votes[i] > votes[most] ? i : most;
		}

		return Look.values()[most];
	}
}
