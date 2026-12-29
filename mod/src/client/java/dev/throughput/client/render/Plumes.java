package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.buffers.GpuBufferSlice;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.BlendFunction;
import com.mojang.renderpearl.api.pipeline.ColorTargetState;
import com.mojang.renderpearl.api.pipeline.DepthStencilState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Scale;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.core.BlockPos;
import net.minecraft.util.GsonHelper;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * What machines give off while they work: smoke, steam, dust, the sparks of a weld. One record to a source; the GPU makes up to {@link #PUFFS} soft
 * puffs of it and moves them by the clock, round and round, so that nothing is worked out for them here. The list is written only when a machine starts
 * or stops, or when the camera has gone some way: a picture in which nothing of that happens costs one draw and nothing else. One can see through
 * them, so they come after all else, the furthest source first; the puffs of one are not sorted, as one colour hides that. Render thread.
 *
 * <p>The more of a kind stand together, the less each gives off in the distance, or a hall of a thousand turbines is gone in its own cloud. Of great
 * plumes, which fill the sky and are seen from afar, a few of many give all they have there and the rest nothing. What they cost is the area they cover,
 * layer upon layer, so there is a limit to that too ({@link #COVER}).
 */
final class Plumes {
	/** The nearest so many. */
	static final int MOST = 512;
	/** None is seen further off than so many times as wide as its puffs are at last, but at least and at most so many blocks; plume.vsh has the same. */
	static final double WIDTHS = 16;
	static final double REACH = 64;
	static final double FAR = 160;
	/** Half as wide at last as this, and it is a great one; so many of those in a circle of 16 blocks stay in the distance, where the rest is gone after {@link #THERE} blocks. */
	static final float GREAT = 2.5f;
	private static final float STAY = 2.2f;
	private static final double THERE = 30;
	/** How much of the view great plumes may cover: the sum over all of their puffs' width by distance, squared. Above it each has fewer, down to a part. */
	private static final float COVER = 170;
	private static final float LEAST = 0.4f;
	/** Blocks the camera may go until the nearest are chosen again. */
	private static final double STEP = 8;
	/** Nanoseconds from one writing to the next. That smoke starts so much late is not seen. */
	private static final long PAUSE = 160_000_000;
	/** Neighbours are counted by squares of so many blocks, in the two squares round it but for the corners, which is as much as a circle of 16 blocks. */
	private static final int SQUARE = 8;
	private static final float ROUND = 0.6f;
	/** None further off is asked for, along x or z. */
	static final double COUNTED = FAR + STEP + 3 * SQUARE;
	/** The same for the smoke of engines under way. */
	static final double DRIVEN = REACH + STEP;
	private static final int ACROSS = (int) (2 * COUNTED / SQUARE) + 2;

	/** Of a source at most; the shader makes fewer of them further off. */
	static final int PUFFS = 32;
	/** By their place in this list, as {@link Gift#kind}. */
	private static final List<String> KINDS = List.of("steam", "smoke", "dust", "sparks");
	/** What each does, as the shader has it; how bright it leaves, and how dense. */
	private static final int[] DOES = {0, 0, 1, 2};
	private static final int DRIVES = 3;
	private static final float[] BRIGHTS = {0.94f, 0.42f, 0.85f, 1};
	private static final float[] DENSE = {0.95f, 0.92f, 0.85f, 1};
	private static final int SPARKS = 3;
	/** Steps of {@link Source#strength}. */
	static final int FULL = 4;
	/** Engines under way that smoke at once, and how many blocks behind one its smoke is gone. */
	private static final int ENGINES = 64;
	private static final float TRAIL = 12;
	/** What has nothing above it. */
	private static final float OPEN = 1000;
	/** Pictures from one look at the blocks above to the next, and at how many sources then. */
	private static final int LOOKS = 10;
	private static final int LOOKED = 32;

	private static final VertexFormat CORNER = VertexFormat.builder(0).addAttribute("Corner", GpuFormat.RGBA32_FLOAT).build();
	private static final VertexFormat SOURCE = VertexFormat.builder(1)
			.addAttribute("From", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Size", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Build", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Span", GpuFormat.RG32_FLOAT)
			.addAttribute("Light", GpuFormat.RG16_SINT)
			.addAttribute("Tint", GpuFormat.RGBA8_UNORM)
			.addAttribute("Picture", GpuFormat.RGBA32_FLOAT)
			.build();
	/** Ints to a source. */
	private static final int STRIDE = SOURCE.getVertexSize() / 4;

	/** Apart, as it can be made in the running game only. */
	private static final class Drawn {
		static final RenderPipeline PIPELINE = Instances.pipeline("plume").withFragmentShader(Throughput.id("core/plume")).withCull(false)
				.withColorTargetState(new ColorTargetState(BlendFunction.TRANSLUCENT))
				.withDepthStencilState(new DepthStencilState(DepthStencilState.DEFAULT.depthTest(), false))
				.withVertexBinding(0, CORNER).withVertexBinding(1, SOURCE).build();
	}

	/**
	 * What a model gives off, from {@code gives_off} in {@code tpmodels/index.json}: where in tiles from its north-west corner and blocks above
	 * the ground, how wide a puff is at first and at last and how high it climbs, in blocks, how many of them there are at once, how many ticks one is
	 * there, and how many sources may stand together until each gives less.
	 */
	record Gift(int kind, float x, float y, float z, float first, float last, float rise, int faces, int life, int alone) {
		boolean great() {
			return this.last / 2 > GREAT;
		}

		double reach() {
			return Math.clamp(WIDTHS * this.last, REACH, FAR);
		}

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
		private final float reach;
		/** From 1 to {@link #FULL}, or 0 if it never worked. */
		private int strength;
		/** The ticks of the clock at which it last began and stopped, or -1: long ago, and not at all. */
		private float began = -1;
		private float ended = -1;
		/** Blocks up to what is above it, or below 0 as long as nobody has looked. */
		private float roof = -1;

		Source(Gift gift, float x, float y, float z, int tileX, int tileZ, int cell) {
			this.gift = gift;
			this.x = x;
			this.y = y;
			this.z = z;
			this.tileX = tileX;
			this.tileZ = tileZ;
			this.cell = cell;
			this.reach = (float) gift.reach();
		}

		/** It has long been working like that, or not at all. */
		void set(int strength) {
			this.strength = strength;
			this.ended = this.began = -1;
		}

		/** From now on it works so hard, or not at all: then what has left is still there for as long as it lives. */
		void turn(int strength, long tick) {
			float now = tick % DynamicRenderer.CLOCK;

			if (strength == 0) {
				this.ended = now;
				return;
			}

			if (this.strength == 0 || this.ended >= 0) {
				this.began = now;
			}

			this.ended = -1;
			this.strength = strength;
		}

		/** Whether there is anything of it now. */
		boolean gives(long tick) {
			if (this.began >= 0 && gone(this.began, tick)) {
				this.began = -1;
			}

			if (this.ended >= 0 && gone(this.ended, tick)) {
				set(0);
			}

			return this.strength > 0;
		}

		private boolean gone(float since, long tick) {
			return Math.floorMod(tick - (long) since, (long) DynamicRenderer.CLOCK) > this.gift.life;
		}

		/** Looks whether there is a roof above. Machines have none, but blocks of their own up to where they end. */
		private boolean look(BlockGetter level, BlockPos.MutableBlockPos at, double worldX, double worldY, double worldZ) {
			int from = (int) Math.ceil(worldY);
			int to = (int) Math.ceil(worldY + this.gift.rise + this.gift.last);
			float roof = OPEN;

			// A great plume climbs far, and mostly under the open sky: then one look does.
			if (level instanceof LevelReader r && r.getHeight(Heightmap.Types.MOTION_BLOCKING, (int) Math.floor(worldX), (int) Math.floor(worldZ)) <= from) {
				from = to + 1;
			}

			for (int y = from; y <= to && roof == OPEN; y++) {
				BlockState b = level.getBlockState(at.set((int) Math.floor(worldX), y, (int) Math.floor(worldZ)));

				if (!b.isAir() && !(b.getBlock() instanceof PartBlock) && !b.getCollisionShape(level, at).isEmpty()) {
					roof = (float) (y - worldY);
				}
			}

			boolean other = roof != this.roof;
			this.roof = roof;
			return other;
		}
	}

	private final Instances.Upload upload = new Instances.Upload("Throughput smoke");
	private final Instances.Upload trail = new Instances.Upload("Throughput engine smoke");
	private int driving;
	private int count;
	private int written;
	/** Nanoseconds the longest writing took since it was asked for, with going through the sources. */
	private long took;
	private int times = 1;
	/** Something started or stopped; the list must be written at once, whatever was. */
	private boolean stale;
	private boolean must = true;
	private long wrote;
	private double camX;
	private double camY;
	private double camZ;
	/** The tick from which on something that began or stopped need not be told from the rest any more, or -1. */
	private long until = -1;
	private int looks;
	private int looked;
	private float cover;
	private final BlockPos.MutableBlockPos above = new BlockPos.MutableBlockPos();
	private @Nullable GpuBuffer corners;
	/** Those drawn, and where each is in the world along x and z. */
	private final Source[] shown = new Source[MOST];
	private final double[] at = new double[MOST * 2];

	private Source[] offered = new Source[64];
	/** Of each: its place in the world and how far off it is. */
	private double[] places = new double[64 * 3];
	private int[] lights = new int[64];
	/** The part of what it could that each gives, and below 0 if it is not drawn. */
	private float[] shares = new float[64];
	private int offers;
	private final int[] near = new int[KINDS.size() * ACROSS * ACROSS];
	private final int[] rings = new int[(int) (FAR + STEP) + 2];
	private final Shots.@Nullable Picture[] pictures = new Shots.Picture[KINDS.size()];

	/** Sources drawn. */
	int count() {
		return this.count;
	}

	/** What the great ones would cover if there were no limit, as {@link #COVER} counts. */
	float cover() {
		return this.cover;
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

	/** How often all of it is drawn over itself in a picture, once if nobody asks: a time too short to be measured can be measured many times over. */
	void repeat(int times) {
		this.times = times;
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
			IntBuffer to = this.trail.room(ENGINES * STRIDE);
			put(to, this.driving++ * STRIDE, g, 1, DRIVES, x, y, z, (float) (way / TRAIL - Math.floor(way / TRAIL)), OPEN, FULL, 1, dirX * TRAIL, dirZ * TRAIL, light, picture(g.kind, models));
		}
	}

	void driven() {
		this.trail.send(this.driving * STRIDE);
	}

	/** The point all is counted from has moved. */
	void moved() {
		this.must = true;
	}

	/**
	 * Now and then looks what is above a few of those drawn, for somebody may have built a roof there or taken it away. Heights count from {@code ground}.
	 */
	void look(BlockGetter level, double ground) {
		if (this.count == 0 || ++this.looks % LOOKS != 0) {
			return;
		}

		for (int i = 0; i < Math.min(LOOKED, this.count); i++) {
			int k = this.looked = (this.looked + 1) % this.count;
			this.must |= this.shown[k].look(level, this.above, this.at[k * 2], ground + this.shown[k].y, this.at[k * 2 + 1]);
		}
	}

	/** Whether to go through all sources now. Heights count from the ground machines stand on. */
	boolean due(double x, double y, double z, long tick) {
		if (this.until >= 0 && tick >= this.until) {
			this.until = -1;
			this.stale = true;
		}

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

	/** One that {@link Source#gives}, with the corner of its chunk. */
	void offer(Source s, double cornerX, double cornerZ, int light) {
		double x = cornerX + s.x;
		double z = cornerZ + s.z;

		double counted = s.reach + STEP + 3 * SQUARE;

		if (Math.abs(x - this.camX) >= counted || Math.abs(z - this.camZ) >= counted) {
			return;
		}

		if (this.offers == this.offered.length) {
			this.offered = Arrays.copyOf(this.offered, this.offers * 2);
			this.places = Arrays.copyOf(this.places, this.offers * 6);
			this.lights = Arrays.copyOf(this.lights, this.offers * 2);
			this.shares = Arrays.copyOf(this.shares, this.offers * 2);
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

	/** Whether one of the great is among those that stay in the distance. It hangs on where it stands and how many stand there, so none comes or goes as the camera moves. */
	static boolean stays(float own, float among) {
		return own * 8 % 1 < STAY / among;
	}

	/** Writes the nearest of those offered, counted from the anchor. */
	void finish(BlockGetter level, double ground, int anchorX, int anchorZ, long tick, Models models) {
		this.written++;
		Arrays.fill(this.near, 0);
		Arrays.fill(this.rings, 0);

		for (int i = 0; i < this.offers; i++) {
			this.near[square(this.offered[i].gift.kind, this.places[i * 3], this.places[i * 3 + 1])]++;
		}

		for (int i = 0; i < this.offers; i++) {
			Source s = this.offered[i];
			double x = this.places[i * 3];
			double z = this.places[i * 3 + 1];
			double d = this.places[i * 3 + 2];
			float share = -1;

			if (d < s.reach + STEP) {
				float among = among(s.gift.kind, x, z);
				share = !s.gift.great() ? share(among, s.gift.alone) : stays(own(x, z), among) ? 1 : d < THERE + STEP ? 0 : -1;
			}

			this.shares[i] = share;

			if (share >= 0) {
				this.rings[(int) d]++;
			}
		}

		// The ring in which there would be too many, and how many of it still go in.
		int last = 0;
		int left = MOST;

		while (last < this.rings.length && this.rings[last] <= left) {
			left -= this.rings[last++];
		}

		// The furthest ring comes first. From here on each says where in the list its next one goes.
		int n = last < this.rings.length ? left : 0;

		for (int r = last; r >= 0; r--) {
			if (r < last) {
				int those = this.rings[r];
				this.rings[r] = n;
				n += those;
			} else if (r < this.rings.length) {
				this.rings[r] = 0;
			}
		}

		float cover = 0;

		for (int i = 0; i < this.offers; i++) {
			if (this.shares[i] >= 0 && this.offered[i].gift.great()) {
				cover += cover(this.offered[i].gift, this.places[i * 3 + 2], this.shares[i]);
			}
		}

		float fewer = Math.clamp(COVER / Math.max(cover, 1), LEAST, 1);
		this.cover = cover;
		IntBuffer to = this.upload.room(Math.max(1, n) * STRIDE);

		for (int i = 0; i < this.offers; i++) {
			double d = this.places[i * 3 + 2];

			if (this.shares[i] < 0 || (int) d > last || (int) d == last && left-- <= 0) {
				continue;
			}

			int k = this.rings[(int) d]++;
			Source s = this.offered[i];
			double x = this.places[i * 3];
			double z = this.places[i * 3 + 1];

			if (s.roof < 0) {
				s.look(level, this.above, x, ground + s.y, z);
			}

			if (s.began >= 0 || s.ended >= 0) {
				this.until = Math.max(this.until, tick + s.gift.life + 1);
			}

			this.shown[k] = s;
			this.at[k * 2] = x;
			this.at[k * 2 + 1] = z;
			put(to, k * STRIDE, s.gift, s.gift.great() ? fewer : 1, DOES[s.gift.kind], (float) (x - anchorX), s.y, (float) (z - anchorZ), own(x, z), s.roof, s.strength, this.shares[i], s.began, s.ended, this.lights[i], picture(s.gift.kind, models));
		}

		// Of what is gone nothing stays behind.
		Arrays.fill(this.shown, n, Math.max(n, this.count), null);

		Arrays.fill(this.offered, 0, this.offers, null);
		this.count = n;
		this.upload.send(n * STRIDE);
		this.took = Math.max(this.took, System.nanoTime() - this.wrote);
	}

	/** How much of the view the puffs of one that stands so far off cover, as plume.vsh makes them, but for every other of the old ones, which it leaves out. */
	private static float cover(Gift g, double d, float share) {
		double wide = g.first + (g.last - g.first) * 0.55;
		double near = Math.max(d, 6);
		double there = share > 0 ? 1 : 1 - Math.clamp((d - 10) / (THERE - 10), 0, 1);
		return (float) (g.faces * Math.clamp(1.3 - d / 160, 0.5, 1) * there * wide * wide / (near * near));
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

	/** The fields are those of {@link #SOURCE}; {@code plume.vsh} says what they are. */
	private static void put(IntBuffer to, int at, Gift g, float fewer, int does, float x, float y, float z, float own, float roof, int strength, float share, float spanX, float spanZ, int light,
			Shots.Picture p) {
		float[] f = {x, y, z, own, g.first / 2, g.last / 2, g.rise, g.life, g.faces * fewer, does + 4 * p.moments(), roof, strength + Math.min(share, 0.999f), spanX, spanZ};

		for (int k = 0; k < f.length; k++) {
			to.put(at + k, Float.floatToRawIntBits(f[k]));
		}

		to.put(at + 14, g.kind == SPARKS ? Shots.BRIGHT : light);
		to.put(at + 15, Math.round(DENSE[g.kind] * 255) << 24 | Math.round(BRIGHTS[g.kind] * 255));
		to.put(at + 16, Float.floatToRawIntBits(p.u0()));
		to.put(at + 17, Float.floatToRawIntBits(p.v0()));
		to.put(at + 18, Float.floatToRawIntBits(p.u1()));
		to.put(at + 19, Float.floatToRawIntBits(p.v1()));
	}

	/** Outside of any pass, before the first is drawn. */
	void ready() {
		if (this.corners == null) {
			ByteBuffer b = ByteBuffer.allocateDirect(PUFFS * 64).order(ByteOrder.nativeOrder());

			for (int i = 0; i < PUFFS; i++) {
				// 0, a half, a quarter, three quarters, and so on.
				float apart = Integer.reverse(i) >>> 32 - Integer.numberOfTrailingZeros(PUFFS);
				apart /= PUFFS;
				b.asFloatBuffer().put(i * 16, new float[] {-1, -1, i, apart, 1, -1, i, apart, 1, 1, i, apart, -1, 1, i, apart});
			}

			this.corners = RenderSystem.getDevice().createBuffer(() -> "Throughput puff", GpuBuffer.USAGE_VERTEX, b);
			RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(PUFFS * 6);
		}
	}

	/** After all that hides what is behind it, and the water. */
	void draw(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock) {
		if (this.corners == null || this.count == 0 && this.driving == 0 || this.times == 0) {
			return;
		}

		Instances.begin(pass, Drawn.PIPELINE, textures, modelView, offset, clock);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.corners.slice());
		pass.setIndexBuffer(indices.getBuffer(PUFFS * 6), indices.type());

		for (int i = 0; i < this.times; i++) {
			draw(pass, this.upload, this.count);
			draw(pass, this.trail, this.driving);
		}
	}

	private static void draw(RenderPass pass, Instances.Upload from, int count) {
		if (count > 0) {
			GpuBufferSlice records = from.slice();
			pass.setVertexBuffer(1, records);
			pass.drawIndexed(PUFFS * 6, count, 0, 0, 0);
		}
	}

	void clear() {
		this.count = 0;
		this.must = true;
		this.driving = 0;
		this.upload.close();
		this.trail.close();
		Arrays.fill(this.shown, null);

		if (this.corners != null) {
			this.corners.close();
			this.corners = null;
		}

		Arrays.fill(this.pictures, null);
	}
}
