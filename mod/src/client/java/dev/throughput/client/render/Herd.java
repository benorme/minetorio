package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Scale;
import it.unimi.dsi.fastutil.ints.Int2IntOpenHashMap;
import java.nio.IntBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Draws creatures by the hundred: two draws to a sort, near and from afar, and one small record to a
 * creature, written only when the core says something new of its sim chunk. Between ticks and between
 * strides the GPU moves them on by itself, and it picks for each the mesh for its distance where both
 * are laid out. So a frame costs the processor a look at each sim chunk. Render thread.
 */
public final class Herd {
	/** In blocks: from here on they are drawn as from afar. The art is made for it. */
	static final float SWITCH = 28 * Scale.BLOCKS_PER_TILE;
	/** How far one may be from where its record has it, or its middle from its foot. */
	private static final float SLACK = 2 * Scale.BLOCKS_PER_TILE;

	private static final VertexFormat PLACE = VertexFormat.builder(1)
			.addAttribute("Place", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Gait", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Strike", GpuFormat.RG32_FLOAT)
			.addAttribute("Speed", GpuFormat.RG16_SINT)
			.addAttribute("Light", GpuFormat.RG16_SINT)
			.addAttribute("Tint", GpuFormat.RGBA8_UNORM)
			.build();
	/** Ints to a creature. */
	static final int STRIDE = PLACE.getVertexSize() / 4;

	/** Apart, as it can be made in the running game only, and a herd is laid out without it. */
	private static final class Drawn {
		static final RenderPipeline PIPELINE = Instances.pipeline("herd").withVertexBinding(0, HerdMesh.FORMAT).withVertexBinding(1, PLACE).build();
	}

	static final int NEAR = 0;
	static final int BORDER = 1;
	static final int AFAR = 2;

	/** The creatures of one sim chunk, from its corner. */
	static final class Flock {
		private HerdMesh.Kind[] kinds = {};
		private int[][] data = {};
		private int[] used = {};
		private int sorts;
		/** What the last layout took it for. */
		private int side = -1;

		void clear() {
			Arrays.fill(this.used, 0, this.sorts, 0);
		}

		boolean empty() {
			for (int i = 0; i < this.sorts; i++) {
				if (this.used[i] > 0) {
					return false;
				}
			}

			return true;
		}

		/**
		 * One creature: its middle on the ground in blocks, its size, 1 as it is drawn; heading in turns clockwise from north and
		 * its change in a tick; strides made and those of a tick; when its next blow begins on the shaders' clock and the ticks from one to
		 * the next, 0 if it does not strike; its speed in the core's units to a tick.
		 */
		void add(HerdMesh.Kind kind, float x, float y, float z, float size, float heading, float turning, float strides, float pace, float begins, float pause,
				int vx, int vz, int light, int tint) {
			int s = 0;

			// A handful of sorts live in one place.
			while (s < this.sorts && this.kinds[s] != kind) {
				s++;
			}

			if (s == this.sorts) {
				if (s == this.kinds.length) {
					this.kinds = Arrays.copyOf(this.kinds, s + 4);
					this.data = Arrays.copyOf(this.data, s + 4);
					this.used = Arrays.copyOf(this.used, s + 4);
				}

				this.kinds[s] = kind;
				this.data[s] = new int[8 * STRIDE];
				this.used[s] = 0;
				this.sorts++;
			}

			int n = this.used[s];
			int[] to = this.data[s];

			if (n + STRIDE > to.length) {
				this.data[s] = to = Arrays.copyOf(to, to.length * 2);
			}

			to[n] = Float.floatToRawIntBits(x);
			to[n + 1] = Float.floatToRawIntBits(y);
			to[n + 2] = Float.floatToRawIntBits(z);
			to[n + 3] = Float.floatToRawIntBits(size);
			to[n + 4] = Float.floatToRawIntBits(heading * TURN);
			to[n + 5] = Float.floatToRawIntBits(turning * TURN);
			to[n + 6] = Float.floatToRawIntBits(strides);
			to[n + 7] = Float.floatToRawIntBits(pace);
			to[n + 8] = Float.floatToRawIntBits(begins);
			to[n + 9] = Float.floatToRawIntBits(pause);
			to[n + 10] = vx & 0xFFFF | vz << 16;
			to[n + 11] = light;
			to[n + 12] = tint;
			this.used[s] = n + STRIDE;
		}

		/** One that died at {@code from} on the shaders' clock: it stands no more, so what would say how it moves says how it falls. */
		void fall(HerdMesh.Kind kind, float x, float z, float heading, float strides, float from, boolean left, int light) {
			add(kind, x, 0, z, kind.size, heading, left ? LEAN : -LEAN, strides, 0, from, -1, Math.round(kind.drop * Layout.FX), Math.round(kind.top * Layout.FX), light, -1);
		}
	}

	private static final float TURN = (float) (2 * Math.PI);
	/** Ticks that one takes to go down and vanish. The shader has the same. */
	static final int FALL = 30;
	/** How far one leans over as it falls, in turns. */
	private static final float LEAN = 0.04f;

	/** Ticks that a blow takes to be seen, or the time between two if that is less. The shader has the same. */
	private static final int BLOW = 45;

	/**
	 * When the motion of a creature's next blow begins, on the shaders' clock at {@code tick}. A bite is done with it, what is
	 * spat leaves in the middle of it.
	 */
	static float begins(SectionFrame.Creature r, long tick, boolean spits) {
		int left = (short) (r.next() - (int) tick);
		float lead = Math.min(r.pause(), BLOW) * (spits ? 0.5f : 1);
		return Math.floorMod(tick + left, DynamicRenderer.CLOCK) - lead;
	}

	/** Creatures that no core knows of, for tests: they stand in for those of the frame. */
	public interface Source {
		/** Another number whenever something about those in a sim chunk is not as it was said last: while one of them moves, every tick. */
		int version(int cx, int cz);

		List<SectionFrame.Creature> in(int cx, int cz);
	}

	/**
	 * What this client remembers of each creature in view: how far it is through its stride, and which way it is seen to face.
	 * The core turns one at once; here it takes a moment.
	 */
	static final class Walkers {
		/** So many ticks unheard of and one may be forgotten, if there are many more of them than are seen. */
		static final int MEMORY = 120;
		private static final int SPARE = 256;
		/** What one turns in a tick at most, in 65536ths: right about in half a second. */
		private static final int QUICKEST = 65536 / 60;

		private final Int2IntOpenHashMap slots = new Int2IntOpenHashMap();
		private int[] ids = new int[64];
		private int[] lives = new int[64];
		private int[] x = new int[64];
		private int[] z = new int[64];
		private int[] facing = new int[64];
		private long[] tick = new long[64];
		private float[] strides = new float[64];
		private int[] turning = new int[64];
		private long swept;

		Walkers() {
			this.slots.defaultReturnValue(-1);
		}

		int count() {
			return this.slots.size();
		}

		void clear() {
			this.slots.clear();
		}

		/**
		 * A creature is at a place, in the core's units, and faces so many 65536ths of a turn; its number is used again after a death, for
		 * another life. Says where the rest is kept; that holds until the next call. One that comes into view, or is somewhere else at
		 * once, starts with a stride of its own. {@code arm}: how far behind its place its body is, in tiles; it walks round as it turns, and
		 * would seem to be swung about if its legs stood still.
		 */
		int seen(int id, int life, long now, int x, int z, int facing, float stridesToATile, float arm) {
			int i = this.slots.get(id);
			boolean known = i >= 0 && now >= this.tick[i] && life == this.lives[i];

			if (i < 0) {
				i = this.slots.size();

				if (i == this.ids.length) {
					grow(i * 2);
				}

				this.slots.put(id, i);
				this.ids[i] = id;
			}

			int passed = known ? (int) Math.min(now - this.tick[i], MEMORY) : 0;
			float moved = known ? (float) Math.hypot(x - this.x[i], z - this.z[i]) / Layout.FX : 0;

			// None goes a tile in a tick. One that rested is heard of again after a long time.
			if (!known || moved > 2 + passed) {
				this.strides[i] = (id * 0x9E3779B9 >>> 8) / (float) (1 << 24);
				this.facing[i] = facing;
			} else if (passed > 0) {
				// One that stood for long turns now, not since it was heard of last.
				int most = QUICKEST * Math.min(passed, 4);
				int turned = Math.clamp((short) (facing - this.facing[i]), -most, most);
				this.facing[i] += turned;
				float s = this.strides[i] + (moved + round(turned / 65536f, arm)) * stridesToATile;
				this.strides[i] = s - (float) Math.floor(s);
			}

			this.turning[i] = Math.clamp((short) (facing - this.facing[i]), -QUICKEST, QUICKEST);
			this.lives[i] = life;
			this.x[i] = x;
			this.z[i] = z;
			this.tick[i] = now;
			return i;
		}

		/** Tiles that a body so far behind its place goes round in so many turns. */
		static float round(float turns, float arm) {
			return Math.abs(turns) * TURN * arm;
		}

		/** Where one is kept, or -1. */
		int find(int id, int life) {
			int i = this.slots.get(id);
			return i >= 0 && this.lives[i] == life ? i : -1;
		}

		/** From 0 to 1 through its stride. */
		float strides(int i) {
			return this.strides[i];
		}

		/** Which way it is seen to face, in turns. */
		float facing(int i) {
			return (this.facing[i] & 0xFFFF) / 65536f;
		}

		/** Turns it makes in a tick; 0 once it is seen to face where it does. */
		float turning(int i) {
			return this.turning[i] / 65536f;
		}

		/** Lets go of those that went, once they are more than the {@code present}. */
		void sweep(long now, int present) {
			if (this.slots.size() < 2 * present + SPARE || now - this.swept < MEMORY && now >= this.swept) {
				return;
			}

			this.swept = now;

			for (int i = this.slots.size() - 1; i >= 0; i--) {
				if (now - this.tick[i] > MEMORY || now < this.tick[i]) {
					int last = this.slots.size() - 1;
					this.slots.remove(this.ids[i]);

					if (i != last) {
						this.ids[i] = this.ids[last];
						this.lives[i] = this.lives[last];
						this.x[i] = this.x[last];
						this.z[i] = this.z[last];
						this.facing[i] = this.facing[last];
						this.tick[i] = this.tick[last];
						this.strides[i] = this.strides[last];
						this.turning[i] = this.turning[last];
						this.slots.put(this.ids[i], i);
					}
				}
			}
		}

		private void grow(int n) {
			this.ids = Arrays.copyOf(this.ids, n);
			this.lives = Arrays.copyOf(this.lives, n);
			this.x = Arrays.copyOf(this.x, n);
			this.z = Arrays.copyOf(this.z, n);
			this.facing = Arrays.copyOf(this.facing, n);
			this.tick = Arrays.copyOf(this.tick, n);
			this.strides = Arrays.copyOf(this.strides, n);
			this.turning = Arrays.copyOf(this.turning, n);
		}
	}

	private final Instances.Upload upload = new Instances.Upload("Throughput herd");
	private final Instances.Upload library = new Instances.Upload("Throughput creatures");
	private final List<HerdMesh> placed = new ArrayList<>();
	private final List<Flock> flocks = new ArrayList<>();
	private float[] corners = new float[32];
	private final List<HerdMesh.Kind> kinds = new ArrayList<>();
	/** Of each sort: its first creature, how many are near or on the border, the first of those on it or beyond, and how many. */
	private int[] draws = new int[32];
	private int filled;
	private int longest;
	private int count;
	private int vertices;
	private boolean changed;

	/** Creatures laid out. */
	int count() {
		return this.count;
	}

	/** Vertices the GPU goes through for them. */
	int vertices() {
		return this.vertices;
	}

	void begin() {
		this.flocks.clear();
		this.changed = false;
	}

	/**
	 * Those of a sim chunk whose corner is at {@code x}, {@code z} from the point instances count from, and of which the nearest and the
	 * farthest place are so many blocks from the camera. {@code changed}: it is not as it was in the last layout.
	 */
	void add(Flock f, float x, float z, double nearest, double farthest, boolean changed) {
		if (f.empty() && !changed) {
			return;
		}

		int side = side(nearest, farthest);
		this.changed |= changed || side != f.side;
		f.side = side;
		int i = this.flocks.size();
		this.flocks.add(f);

		if (this.corners.length < i * 2 + 2) {
			this.corners = Arrays.copyOf(this.corners, i * 4);
		}

		this.corners[i * 2] = x;
		this.corners[i * 2 + 1] = z;
	}

	static int side(double nearest, double farthest) {
		return farthest + SLACK < SWITCH ? NEAR : nearest - SLACK > SWITCH ? AFAR : BORDER;
	}

	/** Outside of any pass. {@code anew}: other sim chunks are in view than in the last layout, or the point has moved. */
	void finish(boolean anew) {
		if (!this.changed && !anew) {
			return;
		}

		lay();

		for (int i = 0; i < this.kinds.size(); i++) {
			place(this.kinds.get(i).near);
			place(this.kinds.get(i).far);
		}

		this.upload.send(this.count * STRIDE);
	}

	/** Puts them in order: of each sort first the near ones, then those that may be either, then the far ones. */
	IntBuffer lay() {
		this.kinds.clear();
		this.count = 0;
		this.vertices = 0;

		for (Flock f : this.flocks) {
			for (int s = 0; s < f.sorts; s++) {
				HerdMesh.Kind k = f.kinds[s];

				if (f.used[s] == 0) {
					continue;
				}

				if (k.counted[NEAR] + k.counted[BORDER] + k.counted[AFAR] == 0) {
					this.kinds.add(k);
				}

				k.counted[f.side] += f.used[s];
			}
		}

		if (this.draws.length < this.kinds.size() * 4) {
			this.draws = new int[this.kinds.size() * 8];
		}

		int total = 0;

		for (int i = 0; i < this.kinds.size(); i++) {
			HerdMesh.Kind k = this.kinds.get(i);
			k.next[NEAR] = total;
			k.next[BORDER] = total + k.counted[NEAR];
			k.next[AFAR] = k.next[BORDER] + k.counted[BORDER];
			this.draws[i * 4] = total / STRIDE;
			this.draws[i * 4 + 1] = (k.counted[NEAR] + k.counted[BORDER]) / STRIDE;
			this.draws[i * 4 + 2] = k.next[BORDER] / STRIDE;
			this.draws[i * 4 + 3] = (k.counted[BORDER] + k.counted[AFAR]) / STRIDE;
			this.vertices += this.draws[i * 4 + 1] * k.near.vertices + this.draws[i * 4 + 3] * k.far.vertices;
			total += k.counted[NEAR] + k.counted[BORDER] + k.counted[AFAR];
			Arrays.fill(k.counted, 0);
		}

		IntBuffer to = this.upload.room(total);

		for (int i = 0; i < this.flocks.size(); i++) {
			Flock f = this.flocks.get(i);
			float x = this.corners[i * 2];
			float z = this.corners[i * 2 + 1];

			for (int s = 0; s < f.sorts; s++) {
				int n = f.used[s];

				if (n == 0) {
					continue;
				}

				int[] next = f.kinds[s].next;
				int at = next[f.side];
				int[] from = f.data[s];
				to.put(at, from, 0, n);

				for (int k = 0; k < n; k += STRIDE) {
					to.put(at + k, Instances.Upload.moved(from[k], x));
					to.put(at + k + 2, Instances.Upload.moved(from[k + 2], z));
				}

				next[f.side] = at + n;
			}
		}

		this.count = total / STRIDE;
		return to;
	}

	/** Of each sort laid out: its first creature, how many are drawn near, the first of those from afar, and how many. */
	int[] draws() {
		return Arrays.copyOf(this.draws, this.kinds.size() * 4);
	}

	/** Sees to it that a mesh is on the GPU. There are few, so all are sent again for a new one. */
	private void place(HerdMesh m) {
		if (m.first >= 0) {
			return;
		}

		m.first = this.filled / HerdMesh.STRIDE;
		this.placed.add(m);
		this.filled += m.data.length;
		IntBuffer all = this.library.room(this.filled);
		this.placed.forEach(p -> all.put(p.first * HerdMesh.STRIDE, p.data));
		this.library.send(this.filled);

		if (m.vertices > this.longest) {
			this.longest = m.vertices;
			// Grows a shared buffer, which must not happen inside a render pass.
			RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(m.vertices / 4 * 6);
		}
	}

	/** {@code clock}: ticks, and the blocks a unit of speed has carried anything since the last one; {@code ahead} is that in ticks. */
	void draw(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f clock, float ahead) {
		if (this.count == 0) {
			return;
		}

		Instances.begin(pass, Drawn.PIPELINE, textures, modelView, offset, new Matrix4f().m00(clock.m00()).m01(clock.m01()).m02(ahead).m03(SWITCH));
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.library.slice());
		pass.setVertexBuffer(1, this.upload.slice());
		pass.setIndexBuffer(indices.getBuffer(this.longest / 4 * 6), indices.type());

		for (int i = 0; i < this.kinds.size(); i++) {
			HerdMesh.Kind k = this.kinds.get(i);

			if (this.draws[i * 4 + 1] > 0) {
				pass.drawIndexed(k.near.vertices / 4 * 6, this.draws[i * 4 + 1], 0, k.near.first, this.draws[i * 4]);
			}

			if (this.draws[i * 4 + 3] > 0) {
				pass.drawIndexed(k.far.vertices / 4 * 6, this.draws[i * 4 + 3], 0, k.far.first, this.draws[i * 4 + 2]);
			}
		}
	}

	/** Forgets every creature and mesh, as when the models are read again. */
	void clear() {
		begin();
		this.placed.forEach(m -> m.first = -1);
		this.placed.clear();
		this.kinds.clear();
		this.library.close();
		this.upload.close();
		this.filled = 0;
		this.longest = 0;
		this.count = 0;
		this.vertices = 0;
	}
}
