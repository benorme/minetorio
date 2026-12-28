package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.mojang.renderpearl.api.commands.RenderPass;
import dev.throughput.world.Scale;
import java.nio.IntBuffer;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.util.GsonHelper;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * What machines give off while they work: smoke, steam, dust, the sparks of a weld. One record to a source, which the GPU makes five faces of
 * and moves by the clock, round and round. The list is written only when a machine starts or stops, or when the camera has gone some way: a
 * picture in which nothing of that happens costs one draw and nothing else. It is drawn as the shots are, but lies in a buffer of its own, so
 * that a fight does not write the smoke again. Render thread.
 *
 * <p>The more of a kind stand together, the less each gives off, or a hall of a thousand turbines is gone in its own cloud.
 */
final class Plumes {
	/** The nearest so many, and none further off than this many blocks; the shader has the same. */
	static final int MOST = 512;
	static final double REACH = 64;
	/** Blocks the camera may go until the nearest are chosen again. */
	private static final double STEP = 8;
	/** Nanoseconds from one writing to the next. That smoke starts so much late is not seen. */
	private static final long PAUSE = 160_000_000;
	/** Neighbours are counted by squares of so many blocks, in the two squares round it but for the corners, which is as much as a circle of 16 blocks. */
	private static final int SQUARE = 8;
	private static final float ROUND = 0.6f;
	/** None further off is asked for, along x or z. */
	static final double COUNTED = REACH + STEP + 3 * SQUARE;
	private static final int ACROSS = (int) (2 * COUNTED / SQUARE) + 2;

	/** By their place in this list, as {@link Gift#kind}. How each moves is told to the shader by {@link #SIGNS}. */
	private static final List<String> KINDS = List.of("steam", "smoke", "dust", "sparks");
	private static final int[] SIGNS = {-2, -2, -3, -4};
	private static final int SPARKS = 3;
	/** Steps of {@link Source#strength}. */
	static final int FULL = 4;
	/** Engines under way that smoke at once, the sign they have in the shader, and how many blocks behind one its smoke is gone. */
	private static final int ENGINES = 64;
	private static final float DRIVES = -5;
	private static final float TRAIL = 12;

	/**
	 * What a model gives off, from {@code gives_off} in {@code tpmodels/index.json}: where in tiles from its north-west corner and blocks above
	 * the ground, how large a face is at first and at last, how high it climbs, how many faces, how many ticks one is there, and how many
	 * sources may stand together until each gives less.
	 */
	record Gift(int kind, float x, float y, float z, float first, float last, float rise, int faces, int life, int alone) {
		static Map<String, Gift[]> read(JsonObject json) {
			Map<String, Gift[]> out = new HashMap<>();

			for (Map.Entry<String, JsonElement> e : json.entrySet()) {
				out.put(e.getKey(), e.getValue().getAsJsonArray().asList().stream().map(v -> of(v.getAsJsonObject())).filter(g -> g.kind >= 0).toArray(Gift[]::new));
			}

			return out;
		}

		private static Gift of(JsonObject o) {
			JsonArray at = GsonHelper.getAsJsonArray(o, "at");
			JsonArray size = GsonHelper.getAsJsonArray(o, "size");
			return new Gift(KINDS.indexOf(GsonHelper.getAsString(o, "effect")), at.get(0).getAsFloat() / 32, (float) Scale.blocks(at.get(1).getAsFloat() / 32),
					at.get(2).getAsFloat() / 32, size.get(0).getAsFloat(), size.get(1).getAsFloat(), GsonHelper.getAsFloat(o, "rise"),
					GsonHelper.getAsInt(o, "faces"), GsonHelper.getAsInt(o, "life"), GsonHelper.getAsInt(o, "alone"));
		}
	}

	/** One place something leaves from, counted from its chunk's corner, and whether it does now. */
	static final class Source {
		final Gift gift;
		final float x;
		final float y;
		final float z;
		/** The tile whose light it has, and the game's chunk it stands in. */
		final int tileX;
		final int tileZ;
		final int cell;
		/** From 0, it stands, to {@link #FULL}. */
		int strength;

		Source(Gift gift, float x, float y, float z, int tileX, int tileZ, int cell) {
			this.gift = gift;
			this.x = x;
			this.y = y;
			this.z = z;
			this.tileX = tileX;
			this.tileZ = tileZ;
			this.cell = cell;
		}
	}

	private final Instances.Upload upload = new Instances.Upload("Throughput smoke");
	private final Instances.Upload trail = new Instances.Upload("Throughput engine smoke");
	private int driving;
	private int count;
	private int written;
	/** Nanoseconds the longest writing took since it was asked for, with going through the sources. */
	private long took;
	private int most = MOST;
	/** Something started or stopped; the list must be written at once, whatever was. */
	private boolean stale;
	private boolean must = true;
	private long wrote;
	private double camX;
	private double camY;
	private double camZ;

	private Source[] offered = new Source[64];
	/** Of each: its place in the world and how far off it is. */
	private double[] places = new double[64 * 3];
	private int[] lights = new int[64];
	private int offers;
	private final int[] near = new int[KINDS.size() * ACROSS * ACROSS];
	private final int[] rings = new int[(int) (REACH + STEP) + 2];
	private final Shots.@Nullable Picture[] pictures = new Shots.Picture[KINDS.size()];

	/** Sources drawn. */
	int count() {
		return this.count;
	}

	/** How often the list was written since the start. */
	int written() {
		return this.written;
	}

	long took() {
		long most = this.took;
		this.took = 0;
		return most;
	}

	/** To see and measure a place without any of it, or with less. */
	void limit(int most) {
		this.most = Math.min(most, MOST);
		this.must = true;
	}

	void stale() {
		this.stale = true;
	}

	/**
	 * How much a machine gives off, in few steps: a list written whenever a turbine follows the load would be written all the time. {@code rate}
	 * is the part of its best it works at, of 255; it must leave a step behind clearly before that counts.
	 */
	static int strength(int before, boolean works, int rate) {
		if (!works) {
			return 0;
		}

		float now = rate * FULL / 255f;
		return before > 0 && Math.abs(before - now) < 0.75f ? before : Math.clamp(Math.round(now), 1, FULL);
	}

	/** Before those that drive are asked in every picture. */
	void begin() {
		this.driving = 0;
	}

	/**
	 * What leaves an engine under way, counted from the anchor. {@code way} is what it has gone, in blocks, and {@code dirX, dirZ} where to. How old a
	 * face is hangs on the way alone, so that each stays in the air where the engine left it, however fast that goes.
	 */
	void drive(Gift g, float x, float y, float z, float dirX, float dirZ, double way, int light, Models models) {
		if (this.driving < ENGINES) {
			IntBuffer to = this.trail.room(ENGINES * Shots.STRIDE);
			int at = this.driving++ * Shots.STRIDE;
			put(to, at, g, x, y, z, (float) (way / TRAIL - Math.floor(way / TRAIL)), 1, light, picture(g.kind, models));
			to.put(at + 7, Float.floatToRawIntBits(dirX * TRAIL));
			to.put(at + 9, Float.floatToRawIntBits(DRIVES));
			to.put(at + 11, Float.floatToRawIntBits(dirZ * TRAIL));
		}
	}

	void driven() {
		this.trail.send(this.driving * Shots.STRIDE);
	}

	/** The point all is counted from has moved. */
	void moved() {
		this.must = true;
	}

	/** Whether to go through all sources now. Heights count from the ground machines stand on. */
	boolean due(double x, double y, double z) {
		double dx = x - this.camX;
		double dy = y - this.camY;
		double dz = z - this.camZ;

		if (!this.must && dx * dx + dy * dy + dz * dz < STEP * STEP && (!this.stale || System.nanoTime() - this.wrote < PAUSE)) {
			return false;
		}

		this.stale = this.must = false;
		this.wrote = System.nanoTime();
		this.camX = x;
		this.camY = y;
		this.camZ = z;
		this.offers = 0;
		return true;
	}

	/** One that works, with the corner of its chunk. */
	void offer(Source s, double cornerX, double cornerZ, int light) {
		double x = cornerX + s.x;
		double z = cornerZ + s.z;

		if (Math.abs(x - this.camX) >= COUNTED || Math.abs(z - this.camZ) >= COUNTED) {
			return;
		}

		if (this.offers == this.offered.length) {
			this.offered = Arrays.copyOf(this.offered, this.offers * 2);
			this.places = Arrays.copyOf(this.places, this.offers * 6);
			this.lights = Arrays.copyOf(this.lights, this.offers * 2);
		}

		double dx = x - this.camX;
		double dy = s.y - this.camY;
		double dz = z - this.camZ;
		this.offered[this.offers] = s;
		this.places[this.offers * 3] = x;
		this.places[this.offers * 3 + 1] = z;
		this.places[this.offers * 3 + 2] = Math.sqrt(dx * dx + dy * dy + dz * dz);
		this.lights[this.offers++] = light;
	}

	/** Which square of {@link #near} a place is in. The squares lie still in the world, so that a step of the camera changes no neighbours. */
	private int square(int kind, double x, double z) {
		int sx = Math.floorDiv((int) Math.floor(x), SQUARE) - Math.floorDiv((int) Math.floor(this.camX - COUNTED), SQUARE);
		int sz = Math.floorDiv((int) Math.floor(z), SQUARE) - Math.floorDiv((int) Math.floor(this.camZ - COUNTED), SQUARE);
		return (kind * ACROSS + sz) * ACROSS + sx;
	}

	/** The part of what it could that a source gives off among so many of its kind, itself with them. */
	static float share(float among, int alone) {
		return among <= alone ? 1 : (float) Math.pow(alone / among, 0.7);
	}

	/** Writes the nearest of those offered, counted from the anchor. */
	void finish(int anchorX, int anchorZ, Models models) {
		this.written++;
		Arrays.fill(this.near, 0);
		Arrays.fill(this.rings, 0);

		for (int i = 0; i < this.offers; i++) {
			this.near[square(this.offered[i].gift.kind, this.places[i * 3], this.places[i * 3 + 1])]++;
			double d = this.places[i * 3 + 2];

			if (d < REACH + STEP) {
				this.rings[(int) d]++;
			}
		}

		// The ring in which there would be too many, and how many of it still go in.
		int last = 0;
		int left = this.most;

		while (last < this.rings.length && this.rings[last] <= left) {
			left -= this.rings[last++];
		}

		int n = 0;
		IntBuffer to = this.upload.room(Math.max(1, Math.min(this.most, this.offers)) * Shots.STRIDE);

		for (int i = 0; i < this.offers; i++) {
			double d = this.places[i * 3 + 2];

			if (d >= REACH + STEP || (int) d > last || (int) d == last && left-- <= 0) {
				continue;
			}

			Source s = this.offered[i];
			double x = this.places[i * 3];
			double z = this.places[i * 3 + 1];
			float share = share(among(s.gift.kind, x, z), s.gift.alone) * s.strength / FULL;
			put(to, n++ * Shots.STRIDE, s.gift, (float) (x - anchorX), s.y, (float) (z - anchorZ), own(x, z), share, this.lights[i], picture(s.gift.kind, models));
		}

		Arrays.fill(this.offered, 0, this.offers, null);
		this.count = n;
		this.upload.send(n * Shots.STRIDE);
		this.took = Math.max(this.took, System.nanoTime() - this.wrote);
	}

	private float among(int kind, double x, double z) {
		int middle = square(kind, x, z);
		int sum = 0;

		for (int dz = -2; dz <= 2; dz++) {
			for (int dx = -2; dx <= 2; dx++) {
				if (Math.abs(dx) + Math.abs(dz) < 4) {
					int at = middle + dz * ACROSS + dx;
					sum += at >= 0 && at < this.near.length ? this.near[at] : 0;
				}
			}
		}

		return Math.max(1, sum * ROUND);
	}

	/** A number from 0 to 1 that is always the same for a place, so that a list written anew looks as before. */
	private static float own(double x, double z) {
		long h = (long) Math.floor(x * 16) * 0x9E3779B97F4A7C15L ^ (long) Math.floor(z * 16) * 0xC2B2AE3D27D4EB4FL;
		h = (h ^ h >>> 31) * 0xBF58476D1CE4E5B9L;
		return (h >>> 40) / (float) (1 << 24);
	}

	private Shots.Picture picture(int kind, Models models) {
		Shots.Picture p = this.pictures[kind];

		if (p == null) {
			p = Shots.Pictures.of(models, KINDS.get(kind));
			this.pictures[kind] = p = p == null ? Shots.Picture.NONE : p;
		}

		return p;
	}

	/** The fields are those of a shot; {@code shot.vsh} says what they are here. */
	private static void put(IntBuffer to, int at, Gift g, float x, float y, float z, float own, float share, int light, Shots.Picture p) {
		// Three at least, or what is left of a plume is a scrap that floats about.
		int faces = Math.max(Math.min(3, g.faces), Math.round(g.faces * share));
		float smaller = 0.45f + 0.55f * share;
		float[] f = {x, y, z, own, g.first * smaller * p.half(), g.last * smaller * p.half(), g.rise * smaller, g.life,
				faces, SIGNS[g.kind], p.moments(), 0.1f * (1 - share)};

		for (int k = 0; k < f.length; k++) {
			to.put(at + k, Float.floatToRawIntBits(f[k]));
		}

		int grey = Math.round(255 * (0.85f + 0.15f * share));
		to.put(at + 12, g.kind == SPARKS ? Shots.BRIGHT : light);
		to.put(at + 13, 0xFF000000 | grey << 16 | grey << 8 | grey);
		to.put(at + 14, Float.floatToRawIntBits(p.u0()));
		to.put(at + 15, Float.floatToRawIntBits(p.v0()));
		to.put(at + 16, Float.floatToRawIntBits(p.u1()));
		to.put(at + 17, Float.floatToRawIntBits(p.v1()));
	}

	void draw(Shots shots, RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock) {
		if (this.count > 0) {
			shots.drawLoose(pass, textures, modelView, offset, clock, this.upload.slice(), this.count);
		}

		if (this.driving > 0 && this.most > 0) {
			shots.drawLoose(pass, textures, modelView, offset, clock, this.trail.slice(), this.driving);
		}
	}

	void clear() {
		this.count = 0;
		this.must = true;
		this.driving = 0;
		this.upload.close();
		this.trail.close();
		Arrays.fill(this.pictures, null);
	}
}
