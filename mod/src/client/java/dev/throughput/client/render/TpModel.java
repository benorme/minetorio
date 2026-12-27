package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.util.GsonHelper;
import org.jspecify.annotations.Nullable;

/**
 * A parsed {@code tpmodel}: boxes in pixels from the footprint's north-west
 * bottom corner, authored facing north. An {@code oblique} one has faces that lie
 * along no axis, so it cannot be cut on tile borders. A {@code buried}
 * one is an underground's end.
 */
public record TpModel(int w, int h, List<Part> parts, @Nullable Hand hand, float restExt, int variants, boolean oblique, boolean buried, float @Nullable [] wire) {
	/** Draws nothing, for things that have no body. */
	static TpModel nothing(int w, int h) {
		return new TpModel(w, h, List.of(), null, 1, 0, false, false, null);
	}

	/** This model scaled about its centre on the ground and set on another footprint. */
	TpModel fitted(int toW, int toH, float scale) {
		if (toW == this.w && toH == this.h && scale == 1) {
			return this;
		}

		List<Part> out = new ArrayList<>();

		for (Part p : this.parts) {
			Anim a = p.anim;
			out.add(new Part(p.parent, a == null ? null : new Anim(a.slide, a.free, fit(a.pivot, toW, toH, scale), a.axis, a.driver,
					a.slide ? a.scale * scale : a.scale, a.slide ? a.offset * scale : a.offset, a.rate, a.triangle), p.shapes, p.dynamic, p.spins,
					p.quads.stream().map(q -> new Quad(fit(q.pos, toW, toH, scale), q.uv, q.face, q.texture, q.glow, q.color, q.still)).toList()));
		}

		return new TpModel(toW, toH, List.copyOf(out), this.hand == null ? null : new Hand(this.hand.part, fit(this.hand.pos, toW, toH, scale)),
				this.restExt, this.variants, this.oblique, this.buried,
				this.wire == null ? null : fit(this.wire, toW, toH, scale));
	}

	private float[] fit(float[] pos, int toW, int toH, float scale) {
		float[] out = new float[pos.length];

		for (int i = 0; i < pos.length; i += 3) {
			out[i] = (pos[i] - this.w * 8) * scale + toW * 8;
			out[i + 1] = pos[i + 1] * scale;
			out[i + 2] = (pos[i + 2] - this.h * 8) * scale + toH * 8;
		}

		return out;
	}

	/** One rectangle; {@code still} replaces the texture of a strip that stopped. Corners run top-left, bottom-left, bottom-right, top-right as seen from outside. */
	public record Quad(float[] pos, float[] uv, Direction face, Identifier texture, boolean glow, int color, @Nullable Identifier still) {
		Quad(float[] pos, float[] uv, Direction face, Identifier texture, boolean glow, int color) {
			this(pos, uv, face, texture, glow, color, null);
		}

	}

	/** value = offset + scale * wave(rate * driver); degrees or pixels. */
	public record Anim(boolean slide, boolean free, float[] pivot, float[] axis, Driver driver, float scale, float offset, float rate, boolean triangle) {
		float value(float v) {
			v *= this.rate;

			if (this.triangle) {
				float f = v - (float) Math.floor(v);
				v = 1 - Math.abs(2 * f - 1);
			}

			return this.offset + this.scale * v;
		}
	}

	/** Inputs an animation can follow. */
	public enum Driver {
		/** Seconds spent working. */
		WORK,
		/** 0 to 1 through the current cycle. */
		PROGRESS,
		/** Turns clockwise from the model's own north. */
		ARM_ROT,
		/** Hand distance in tiles. */
		ARM_EXT,
		/** Heading in turns clockwise from the model's own north. */
		AIM,
		/** Tiles moved so far. */
		TRAVEL;

		static Driver of(String name) {
			return switch (name) {
			case "work" -> WORK;
			case "progress" -> PROGRESS;
			case "arm_rot" -> ARM_ROT;
			case "arm_ext" -> ARM_EXT;
			case "aim" -> AIM;
			case "travel" -> TRAVEL;
			default -> throw new JsonParseException("Unknown driver " + name);
			};
		}
	}

	/**
	 * {@code parent} indexes an earlier part, or is -1. {@code spins} if it or
	 * anything it hangs on turns freely.
	 */
	public record Part(int parent, @Nullable Anim anim, int @Nullable [] shapes, boolean dynamic, boolean spins, List<Quad> quads) {
		boolean visible(int shape) {
			if (this.shapes == null) {
				return true;
			}

			for (int s : this.shapes) {
				if (s == shape) {
					return true;
				}
			}

			return false;
		}
	}

	/** Where a carried item sits, in the space of a part. */
	public record Hand(int part, float[] pos) {
	}

	private static float[] floats(JsonArray a) {
		float[] out = new float[a.size()];

		for (int i = 0; i < out.length; i++) {
			out[i] = a.get(i).getAsFloat();
		}

		return out;
	}

	public static TpModel parse(JsonObject json) {
		int format = GsonHelper.getAsInt(json, "format", 1);

		if (format != 1) {
			throw new JsonParseException("Unsupported tpmodel format " + format);
		}

		float[] footprint = floats(GsonHelper.getAsJsonArray(json, "footprint"));
		Identifier texture = Identifier.parse(GsonHelper.getAsString(json, "texture"));
		float[] size = floats(GsonHelper.getAsJsonArray(json, "texture_size"));
		JsonObject strips = GsonHelper.getAsJsonObject(json, "strips", new JsonObject());
		Map<String, Integer> names = new HashMap<>();
		List<Part> parts = new ArrayList<>();
		// Lamps change without the block changing, so they are drawn with what moves.
		boolean lamps = GsonHelper.getAsString(json, "shape_key", "none").equals("signal");

		for (JsonElement el : GsonHelper.getAsJsonArray(json, "parts")) {
			JsonObject p = el.getAsJsonObject();
			String parentName = GsonHelper.getAsString(p, "parent", null);
			int parent = -1;

			if (parentName != null) {
				Integer found = names.get(parentName);

				if (found == null) {
					throw new JsonParseException("Parent " + parentName + " must come before its children");
				}

				parent = found;
			}

			Anim anim = p.has("anim") ? parseAnim(p.getAsJsonObject("anim")) : null;
			int[] shapes = null;

			if (p.has("shapes")) {
				JsonArray a = p.getAsJsonArray("shapes");
				shapes = new int[a.size()];

				for (int i = 0; i < shapes.length; i++) {
					shapes[i] = a.get(i).getAsInt();
				}
			}

			Identifier tex = texture;
			float[] texSize = size;
			Identifier still = null;

			if (p.has("strip")) {
				JsonObject strip = GsonHelper.getAsJsonObject(strips, GsonHelper.getAsString(p, "strip"));
				tex = Identifier.parse(GsonHelper.getAsString(strip, "texture"));
				texSize = floats(GsonHelper.getAsJsonArray(strip, "frame"));
				still = strip.has("stopped") ? Identifier.parse(GsonHelper.getAsString(strip, "stopped")) : null;
			}

			List<Quad> quads = new ArrayList<>();

			for (JsonElement b : GsonHelper.getAsJsonArray(p, "boxes")) {
				JsonObject box = b.getAsJsonObject();
				float[] from = floats(GsonHelper.getAsJsonArray(box, "from"));
				float[] to = floats(GsonHelper.getAsJsonArray(box, "to"));
				boolean glow = GsonHelper.getAsBoolean(box, "glow", false);

				for (Map.Entry<String, JsonElement> f : GsonHelper.getAsJsonObject(box, "faces").entrySet()) {
					Direction face = Direction.byName(f.getKey());

					if (face == null) {
						throw new JsonParseException("Unknown face " + f.getKey());
					}

					float[] uv = floats(f.getValue().getAsJsonArray());
					Quad q = quad(from, to, face, uv[0] / texSize[0], uv[1] / texSize[1], uv[2] / texSize[0], uv[3] / texSize[1], tex, glow, -1);
					quads.add(still == null ? q : new Quad(q.pos, q.uv, q.face, q.texture, q.glow, q.color, still));
				}
			}

			names.put(GsonHelper.getAsString(p, "name"), parts.size());
			parts.add(new Part(parent, anim, shapes, anim != null || lamps && shapes != null || parent >= 0 && parts.get(parent).dynamic,
					anim != null && anim.free || parent >= 0 && parts.get(parent).spins, List.copyOf(quads)));
		}

		Hand hand = null;
		JsonObject attach = GsonHelper.getAsJsonObject(json, "attach", new JsonObject());

		if (attach.has("hand")) {
			JsonObject h = attach.getAsJsonObject("hand");
			Integer part = names.get(GsonHelper.getAsString(h, "part"));

			if (part != null) {
				hand = new Hand(part, floats(GsonHelper.getAsJsonArray(h, "pos")));
			}
		}

		return new TpModel((int) footprint[0], (int) footprint[1], List.copyOf(parts), hand, GsonHelper.getAsFloat(attach, "rest_ext", 1),
				GsonHelper.getAsInt(json, "variants", 0), false,
				GsonHelper.getAsString(json, "shape_key", "none").equals("underground"),
				attach.has("wire") ? floats(GsonHelper.getAsJsonArray(attach, "wire")) : null);
	}

	private static Anim parseAnim(JsonObject a) {
		String kind = GsonHelper.getAsString(a, "kind");
		boolean slide = switch (kind) {
		case "slide" -> true;
		case "spin", "swing" -> false;
		default -> throw new JsonParseException("Unknown animation " + kind);
		};
		return new Anim(slide, kind.equals("spin"), a.has("pivot") ? floats(GsonHelper.getAsJsonArray(a, "pivot")) : new float[3], floats(GsonHelper.getAsJsonArray(a, "axis")),
				Driver.of(GsonHelper.getAsString(a, "driver")), GsonHelper.getAsFloat(a, "scale", 1), GsonHelper.getAsFloat(a, "offset", 0),
				GsonHelper.getAsFloat(a, "rate", 1), GsonHelper.getAsString(a, "wave", "none").equals("tri"));
	}

	/** UVs are fractions of the texture. */
	static Quad quad(float[] from, float[] to, Direction face, float u0, float v0, float u1, float v1, Identifier texture, boolean glow,
			int color) {
		float x0 = from[0];
		float y0 = from[1];
		float z0 = from[2];
		float x1 = to[0];
		float y1 = to[1];
		float z1 = to[2];
		float[] pos = switch (face) {
		case NORTH -> new float[] {x1, y1, z0, x1, y0, z0, x0, y0, z0, x0, y1, z0};
		case SOUTH -> new float[] {x0, y1, z1, x0, y0, z1, x1, y0, z1, x1, y1, z1};
		case WEST -> new float[] {x0, y1, z0, x0, y0, z0, x0, y0, z1, x0, y1, z1};
		case EAST -> new float[] {x1, y1, z1, x1, y0, z1, x1, y0, z0, x1, y1, z0};
		case UP -> new float[] {x0, y1, z0, x0, y1, z1, x1, y1, z1, x1, y1, z0};
		case DOWN -> new float[] {x0, y0, z1, x0, y0, z0, x1, y0, z0, x1, y0, z1};
		};
		return new Quad(pos, new float[] {u0, v0, u0, v1, u1, v1, u1, v0}, face, texture, glow, color);
	}

	private static void box(List<Quad> out, int color, float x0, float y0, float z0, float x1, float y1, float z1) {
		float[] from = {x0, y0, z0};
		float[] to = {x1, y1, z1};

		for (Direction d : Direction.values()) {
			if (d != Direction.DOWN || y0 > 0) {
				out.add(quad(from, to, d, 0, 0, 1, 1, Models.PLAIN, false, color));
			}
		}
	}

	/**
	 * What a prototype with no model looks like: a plain tinted box of the right
	 * size, or a bar on a stub for arms. Obvious, never invisible.
	 */
	static TpModel fallback(String name, int w, int h, int height, boolean belt, boolean arm) {
		int color = fallbackColor(name);
		List<Quad> body = new ArrayList<>();

		if (!arm) {
			box(body, color, 0, 0, 0, w * 16, belt ? 4 : height * 16, h * 16);
			return new TpModel(w, h, List.of(new Part(-1, null, null, false, false, List.copyOf(body))), null, 1, 0, false, false, null);
		}

		box(body, color, 4, 0, 4, 12, 9, 12);
		List<Quad> boom = new ArrayList<>();
		// Drawn at full reach; arm_ext slides it back from there.
		box(boom, color, 7, 9, -8, 9, 11, 9);
		Anim turn = new Anim(false, false, new float[] {8, 0, 8}, new float[] {0, -1, 0}, Driver.ARM_ROT, 360, 0, 1, false);
		Anim reach = new Anim(true, false, new float[3], new float[] {0, 0, -1}, Driver.ARM_EXT, 16, -16, 1, false);
		return new TpModel(w, h, List.of(new Part(-1, null, null, false, false, List.copyOf(body)), new Part(-1, turn, null, true, false, List.of()),
				new Part(1, reach, null, true, false, List.copyOf(boom))), new Hand(2, new float[] {8, 7, -8}), 1, 0, false, false, null);
	}

	static int fallbackColor(String name) {
		int h = name.hashCode() * 0x9E3779B9;
		return 0xFF000000 | (0x70 + (h >>> 26)) << 16 | (0x70 + (h >>> 20 & 63)) << 8 | 0x70 + (h >>> 14 & 63);
	}
}
