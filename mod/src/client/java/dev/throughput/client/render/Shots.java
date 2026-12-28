package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.buffers.GpuBufferSlice;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;
import java.util.Arrays;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * Draws what flies from who shoots to who is shot at: one record to a shot, written once. The record says
 * when it leaves and how long it takes, so the GPU moves it by the clock and hides it when it is over; a
 * shot that hits at once is there for a moment and grows thin. All of them are one draw. Render thread.
 *
 * <p>A shot is a plain stripe unless there is a picture of it, {@code textures/block/effect/<name>.png}, its top to the front; a ray
 * has it five times over. A {@code <name>-muzzle.png} is shown where it leaves and a {@code <name>-hit.png} where it lands, turned to the
 * camera, and a {@code <name>-cloud.png} flies with it and swells: square, 16 texels to a block, the moments of it from top to bottom, all sides in
 * sixteens, as a smaller one takes the atlas its smaller levels. A texel is there or it is not. The names are in {@link #NAMES}.
 */
final class Shots {
	/** Pieces to a shot; the shader has the same. */
	private static final int PIECES = 5;
	private static final VertexFormat CORNER = VertexFormat.builder(0).addAttribute("Corner", GpuFormat.RGB32_FLOAT).build();
	private static final VertexFormat SHOT = VertexFormat.builder(1)
			.addAttribute("From", GpuFormat.RGBA32_FLOAT)
			.addAttribute("To", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Build", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Light", GpuFormat.RG16_SINT)
			.addAttribute("Tint", GpuFormat.RGBA8_UNORM)
			.addAttribute("Picture", GpuFormat.RGBA32_FLOAT)
			.build();
	/** Ints to a shot. */
	static final int STRIDE = SHOT.getVertexSize() / 4;
	/** Light of what gives its own. */
	static final int BRIGHT = 240 | 240 << 16;

	/** Apart, as it can be made in the running game only. */
	private static final class Drawn {
		static final RenderPipeline PIPELINE = of(0.1f).build();
		/**
		 * For what machines give off, which is loose texels: the game makes the smaller sizes of a picture so that as much of it passes 0.5 as
		 * in the full one. At 0.1 they would grow together, and steam be a solid cloud from afar.
		 */
		static final RenderPipeline LOOSE = of(0.5f).withLocation(Throughput.id("pipeline/plume")).build();

		private static RenderPipeline.Builder of(float cutout) {
			return Instances.pipeline("shot", cutout).withFragmentShader(Throughput.id("core/shot")).withCull(false).withVertexBinding(0, CORNER).withVertexBinding(1, SHOT);
		}
	}

	/**
	 * What a kind of shot looks like. In blocks: half as wide as it is; as long as a piece of it is, 0 for one that is there all the way at
	 * once; and how high above the straight line it flies, as a part of its way. {@code apart} are the ticks from piece to piece, 0 if it is
	 * a single one, or how far a flash strays. {@code ticks} is how long one that hits at once is there. {@code height} is where it hits.
	 * With a picture of its own it is as wide and as long as that says ({@code art/field/README.md}, "Effects"), for a picture has room
	 * beside the light.
	 */
	private record Look(float width, float length, float arc, float apart, int ticks, float height, boolean bright, int tint, float own, float ownLength) {
	}

	/** By {@code Layout.LOOK_*}. The tints are ABGR, as the GPU reads them. */
	private static final Look[] LOOKS = {null,
			new Look(0.03f, 3, 0, 0, 3, 1, true, 0xFFB4E2FF, 0.11f, 3),
			new Look(0.045f, 0, 0, 0, 12, 1, true, 0xFFFFF4EC, 0.21f, 0),
			new Look(0.04f, 0, 0, 0.45f, 12, 1, true, 0xFFFFE8D8, 0.4f, 0),
			new Look(0.13f, 0.5f, 0.14f, 1.2f, 20, 0.3f, false, 0xFF3C8A84, 0.25f, 1),
			new Look(0.2f, 0.7f, 0.06f, 1, 20, 0.3f, true, 0xFF5AB4FF, 0.3f, 1.4f),
			new Look(0.2f, 1.1f, 0.22f, 0, 20, 0.2f, false, 0xFF3E4246, 0.3f, 1.2f),
			new Look(0.12f, 1.1f, 0.04f, 0, 20, 0.6f, false, 0xFF6E747A, 0.25f, 1.5f)};

	/**
	 * A flash, a splash or a cloud, turned to the camera: ticks to a moment of it, whether it lights itself, and how far the ground is below its
	 * middle, as a part of its size. 0: it is where the shot is, and stands on nothing. {@code strays} is how far one is from the next, in blocks.
	 */
	private record Flash(int moment, boolean bright, float foot, float strays) {
		Flash(int moment, boolean bright, float foot) {
			this(moment, bright, foot, 0);
		}
	}

	/** By {@code Layout.LOOK_*}; how long each moment is there is the pictures' own choice, {@code FACING} in {@code art/field/effects.py}. */
	private static final Flash[] MUZZLES = {null, new Flash(2, true, 0), new Flash(2, true, 0), new Flash(2, true, 0), new Flash(3, false, 0), new Flash(3, true, 0),
			new Flash(5, true, 0), new Flash(5, false, 0)};
	private static final Flash[] HITS = {null, new Flash(3, false, 0), new Flash(4, true, 0), new Flash(3, true, 0), new Flash(5, false, 0.3f), new Flash(5, true, 0.44f, 0.9f),
			new Flash(6, true, 0.3f), new Flash(5, true, 0.3f)};
	private static final Flash DEATH = new Flash(5, false, 0.3f);

	/** By {@code Layout.LOOK_*} too. */
	private static final String[] NAMES = {null, "bullet", "ray", "lightning", "spit", "flame", "shell", "rocket"};
	private static final String[] PLACES = {"", "-muzzle", "-hit", "-cloud"};
	private static final int WHOLE = 0;
	private static final int MUZZLE = 1;
	private static final int HIT = 2;
	private static final int CLOUD = 3;
	/** How many times as large a cloud is in the end as at first, and as its picture. */
	private static final float SWELLS = 6;
	private static final float SWOLLEN = 1.35f;
	/** A picture in the atlas: its corners, half its width in blocks, and how many moments it has. */
	record Picture(float u0, float v0, float u1, float v1, float half, int moments) {
		static final Picture NONE = new Picture(0, 0, 0, 0, 0, 1);

		static Picture of(TextureAtlasSprite s) {
			return new Picture(s.getU0(), s.getV0(), s.getU1(), s.getV1(), s.contents().width() / 32f, Math.max(1, s.contents().height() / s.contents().width()));
		}
	}

	/** Which pictures there are: by look, then of all of it, its muzzle, its hit and its cloud. {@code plain} is there for a stripe without one. */
	record Pictures(Picture plain, @Nullable Picture[][] own, @Nullable Picture death) {
		static final Pictures NONE = new Pictures(Picture.NONE, new Picture[NAMES.length][PLACES.length], null);

		static Pictures of(Models models) {
			Picture[][] own = new Picture[NAMES.length][PLACES.length];

			for (int i = 1; i < NAMES.length; i++) {
				for (int k = 0; k < PLACES.length; k++) {
					own[i][k] = of(models, NAMES[i] + PLACES[k]);
				}
			}

			return new Pictures(Picture.of(models.sprite(Models.PLAIN)), own, of(models, "death"));
		}

		static @Nullable Picture of(Models models, String effect) {
			String name = "block/effect/" + effect;
			boolean there = Minecraft.getInstance().getResourceManager().getResource(Throughput.id("textures/" + name + ".png")).isPresent();
			return there ? Picture.of(models.sprite(Throughput.id(name))) : null;
		}
	}

	/** Those of one sim chunk, from its corner. */
	static final class Volley {
		int[] data = {};
		int count;
		/** Flashes and splashes. The frame no longer has a shot when it lands, so they are kept here, each until its tick. */
		int[] marks = {};
		private long[] until = {};
		int marked;
		/** The last tick whose shots left their marks. */
		private long read = Long.MIN_VALUE;

		/** Starts over at {@code tick} with room for so many shots, each with a cloud. */
		void begin(int most, long tick) {
			this.count = 0;

			if (this.data.length < 2 * most * STRIDE) {
				this.data = new int[2 * most * STRIDE];
			}

			sweep(tick);
		}

		/** Forgets what is over: the clock comes round again, and would show it once more. */
		void sweep(long tick) {
			int left = 0;

			for (int i = 0; i < this.marked; i++) {
				if (this.until[i] > tick) {
					System.arraycopy(this.marks, i * STRIDE, this.marks, left * STRIDE, STRIDE);
					this.until[left++] = this.until[i];
				}
			}

			this.marked = left;
		}

		void end(long tick) {
			this.read = tick;
		}

		int size() {
			return this.count + this.marked;
		}

		/** The tick at which the last of its flashes is over. */
		long over() {
			long last = Long.MIN_VALUE;

			for (int i = 0; i < this.marked; i++) {
				last = Math.max(last, this.until[i]);
			}

			return last;
		}

		/**
		 * One shot. It leaves at {@code x}, {@code y}, {@code z} in the tick {@code leaves} and is on its way for {@code ticks}, or hits at once if
		 * they are 0; {@code height} is how high it hits, 0 for as high as such a one does. Says nothing of what flies nowhere, as a bite.
		 */
		void add(Pictures pictures, int look, float x, float y, float z, float toX, float toZ, float height, long leaves, int ticks, int light) {
			Look l = look < LOOKS.length ? LOOKS[look] : null;

			if (l == null) {
				return;
			}

			Picture own = pictures.own[look][WHOLE];
			float way = (float) Math.hypot(toX - x, toZ - z);
			float toY = height > 0 ? height : l.height;
			int bright = l.bright ? BRIGHT : light;
			boolean plain = own == null;
			put(this.data, this.count++, x, y, z, leaves, toX, toY, toZ, ticks > 0 ? ticks : l.ticks, plain ? l.width : l.own, plain ? l.length : l.ownLength, l.arc * way,
					l.apart, bright, plain ? l.tint : -1, plain ? pictures.plain : own);

			Picture cloud = pictures.own[look][CLOUD];

			if (cloud != null && ticks > 0) {
				put(this.data, this.count++, x, y, z, leaves, toX, toY, toZ, ticks, cloud.half * SWOLLEN, -SWELLS, cloud.moments, l.arc * way, bright, -1, cloud);
			}

			if (leaves > this.read) {
				mark(pictures.own[look][MUZZLE], MUZZLES[look], 1, x, y, z, leaves, light);
				mark(pictures.own[look][HIT], HITS[look], 1, toX, toY, toZ, leaves + ticks, light);
			}
		}

		/** A creature's end, {@code size} times as large as it is drawn. */
		void death(Pictures pictures, float size, float x, float z, long from, int light) {
			mark(pictures.death, DEATH, size, x, 0, z, from, light);
		}

		private void mark(@Nullable Picture p, Flash flash, float size, float x, float y, float z, long from, int light) {
			if (p == null) {
				return;
			}

			if (this.until.length == this.marked) {
				int more = Math.max(8, this.marked * 2);
				this.until = Arrays.copyOf(this.until, more);
				this.marks = Arrays.copyOf(this.marks, more * STRIDE);
			}

			int ticks = p.moments * flash.moment;

			if (flash.strays > 0) {
				int r = (int) (from * 0x9E3779B97F4A7C15L >>> 40);
				x += ((r & 255) / 127.5f - 1) * flash.strays;
				z += ((r >> 8 & 255) / 127.5f - 1) * flash.strays;
				size *= 0.8f + (r >> 16 & 255) / 400f;
			}

			float half = p.half * size;
			float at = flash.foot > 0 ? flash.foot * 2 * half : y;
			this.until[this.marked] = from + ticks;
			// A length below 0 is the shader's sign for one that faces the camera, and says how many times as large it grows.
			put(this.marks, this.marked++, x, at, z, from, x, at, z, ticks, half, -1, p.moments, 0, flash.bright ? BRIGHT : light, -1, p);
		}

		private static void put(int[] to, int i, float x, float y, float z, long from, float toX, float toY, float toZ, float ticks, float width, float length, float rise,
				float apart, int light, int tint, Picture p) {
			float[] f = {x, y, z, Math.floorMod(from, DynamicRenderer.CLOCK), toX, toY, toZ, ticks, width, length, rise, apart};
			int at = i * STRIDE;

			for (int k = 0; k < f.length; k++) {
				to[at + k] = Float.floatToRawIntBits(f[k]);
			}

			to[at + 12] = light;
			to[at + 13] = tint;
			to[at + 14] = Float.floatToRawIntBits(p.u0);
			to[at + 15] = Float.floatToRawIntBits(p.v0);
			to[at + 16] = Float.floatToRawIntBits(p.u1);
			to[at + 17] = Float.floatToRawIntBits(p.v1);
		}
	}

	private final Instances.Upload upload = new Instances.Upload("Throughput shots");
	private @Nullable GpuBuffer corners;
	private int used;
	private int count;

	/** Shots laid out, among them such as are over. */
	int count() {
		return this.count;
	}

	/** Outside of any pass, like {@link #finish}. */
	void begin(int most) {
		this.used = 0;
		this.upload.room(Math.max(1, most * STRIDE));
	}

	void add(Volley v, float x, float z) {
		add(v.data, v.count, x, z);
		add(v.marks, v.marked, x, z);
	}

	private void add(int[] from, int count, float x, float z) {
		int n = count * STRIDE;
		IntBuffer to = this.upload.room(this.used + n);
		to.put(this.used, from, 0, n);

		for (int k = 0; k < n; k += STRIDE) {
			to.put(this.used + k, Instances.Upload.moved(from[k], x));
			to.put(this.used + k + 2, Instances.Upload.moved(from[k + 2], z));
			to.put(this.used + k + 4, Instances.Upload.moved(from[k + 4], x));
			to.put(this.used + k + 6, Instances.Upload.moved(from[k + 6], z));
		}

		this.used += n;
	}

	void finish() {
		this.count = this.used / STRIDE;

		if (this.count == 0) {
			return;
		}

		this.upload.send(this.used);
	}

	/** Outside of any pass, before the first is drawn. */
	void ready() {
		if (this.corners == null) {
			ByteBuffer b = ByteBuffer.allocateDirect(PIECES * 48).order(ByteOrder.nativeOrder());

			for (int i = 0; i < PIECES; i++) {
				b.asFloatBuffer().put(i * 12, new float[] {0, 0, i, 0, 1, i, 1, 1, i, 1, 0, i});
			}

			this.corners = RenderSystem.getDevice().createBuffer(() -> "Throughput shot", GpuBuffer.USAGE_VERTEX, b);
			RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(PIECES * 6);
		}
	}

	/** {@code clock}: as for all that moves, its first number the ticks. */
	void draw(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock) {
		if (this.count > 0) {
			draw(pass, Drawn.PIPELINE, textures, modelView, offset, clock, this.upload.slice(), this.count);
		}
	}

	/** What machines give off is drawn like this too, from records of its own. */
	void drawLoose(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock, GpuBufferSlice records, int count) {
		draw(pass, Drawn.LOOSE, textures, modelView, offset, clock, records, count);
	}

	private void draw(RenderPass pass, RenderPipeline pipeline, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock, GpuBufferSlice records, int count) {
		if (this.corners == null) {
			return;
		}

		Instances.begin(pass, pipeline, textures, modelView, offset, clock);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.corners.slice());
		pass.setVertexBuffer(1, records);
		pass.setIndexBuffer(indices.getBuffer(PIECES * 6), indices.type());
		pass.drawIndexed(PIECES * 6, count, 0, 0, 0);
	}

	void clear() {
		this.count = 0;
		this.upload.close();

		if (this.corners != null) {
			this.corners.close();
			this.corners = null;
		}
	}
}
