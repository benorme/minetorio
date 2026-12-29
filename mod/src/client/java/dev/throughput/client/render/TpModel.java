package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import dev.throughput.nat.Layout;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Wild;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.util.GsonHelper;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * A parsed {@code tpmodel}: faces in units ({@link ModelBox#UNITS} to a tile) from
 * the footprint's north-west bottom corner, authored facing north. A
 * {@code buried} one is an underground's end. A {@code soft} one gets its corners
 * darkened; older models have that painted on. {@code pose} is each driver's
 * value to picture it at, {@code hold} the value it keeps whatever the core says, or
 * NaN. {@code idleLight} is what stays of its light while it does not work, and
 * {@code itemY} how high things ride on it, 0 for nowhere. {@code turn} is the way
 * it faces when the core says north, in sixteenths; its footprint must be square then.
 * {@code couplers} is how far those of a vehicle reach: z of the front one's head and of the back one's.
 * {@code wild} is there for what does not stand on the grid. {@code size} is how much larger than its faces it is to be seen, for {@link Herd}.
 * {@code muzzle} is where its shots leave it, if it aims. {@code behind} is how far behind
 * its middle the next one of a row has its own, 0 if there is no row.
 */
public record TpModel(int w, int h, List<Part> parts, @Nullable Hand hand, float restExt, int variants, boolean buried, boolean soft, float[] pose, float[] hold,
		@Nullable WireEnds wire, float idleLight, float itemY, int turn, float @Nullable [] couplers, @Nullable Wild wild, float size, @Nullable Muzzle muzzle, float behind) {
	private static final int HALF = ModelBox.UNITS / 2;
	/** How far behind the foremost edge of a muzzle its face may lie. */
	private static final float LIP = 1.5f;
	private static final float[] WHOLE = {0, 0, 1, 1};
	/** What the art is previewed at unless a model says otherwise, by driver. */
	private static final float[] POSE = {0.3f, 0.4f, 0.12f, 1, 0.08f, 0, 0, 0, 0, 1};
	private static final float[] FREE = {Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN, Float.NaN};

	/** Every driver at rest, but for a worm, which is out of its burrow when it spits. */
	private static final float[] REST = {0, 0, 0, 1, 0, 0, 0, 0, 0, 1};

	/** How far ahead of the point it turns about, and how high; that point is so far east and south of the middle of its footprint, facing north. */
	public record Muzzle(float ahead, float up, float east, float south) {
		Muzzle scaled(float by) {
			return new Muzzle(this.ahead * by, this.up * by, this.east * by, this.south * by);
		}
	}

	/** Where wires meet it, as the art says: by end and colour ({@code Layout.WIRE_*}), null where the art says nothing. Some have several points to choose from, one after the other. */
	public record WireEnds(float[] @Nullable [] at) {
		/** The names the art has for them. A combinator takes in at its back; a switch has its left in the west. */
		private static final String[][] NAMES = {{"wire", "wire_west"}, {"in_red", "red_1", "wire"}, {"in_green", "green_1", "wire"}, {"wire_east"}, {"out_red"}, {"out_green"}};
		/** Where there is one point for all, red hangs under copper and green under red, or one would hide the other. */
		private static final float APART = 1.5f;
		/** Red goes to the north of its clamp and green to the south, or both would lie in one line from clamp to clamp of a row. */
		private static final float ASIDE = 0.5f;
		/** How nearly a wire runs the way a point lies from the middle, as a cosine, for that point to be taken. */
		private static final double ALONG = 0.85;

		static @Nullable WireEnds read(JsonObject attach, float unit) {
			float[][] at = new float[NAMES.length][];
			boolean any = false;

			for (int i = 0; i < NAMES.length; i++) {
				for (String name : NAMES[i]) {
					if (at[i] == null && attach.has(name)) {
						at[i] = ModelBox.floats(GsonHelper.getAsJsonArray(attach, name), unit);
						float aside = i % 3 == 0 ? 0 : i % 3 == Layout.WIRE_RED ? -ASIDE : ASIDE;

						for (int k = 0; k < at[i].length; k += 3) {
							at[i][k + 1] -= name.equals("wire") ? i * APART : 0;
							at[i][k + 2] += aside;
						}

						any = true;
					}
				}
			}

			return any ? new WireEnds(at) : null;
		}

		/**
		 * The point for a wire that runs the way {@code dx, dz}, as the model stands. Of several it is the one on that side of
		 * them all, so that no wire goes through the mast; a wire that passes the mast anyhow has the first at both its ends.
		 */
		float @Nullable [] at(int side, int colour, double dx, double dz) {
			float[] all = this.at[side * 3 + colour];

			if (all == null || all.length == 3) {
				return all;
			}

			double cx = 0;
			double cz = 0;

			for (int k = 0; k < all.length; k += 3) {
				cx += all[k] * 3 / all.length;
				cz += all[k + 2] * 3 / all.length;
			}

			int best = 0;
			double most = ALONG * Math.hypot(dx, dz);

			for (int k = 0; k < all.length; k += 3) {
				double x = all[k] - cx;
				double z = all[k + 2] - cz;
				double along = (x * dx + z * dz) / Math.max(1e-6, Math.hypot(x, z));

				if (along > most) {
					most = along;
					best = k;
				}
			}

			return new float[] {all[best], all[best + 1], all[best + 2]};
		}

		WireEnds fitted(java.util.function.UnaryOperator<float[]> to) {
			float[][] out = new float[this.at.length][];

			for (int i = 0; i < out.length; i++) {
				out[i] = this.at[i] == null ? null : to.apply(this.at[i]);
			}

			return new WireEnds(out);
		}
	}

	/** One that does nothing but stand there. */
	static TpModel plain(int w, int h, List<Part> parts, @Nullable Hand hand) {
		return new TpModel(w, h, parts, hand, 1, 0, false, false, POSE, FREE, null, 1, 0, 0, null, null, 1, null, 0);
	}

	/** Draws nothing, for things that have no body. */
	static TpModel nothing(int w, int h) {
		return plain(w, h, List.of(), null);
	}

	/** This model scaled about its centre on the ground and set on another footprint. */
	TpModel fitted(int toW, int toH, float scale) {
		if (toW == this.w && toH == this.h && scale == 1) {
			return this;
		}

		List<Part> out = new ArrayList<>();

		for (Part p : this.parts) {
			Anim a = p.anim;
			out.add(new Part(p.parent, a == null ? null : new Anim(a.slide, fit(a.pivot, toW, toH, scale), a.axis, a.driver,
					a.slide ? a.scale * scale : a.scale, a.slide ? a.offset * scale : a.offset, a.rate, a.triangle, a.step), p.shapes, p.lod, p.dynamic, p.idle, p.unpowered, p.blink,
					p.quads.stream().map(q -> new Quad(fit(q.pos, toW, toH, scale), q.uv, q.face, q.texture, q.glow, q.color, q.strip, q.light, q.glass)).toList(),
					p.solid.stream().map(b -> b.fitted(scale, (toW - this.w * scale) * HALF, (toH - this.h * scale) * HALF)).toList()));
		}

		return new TpModel(toW, toH, List.copyOf(out), this.hand == null ? null : new Hand(this.hand.part, fit(this.hand.pos, toW, toH, scale)),
				this.restExt, this.variants, this.buried, this.soft, this.pose, this.hold,
				this.wire == null ? null : this.wire.fitted(p -> fit(p, toW, toH, scale)), this.idleLight, this.itemY * scale, this.turn, this.couplers, this.wild, this.size,
				this.muzzle == null ? null : this.muzzle.scaled(scale), this.behind * scale);
	}

	private float[] fit(float[] pos, int toW, int toH, float scale) {
		float[] out = new float[pos.length];

		for (int i = 0; i < pos.length; i += 3) {
			out[i] = (pos[i] - this.w * HALF) * scale + toW * HALF;
			out[i + 1] = pos[i + 1] * scale;
			out[i + 2] = (pos[i + 2] - this.h * HALF) * scale + toH * HALF;
		}

		return out;
	}

	/**
	 * One rectangle. Corners run top-left, bottom-left, bottom-right, top-right as
	 * seen from outside. {@code strip} is there if its texture runs along it.
	 * {@code glass} is drawn over it with the same UVs, and {@code light} on the part of
	 * it that gives any.
	 */
	public record Quad(float[] pos, float[] uv, Direction face, Identifier texture, boolean glow, int color, @Nullable Strip strip,
			@Nullable Light light, @Nullable Identifier glass) {
		Quad(float[] pos, float[] uv, Direction face, Identifier texture, boolean glow, int color) {
			this(pos, uv, face, texture, glow, color, null, null, null);
		}
	}

	/** A texture of frames one below another: a frame's part of its height, how many there are, and how many pass in a tick of the sim. */
	public record Strip(float frame, int frames, float rate) {
	}

	/** Texels that give light: where on the face, from 0 to 1 across and down, and their own UVs, each as least, then greatest. */
	public record Light(Identifier texture, float[] at, float[] uv) {
	}

	/** What makes a leg walk: the axis it is lifted about and how far, in degrees, and when it steps, as a part of the stride. */
	public record Step(float[] axis, float lift, float phase) {
		/** The part of its stride for which a foot stands. */
		static final float DUTY = 0.6f;

		/** How far it is turned, to 1 and back to -1, {@code t} of the way through its stride. The shader has the same. */
		static float turn(float t) {
			float k = (t - DUTY) / (1 - DUTY);
			return t < DUTY ? 1 - 2 * t / DUTY : 2 * k * k * (3 - 2 * k) - 1;
		}

		/** How far it is lifted, to 1. */
		static float lift(float t) {
			return t < DUTY ? 0 : (float) Math.sin(Math.PI * (t - DUTY) / (1 - DUTY));
		}
	}

	/**
	 * value = offset + scale * wave(rate * driver); degrees or pixels. With {@code step} it is a leg, which only
	 * {@link Herd} makes walk; elsewhere it stands as it is drawn.
	 */
	public record Anim(boolean slide, float[] pivot, float[] axis, Driver driver, float scale, float offset, float rate, boolean triangle, @Nullable Step step) {
		Anim(boolean slide, float[] pivot, float[] axis, Driver driver, float scale, float offset, float rate, boolean triangle) {
			this(slide, pivot, axis, driver, scale, offset, rate, triangle, null);
		}

		/** Moves a part by {@code v}, a {@link #value}; {@code size} is a unit's length in {@code t}'s space. */
		void apply(Matrix4f t, float v, float size) {
			if (this.slide) {
				t.translate(this.axis[0] * v * size, this.axis[1] * v * size, this.axis[2] * v * size);
			} else {
				t.translate(this.pivot[0] * size, this.pivot[1] * size, this.pivot[2] * size)
						.rotate((float) Math.toRadians(v % 360), this.axis[0], this.axis[1], this.axis[2])
						.translate(-this.pivot[0] * size, -this.pivot[1] * size, -this.pivot[2] * size);
			}
		}

		/** The same for transforms of three rows of four, {@code from} one place {@code to} another in {@code w}. */
		void apply(float[] w, int from, int to, float v, float size) {
			float ax = this.axis[0];
			float ay = this.axis[1];
			float az = this.axis[2];

			if (this.slide) {
				float x = ax * v * size;
				float y = ay * v * size;
				float z = az * v * size;

				for (int r = 0; r < 12; r += 4) {
					float a = w[from + r];
					float b = w[from + r + 1];
					float c = w[from + r + 2];
					w[to + r + 3] = w[from + r + 3] + a * x + b * y + c * z;
					w[to + r] = a;
					w[to + r + 1] = b;
					w[to + r + 2] = c;
				}

				return;
			}

			double angle = Math.toRadians(v % 360);
			float s = (float) Math.sin(angle);
			float c = (float) Math.cos(angle);
			float t = 1 - c;
			float m00 = c + ax * ax * t;
			float m01 = ax * ay * t - az * s;
			float m02 = ax * az * t + ay * s;
			float m10 = ay * ax * t + az * s;
			float m11 = c + ay * ay * t;
			float m12 = ay * az * t - ax * s;
			float m20 = az * ax * t - ay * s;
			float m21 = az * ay * t + ax * s;
			float m22 = c + az * az * t;
			float px = this.pivot[0] * size;
			float py = this.pivot[1] * size;
			float pz = this.pivot[2] * size;
			float x = px - m00 * px - m01 * py - m02 * pz;
			float y = py - m10 * px - m11 * py - m12 * pz;
			float z = pz - m20 * px - m21 * py - m22 * pz;

			for (int r = 0; r < 12; r += 4) {
				float a = w[from + r];
				float b = w[from + r + 1];
				float d = w[from + r + 2];
				w[to + r + 3] = w[from + r + 3] + a * x + b * y + d * z;
				w[to + r] = a * m00 + b * m10 + d * m20;
				w[to + r + 1] = a * m01 + b * m11 + d * m21;
				w[to + r + 2] = a * m02 + b * m12 + d * m22;
			}
		}

		float value(float v) {
			if (this.step != null) {
				return 0;
			}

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
		TRAVEL,
		/** How the track runs under a carriage's front and its back joint, in turns clockwise from its own heading. */
		BOGIE_FRONT, BOGIE_BACK,
		/** 0 to 1 through one bite, shot or strike; 0 at rest. */
		ATTACK,
		/** How far a worm is out of its burrow, 1 for all of it. */
		RISE;

		static Driver of(String name) {
			return switch (name) {
			case "work" -> WORK;
			case "progress" -> PROGRESS;
			case "arm_rot" -> ARM_ROT;
			case "arm_ext" -> ARM_EXT;
			case "aim" -> AIM;
			case "travel" -> TRAVEL;
			case "bogie_front" -> BOGIE_FRONT;
			case "bogie_back" -> BOGIE_BACK;
			case "attack" -> ATTACK;
			case "rise" -> RISE;
			default -> throw new JsonParseException("Unknown driver " + name);
			};
		}
	}

	/** Whether it goes on legs. */
	boolean walks() {
		for (Part p : this.parts) {
			if (p.anim != null && p.anim.step() != null) {
				return true;
			}
		}

		return false;
	}

	/**
	 * {@code parent} indexes an earlier part, or is -1. A {@code dynamic} one moves, or
	 * comes and goes with what the thing does, so the chunk's mesh cannot hold it.
	 * {@code idle} and {@code unpowered} are the brightness left to it then, 0 for
	 * not drawn; {@code blink} the seconds from flash to flash, 0 for steady.
	 * {@code solid} are its boxes that keep light out. {@code lod} is 0, or says that it is drawn
	 * {@link #NEAR} or {@link #FAR} only.
	 */
	public record Part(int parent, @Nullable Anim anim, int @Nullable [] shapes, int lod, boolean dynamic, float idle, float unpowered, float blink, List<Quad> quads,
			List<ModelBox> solid) {
		static final int NEAR = 1;
		static final int FAR = 2;

		static Part still(List<Quad> quads) {
			return new Part(-1, null, null, 0, false, 1, 1, 0, List.copyOf(quads), List.of());
		}
	}

	/** Whether something for those shapes only, or for all if null, shows in one. */
	static boolean visible(int @Nullable [] shapes, int shape) {
		if (shapes == null) {
			return true;
		}

		for (int s : shapes) {
			if (s == shape) {
				return true;
			}
		}

		return false;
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

	/** The same, with points for wires that the art does not give. */
	static TpModel parse(JsonObject json, @Nullable JsonObject wires) {
		if (wires != null) {
			JsonObject attach = GsonHelper.getAsJsonObject(json, "attach", new JsonObject());
			wires.asMap().forEach(attach::add);
			json.add("attach", attach);
		}

		return parse(json);
	}

	public static TpModel parse(JsonObject json) {
		int format = GsonHelper.getAsInt(json, "format", 1);

		if (format != 1) {
			throw new JsonParseException("Unsupported tpmodel format " + format);
		}

		float[] footprint = floats(GsonHelper.getAsJsonArray(json, "footprint"));
		float unit = ModelBox.unit(json);
		Identifier texture = Identifier.parse(GsonHelper.getAsString(json, "texture"));
		Identifier light = id(json, "emissive");
		float[] lightSize = floats(GsonHelper.getAsJsonArray(json, "emissive_size", new JsonArray()));
		Identifier glass = id(json, "glass");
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

			Anim anim = p.has("anim") ? parseAnim(p.getAsJsonObject("anim"), unit) : null;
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
			Strip moves = null;
			Identifier stripLight = null;

			if (p.has("strip")) {
				JsonObject strip = GsonHelper.getAsJsonObject(strips, GsonHelper.getAsString(p, "strip"));
				tex = Identifier.parse(GsonHelper.getAsString(strip, "texture"));
				texSize = floats(GsonHelper.getAsJsonArray(strip, "frame"));
				int frames = GsonHelper.getAsInt(strip, "frames");
				texSize[1] *= frames;
				moves = new Strip(1f / frames, frames, GsonHelper.getAsFloat(strip, "rate", 0));
				stripLight = id(strip, "emissive");
			}

			List<Quad> quads = new ArrayList<>();
			List<ModelBox> solid = new ArrayList<>();

			for (JsonElement b : GsonHelper.getAsJsonArray(p, "boxes")) {
				JsonObject box = b.getAsJsonObject();
				ModelBox shape = ModelBox.read(box, unit);
				boolean glow = GsonHelper.getAsBoolean(box, "glow", false);
				JsonObject lit = GsonHelper.getAsJsonObject(box, "lights", new JsonObject());
				Set<String> clear = names(box, "glass");

				if (clear.isEmpty()) {
					solid.add(shape);
				}

				for (Map.Entry<String, JsonElement> f : GsonHelper.getAsJsonObject(box, "faces").entrySet()) {
					Direction face = Direction.byName(f.getKey());

					if (face == null) {
						throw new JsonParseException("Unknown face " + f.getKey());
					}

					float[] uv = floats(f.getValue().getAsJsonArray());
					Quad q = quad(shape.from(), shape.to(), face, uv[0] / texSize[0], uv[1] / texSize[1], uv[2] / texSize[0], uv[3] / texSize[1], tex, glow,
							-1);
					quads.add(new Quad(turned(q.pos, shape.turn()), q.uv, facing(q, shape.turn()), tex, glow, -1, moves,
							p.has("strip") ? stripLight == null ? null : new Light(stripLight, WHOLE, new float[] {q.uv[0], q.uv[1], q.uv[4], q.uv[5]})
									: lit.has(f.getKey()) ? light(light, floats(lit.getAsJsonArray(f.getKey())), uv, lightSize) : null,
							clear.contains(f.getKey()) ? glass : null));
				}
			}

			names.put(GsonHelper.getAsString(p, "name"), parts.size());
			float idle = GsonHelper.getAsFloat(p, "idle", 1);
			float unpowered = GsonHelper.getAsFloat(p, "unpowered", 1);
			float blink = GsonHelper.getAsFloat(p, "blink", 0);
			boolean comesAndGoes = idle != 1 || unpowered != 1 || blink > 0 || lamps && shapes != null;
			int lod = switch (GsonHelper.getAsString(p, "lod", "")) {
			case "near" -> Part.NEAR;
			case "far" -> Part.FAR;
			default -> 0;
			};
			parts.add(new Part(parent, anim, shapes, lod, anim != null || comesAndGoes || parent >= 0 && parts.get(parent).dynamic, idle, unpowered, blink,
					List.copyOf(quads), List.copyOf(solid)));
		}

		Hand hand = null;
		JsonObject attach = GsonHelper.getAsJsonObject(json, "attach", new JsonObject());

		if (attach.has("hand")) {
			JsonObject h = attach.getAsJsonObject("hand");
			Integer part = names.get(GsonHelper.getAsString(h, "part"));

			if (part != null) {
				hand = new Hand(part, ModelBox.floats(GsonHelper.getAsJsonArray(h, "pos"), unit));
			}
		}

		return new TpModel((int) footprint[0], (int) footprint[1], List.copyOf(parts), hand, GsonHelper.getAsFloat(attach, "rest_ext", 1),
				GsonHelper.getAsInt(json, "variants", 0), GsonHelper.getAsString(json, "shape_key", "none").equals("underground"),
				// Art at the finer scale is drawn for soft corners; what came before has them painted in.
				json.has("pixels_per_block"), pose(json, GsonHelper.getAsFloat(attach, "rest_ext", 1)), drivers(json, "hold", FREE.clone()),
				WireEnds.read(attach, unit), GsonHelper.getAsFloat(json, "lights_idle", 1),
				GsonHelper.getAsFloat(attach, "item_y", 0) * unit, GsonHelper.getAsInt(json, "turn", 0),
				attach.has("couplers") ? ModelBox.floats(GsonHelper.getAsJsonArray(attach, "couplers"), unit) : null, Wild.read(json),
				GsonHelper.getAsFloat(json, "size", 1), muzzle(attach, unit, parts, footprint[0], footprint[1]),
				attach.has("next") ? ModelBox.floats(GsonHelper.getAsJsonArray(attach, "next"), unit)[2] - footprint[1] * HALF : 0);
	}

	/** Where the art says, or else the end of what reaches farthest ahead of all that aims, at rest. */
	private static @Nullable Muzzle muzzle(JsonObject attach, float unit, List<Part> parts, float w, float h) {
		float[] pivot = null;
		List<Front> fronts = new ArrayList<>();
		float least = Float.MAX_VALUE;
		Matrix4f[] at = placed(parts, REST);

		for (int i = 0; i < parts.size(); i++) {
			Anim aims = null;

			for (Part a = parts.get(i); a != null; a = a.parent < 0 ? null : parts.get(a.parent)) {
				aims = a.anim != null && a.anim.driver == Driver.AIM ? a.anim : aims;
			}

			if (aims == null) {
				continue;
			}

			pivot = aims.pivot;

			for (ModelBox b : parts.get(i).solid) {
				for (Front f : Front.of(b, at[i])) {
					fronts.add(f);
					least = Math.min(least, f.z);
				}
			}
		}

		float east = pivot == null ? 0 : pivot[0] - w * HALF;
		float south = pivot == null ? 0 : pivot[2] - h * HALF;

		if (attach.has("muzzle")) {
			float[] to = ModelBox.floats(GsonHelper.getAsJsonArray(attach.getAsJsonObject("muzzle"), "pos"), unit);
			return new Muzzle(h * HALF + south - to[2], to[1], east, south);
		}

		// A lip below the lens reaches farther than the lens, but is not where the light comes from.
		float up = 0;
		float all = 0;

		for (Front f : fronts) {
			if (f.z < least + LIP) {
				up += f.y * f.area;
				all += f.area;
			}
		}

		return all == 0 ? null : new Muzzle(h * HALF + south - least, up / all, east, south);
	}

	/** A side of a box that looks ahead: the height of its middle, how far back that is, and how large it is as seen from there. */
	private record Front(float y, float z, float area) {
		static List<Front> of(ModelBox b, Matrix4f at) {
			Matrix4f m = b.turn() == null ? at : new Matrix4f(at).mul(b.turn());
			List<Front> out = new ArrayList<>();

			for (int k = 0; k < 3; k++) {
				float area = 1;
				Vector3f middle = new Vector3f();

				for (int j = 0; j < 3; j++) {
					middle.setComponent(j, (b.from()[j] + b.to()[j]) / 2);
					area *= j == k ? 1 : b.to()[j] - b.from()[j];
				}

				float ahead = -m.transformDirection(new Vector3f().setComponent(k, 1)).z;

				if (Math.abs(ahead) > 0.5f) {
					Vector3f p = m.transformPosition(middle.setComponent(k, ahead > 0 ? b.to()[k] : b.from()[k]));
					out.add(new Front(p.y, p.z, area * Math.abs(ahead)));
				}
			}

			return out;
		}
	}

	/** Where shots leave one that does not aim: the rim of what it has on top. */
	Muzzle rim() {
		Matrix4f[] at = placed(this.parts, REST);
		List<Vector3f> middles = new ArrayList<>();
		float top = 0;

		for (int i = 0; i < at.length; i++) {
			for (ModelBox b : this.parts.get(i).solid) {
				float[] r = b.bounds(b.turn() == null ? at[i] : new Matrix4f(at[i]).mul(b.turn()));
				middles.add(new Vector3f((r[0] + r[3]) / 2 - this.w * HALF, (r[1] + r[4]) / 2, (r[2] + r[5]) / 2 - this.h * HALF));
				top = Math.max(top, r[4]);
			}
		}

		Muzzle out = new Muzzle(0, top, 0, 0);

		for (Vector3f p : middles) {
			float far = (float) Math.hypot(p.x, p.z);

			if (p.y > top * 0.75f && far > out.ahead) {
				out = new Muzzle(far, p.y, 0, 0);
			}
		}

		return out;
	}

	/** From texels: {@code at} is a rectangle of the face, then the corner of its picture in the sheet. */
	private static Light light(Identifier texture, float[] at, float[] uv, float[] size) {
		float w = Math.abs(uv[2] - uv[0]);
		float h = Math.abs(uv[3] - uv[1]);
		return new Light(texture, new float[] {at[0] / w, at[1] / h, at[2] / w, at[3] / h},
				new float[] {at[4] / size[0], at[5] / size[1], (at[4] + at[2] - at[0]) / size[0], (at[5] + at[3] - at[1]) / size[1]});
	}

	private static @Nullable Identifier id(JsonObject o, String key) {
		return o.has(key) ? Identifier.parse(GsonHelper.getAsString(o, key)) : null;
	}

	private static Set<String> names(JsonObject o, String key) {
		Set<String> out = new HashSet<>();
		GsonHelper.getAsJsonArray(o, key, new JsonArray()).forEach(e -> out.add(e.getAsString()));
		return out;
	}

	private static float[] pose(JsonObject json, float restExt) {
		float[] out = POSE.clone();
		out[Driver.ARM_EXT.ordinal()] = restExt;
		return drivers(json, "pose", out);
	}

	private static float[] drivers(JsonObject json, String key, float[] out) {
		GsonHelper.getAsJsonObject(json, key, new JsonObject()).asMap().forEach((k, v) -> out[Driver.of(k).ordinal()] = v.getAsFloat());
		return out;
	}

	private static float[] turned(float[] pos, @Nullable Matrix4f by) {
		if (by == null) {
			return pos;
		}

		float[] out = new float[pos.length];
		Vector3f p = new Vector3f();

		for (int i = 0; i < pos.length; i += 3) {
			by.transformPosition(p.set(pos[i], pos[i + 1], pos[i + 2]));

			for (int k = 0; k < 3; k++) {
				// Turned by a right angle, it should lie on the grid again exactly.
				float whole = Math.round(p.get(k) * 32) / 32f;
				out[i + k] = Math.abs(p.get(k) - whole) < 1e-3f ? whole : p.get(k);
			}
		}

		return out;
	}

	private static Direction facing(Quad q, @Nullable Matrix4f by) {
		if (by == null) {
			return q.face;
		}

		Vector3f n = by.transformDirection(new Vector3f(q.face.getStepX(), q.face.getStepY(), q.face.getStepZ()));
		return ModelBox.nearest(n.x, n.y, n.z);
	}

	/** Where each part stands in the pose it is pictured in. */
	Matrix4f[] posed() {
		return placed(this.parts, this.pose);
	}

	/** The same, but with this value of one driver. */
	Matrix4f[] posed(Driver driver, float value) {
		float[] drivers = this.pose.clone();
		drivers[driver.ordinal()] = value;
		return placed(this.parts, drivers);
	}

	interface Seen {
		/** @param pos the face's corners where the part has them, in units from the corner of the footprint */
		void face(Part part, Quad q, float[] pos);
	}

	/** Every face of it as it is pictured, near and far, those of moving parts too. */
	void pictured(Seen to) {
		Matrix4f[] posed = posed();
		Vector3f v = new Vector3f();

		for (int i = 0; i < posed.length; i++) {
			Part part = this.parts.get(i);

			if (!visible(part.shapes, 0)) {
				continue;
			}

			for (Quad q : part.quads) {
				float[] pos = new float[12];

				for (int k = 0; k < 12; k += 3) {
					posed[i].transformPosition(q.pos[k], q.pos[k + 1], q.pos[k + 2], v);
					pos[k] = v.x;
					pos[k + 1] = v.y;
					pos[k + 2] = v.z;
				}

				to.face(part, q, pos);
			}
		}
	}

	/** The same with these values of the drivers. */
	private static Matrix4f[] placed(List<Part> parts, float[] drivers) {
		Matrix4f[] out = new Matrix4f[parts.size()];

		for (int i = 0; i < out.length; i++) {
			Part p = parts.get(i);
			out[i] = p.parent >= 0 ? new Matrix4f(out[p.parent]) : new Matrix4f();

			if (p.anim != null) {
				p.anim.apply(out[i], p.anim.value(drivers[p.anim.driver.ordinal()]), 1);
			}
		}

		return out;
	}

	private static Anim parseAnim(JsonObject a, float unit) {
		String kind = GsonHelper.getAsString(a, "kind");
		boolean slide = switch (kind) {
		case "slide" -> true;
		case "spin", "swing", "step" -> false;
		default -> throw new JsonParseException("Unknown animation " + kind);
		};
		return new Anim(slide, a.has("pivot") ? ModelBox.floats(GsonHelper.getAsJsonArray(a, "pivot"), unit) : new float[3], floats(GsonHelper.getAsJsonArray(a, "axis")),
				Driver.of(GsonHelper.getAsString(a, "driver")), GsonHelper.getAsFloat(a, "scale", 1) * (slide ? unit : 1),
				GsonHelper.getAsFloat(a, "offset", 0) * (slide ? unit : 1),
				GsonHelper.getAsFloat(a, "rate", 1), GsonHelper.getAsString(a, "wave", "none").equals("tri"),
				kind.equals("step") ? new Step(floats(GsonHelper.getAsJsonArray(a, "lift_axis")), GsonHelper.getAsFloat(a, "lift"), GsonHelper.getAsFloat(a, "phase", 0)) : null);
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
			return plain(w, h, List.of(Part.still(body)), null);
		}

		box(body, color, 4, 0, 4, 12, 9, 12);
		List<Quad> boom = new ArrayList<>();
		// Drawn at full reach; arm_ext slides it back from there.
		box(boom, color, 7, 9, -8, 9, 11, 9);
		Anim turn = new Anim(false, new float[] {8, 0, 8}, new float[] {0, -1, 0}, Driver.ARM_ROT, 360, 0, 1, false);
		Anim reach = new Anim(true, new float[3], new float[] {0, 0, -1}, Driver.ARM_EXT, 16, -16, 1, false);
		return plain(w, h, List.of(Part.still(body), new Part(-1, turn, null, 0, true, 1, 1, 0, List.of(), List.of()),
				new Part(1, reach, null, 0, true, 1, 1, 0, List.copyOf(boom), List.of())), new Hand(2, new float[] {8, 7, -8}));
	}

	static int fallbackColor(String name) {
		int h = name.hashCode() * 0x9E3779B9;
		return 0xFF000000 | (0x70 + (h >>> 26)) << 16 | (0x70 + (h >>> 20 & 63)) << 8 | 0x70 + (h >>> 14 & 63);
	}
}
