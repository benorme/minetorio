package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.buffers.GpuBufferSlice;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.DepthStencilState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import it.unimi.dsi.fastutil.objects.Reference2IntOpenHashMap;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import net.minecraft.client.renderer.BindGroupLayouts;
import net.minecraft.client.renderer.pipeline.RenderPipelines;
import net.minecraft.client.renderer.pipeline.variant.ItemRenderPipelineVariant;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.joml.Vector4f;
import org.jspecify.annotations.Nullable;

/**
 * Draws many of each of a few hundred meshes: one draw to a mesh, however many
 * machines show it. All meshes share one buffer that only ever grows; what is
 * written while playing is where each instance stands. Render thread.
 */
final class Instances {
	/** Rows of a 3x4 matrix, the light, and the brightness. */
	private static final VertexFormat PLACE = VertexFormat.builder(1)
			.addAttribute("RowX", GpuFormat.RGBA32_FLOAT)
			.addAttribute("RowY", GpuFormat.RGBA32_FLOAT)
			.addAttribute("RowZ", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Light", GpuFormat.RG16_SINT)
			.addAttribute("Tint", GpuFormat.RGBA8_UNORM)
			.build();
	/** Ints to an instance. */
	static final int STRIDE = PLACE.getVertexSize() / 4;

	private static final VertexFormat CORNER = VertexFormat.builder(0).addAttribute("Corner", GpuFormat.RG32_FLOAT).build();
	private static final VertexFormat THING = VertexFormat.builder(1)
			.addAttribute("Middle", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Picture", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Speed", GpuFormat.RG16_SINT)
			.addAttribute("Light", GpuFormat.RG16_SINT)
			.build();
	/** Ints to an item. */
	static final int THING_STRIDE = THING.getVertexSize() / 4;

	private static final RenderPipeline PARTS = pipeline("part").withVertexBinding(0, PartMesh.FORMAT).withVertexBinding(1, PLACE).build();
	private static final RenderPipeline THINGS = pipeline("things").withVertexBinding(0, CORNER).withVertexBinding(1, THING).build();
	private static final Vector4f WHITE = new Vector4f(1, 1, 1, 1);

	static RenderPipeline.Builder pipeline(String name) {
		return pipeline(name, 0.1f);
	}

	/** {@code cutout}: a texel with less than that is not there. */
	static RenderPipeline.Builder pipeline(String name, float cutout) {
		return RenderPipeline.builder(RenderPipelines.MATRICES_FOG_SNIPPET)
				.withLocation(Throughput.id("pipeline/" + name))
				.withVertexShader(Throughput.id("core/" + name))
				.withFragmentShader("core/item")
				.withBindGroupLayout(BindGroupLayouts.LIGHTING)
				.withBindGroupLayout(BindGroupLayouts.SAMPLER0)
				.withBindGroupLayout(BindGroupLayouts.SAMPLER2)
				.withShaderDefine("ALPHA_CUTOUT", cutout)
				.withPrimitiveTopology(PrimitiveTopology.QUADS)
				.withColorTargetState(ItemRenderPipelineVariant.CUTOUT.nonOitColorTargetState())
				.withDepthStencilState(DepthStencilState.DEFAULT);
	}

	/** Ints on their way to the GPU, in a buffer that grows as it must. */
	static final class Upload {
		private final String name;
		private @Nullable GpuBuffer buffer;
		private ByteBuffer bytes = ByteBuffer.allocateDirect(1 << 16).order(ByteOrder.nativeOrder());
		private IntBuffer ints = this.bytes.asIntBuffer();

		Upload(String name) {
			this.name = name;
		}

		/** Room for that many; what was in it is lost. */
		IntBuffer room(int n) {
			if (this.ints.capacity() < n) {
				this.bytes = ByteBuffer.allocateDirect(n * 4 + n).order(ByteOrder.nativeOrder());
				this.ints = this.bytes.asIntBuffer();
			}

			return this.ints;
		}

		void send(int n) {
			if (n == 0) {
				return;
			}

			if (this.buffer == null || this.buffer.size() < n * 4L) {
				close();
				this.buffer = RenderSystem.getDevice().createBuffer(() -> this.name, GpuBuffer.USAGE_VERTEX | GpuBuffer.USAGE_COPY_DST, this.bytes.capacity());
			}

			RenderSystem.getDevice().createCommandEncoder().writeToBuffer(this.buffer.slice(0, n * 4L), this.bytes.clear().limit(n * 4));
		}

		/** A float among them, moved on. */
		static int moved(int bits, float by) {
			return Float.floatToRawIntBits(Float.intBitsToFloat(bits) + by);
		}

		/** All of it, once something was sent. */
		GpuBufferSlice slice() {
			return this.buffer.slice();
		}

		void close() {
			if (this.buffer != null) {
				this.buffer.close();
				this.buffer = null;
			}
		}
	}

	/** Instances by mesh, counted from some point of their own. */
	static final class Records {
		private final Reference2IntOpenHashMap<PartMesh> slots = new Reference2IntOpenHashMap<>();
		private PartMesh[] meshes = new PartMesh[8];
		private int[][] data = new int[8][];
		private int[] used = new int[8];

		Records() {
			this.slots.defaultReturnValue(-1);
		}

		/** Keeps its arrays, as much the same is likely to come again. */
		void clear() {
			Arrays.fill(this.used, 0, this.slots.size(), 0);
		}

		/** Drops the meshes too, once those are no longer in use. */
		void forget() {
			clear();
			this.slots.clear();
		}

		int slot(PartMesh m) {
			int s = this.slots.getInt(m);

			if (s < 0) {
				s = this.slots.size();
				this.slots.put(m, s);

				if (s == this.meshes.length) {
					this.meshes = Arrays.copyOf(this.meshes, s * 2);
					this.data = Arrays.copyOf(this.data, s * 2);
					this.used = Arrays.copyOf(this.used, s * 2);
				}

				this.meshes[s] = m;
				this.data[s] = new int[4 * STRIDE];
				this.used[s] = 0;
			}

			return s;
		}

		/** Copies one instance in and says where it went. */
		int add(int slot, int[] from, int at) {
			int n = this.used[slot];
			int[] to = this.data[slot];

			if (n + STRIDE > to.length) {
				this.data[slot] = to = Arrays.copyOf(to, to.length * 2);
			}

			System.arraycopy(from, at, to, n, STRIDE);
			this.used[slot] = n + STRIDE;
			return n;
		}

		/** Leaves nothing to see of an instance, without moving the others. */
		void blot(int slot, int at) {
			Arrays.fill(this.data[slot], at, at + 12, 0);
		}
	}

	/** One buffer of instances and its draws. */
	static final class Layer {
		private final Upload upload;
		private final List<PartMesh> meshes = new ArrayList<>();
		private final List<Records> parts = new ArrayList<>();
		private float[] offsets = new float[64];
		private float[] least = new float[16];
		/** Of each draw: first instance and count. */
		private int[] draws = new int[64];
		private int vertices;

		Layer(String name) {
			this.upload = new Upload("Throughput " + name);
		}

		/** Vertices drawn. */
		int vertices() {
			return this.vertices;
		}

		void begin() {
			this.parts.clear();
			this.meshes.clear();
			this.vertices = 0;
		}

		/** Meshes with a smaller radius than {@code least} are left out. */
		void add(Records r, float x, float y, float z, float least) {
			int i = this.parts.size();
			this.parts.add(r);

			if (i == this.least.length) {
				this.least = Arrays.copyOf(this.least, i * 2);
				this.offsets = Arrays.copyOf(this.offsets, i * 8);
			}

			this.least[i] = least;
			this.offsets[i * 3] = x;
			this.offsets[i * 3 + 1] = y;
			this.offsets[i * 3 + 2] = z;

			for (int s = 0, n = r.slots.size(); s < n; s++) {
				PartMesh m = r.meshes[s];

				if (r.used[s] > 0 && m.radius >= least) {
					if (m.counted == 0) {
						this.meshes.add(m);
					}

					m.counted += r.used[s];
				}
			}
		}

		/** Outside of any pass. */
		void finish(Instances all) {
			int total = 0;

			if (this.draws.length < this.meshes.size() * 2) {
				this.draws = new int[this.meshes.size() * 3];
			}

			for (int i = 0; i < this.meshes.size(); i++) {
				PartMesh m = this.meshes.get(i);
				all.place(m);
				m.next = total;
				this.draws[i * 2] = total / STRIDE;
				this.draws[i * 2 + 1] = m.counted / STRIDE;
				this.vertices += m.counted / STRIDE * m.vertices;
				total += m.counted;
				m.counted = 0;
			}

			IntBuffer to = this.upload.room(total);

			for (int i = 0; i < this.parts.size(); i++) {
				Records r = this.parts.get(i);
				float x = this.offsets[i * 3];
				float y = this.offsets[i * 3 + 1];
				float z = this.offsets[i * 3 + 2];

				for (int s = 0, n = r.slots.size(); s < n; s++) {
					PartMesh m = r.meshes[s];
					int count = r.used[s];

					if (count == 0 || m.radius < this.least[i]) {
						continue;
					}

					int[] from = r.data[s];
					to.put(m.next, from, 0, count);

					if (x != 0 || y != 0 || z != 0) {
						for (int k = 0; k < count; k += STRIDE) {
							to.put(m.next + k + 3, Upload.moved(from[k + 3], x));
							to.put(m.next + k + 7, Upload.moved(from[k + 7], y));
							to.put(m.next + k + 11, Upload.moved(from[k + 11], z));
						}
					}

					m.next += count;
				}
			}

			this.upload.send(total);
		}

		void close() {
			begin();
			this.upload.close();
		}
	}

	/** Items, each a flat picture. */
	static final class Things {
		private final Upload upload;
		private IntBuffer to;
		private int used;
		private int count;

		Things(String name) {
			this.upload = new Upload("Throughput " + name);
			this.to = this.upload.room(1);
		}

		int count() {
			return this.count;
		}

		/** Room for so many of them. */
		void begin(int most) {
			this.to = this.upload.room(most * THING_STRIDE);
			this.used = 0;
		}

		void add(int[] from, int count, float x, float y, float z) {
			int n = count * THING_STRIDE;
			this.to.put(this.used, from, 0, n);

			for (int k = 0; k < n; k += THING_STRIDE) {
				this.to.put(this.used + k, Upload.moved(from[k], x));
				this.to.put(this.used + k + 1, Upload.moved(from[k + 1], y));
				this.to.put(this.used + k + 2, Upload.moved(from[k + 2], z));
			}

			this.used += n;
		}

		/** Outside of any pass. */
		void finish() {
			this.count = this.used / THING_STRIDE;
			this.upload.send(this.used);
		}

		void close() {
			this.count = 0;
			this.upload.close();
		}
	}

	private final Upload library = new Upload("Throughput parts");
	private final List<PartMesh> placed = new ArrayList<>();
	private int filled;
	private int longest;
	private @Nullable GpuBuffer corners;

	/** Sees to it that a mesh is on the GPU. */
	private void place(PartMesh m) {
		if (m.first >= 0) {
			return;
		}

		int end = this.filled + m.data.length;
		m.first = this.filled / PartMesh.STRIDE;
		this.placed.add(m);
		this.filled = end;

		if (this.library.buffer != null && this.library.buffer.size() >= end * 4L) {
			ByteBuffer b = ByteBuffer.allocateDirect(m.data.length * 4).order(ByteOrder.nativeOrder());
			b.asIntBuffer().put(m.data);
			RenderSystem.getDevice().createCommandEncoder().writeToBuffer(this.library.buffer.slice((end - m.data.length) * 4L, m.data.length * 4L), b);
		} else {
			// Twice the room, so this happens a few times only.
			IntBuffer all = this.library.room(Math.max(1 << 19, end * 2));
			this.placed.forEach(p -> all.put(p.first * PartMesh.STRIDE, p.data));
			this.library.send(end);
		}

		if (m.vertices > this.longest) {
			this.longest = m.vertices;
			// Grows a shared buffer, which must not happen inside a render pass.
			RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(m.vertices / 4 * 6);
		}
	}

	/** Bytes of meshes on the GPU. */
	int bytes() {
		return this.filled * 4;
	}

	/** Forgets every mesh, as when the models are read again. */
	void clear() {
		this.placed.forEach(m -> m.first = -1);
		this.placed.clear();
		this.library.close();
		this.filled = 0;
		this.longest = 0;
	}

	/** Outside of any pass, before the first {@link #drawThings}. */
	void ready() {
		if (this.corners == null) {
			ByteBuffer b = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder());
			b.asFloatBuffer().put(new float[] {0, 0, 0, 1, 1, 1, 1, 0});
			this.corners = RenderSystem.getDevice().createBuffer(() -> "Throughput corners", GpuBuffer.USAGE_VERTEX, b);
			RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(6);
		}
	}

	/** {@code offset}: from the camera to the point instances count from. {@code extra}: what the shader takes from the texture matrix. */
	static void begin(RenderPass pass, RenderPipeline pipeline, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f extra) {
		pass.setPipeline(RenderSystem.getCompiledPipeline(pipeline, pass.activeSubpass()));
		RenderSystem.bindDefaultUniforms(pass);

		for (PreparedRenderType.Texture t : textures) {
			if (!t.name().equals("Sampler1")) {
				pass.setUniform(t.name(), t.textureView(), t.sampler());
			}
		}

		pass.setUniform("DynamicTransforms", RenderSystem.getDynamicUniforms().writeTransform(modelView, WHITE, offset, extra));
	}

	void drawParts(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f extra, Layer... layers) {
		if (this.library.buffer == null) {
			return;
		}

		begin(pass, PARTS, textures, modelView, offset, extra);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.library.buffer.slice());
		pass.setIndexBuffer(indices.getBuffer(this.longest / 4 * 6), indices.type());

		for (Layer l : layers) {
			if (l.upload.buffer == null || l.meshes.isEmpty()) {
				continue;
			}

			pass.setVertexBuffer(1, l.upload.buffer.slice());

			for (int i = 0; i < l.meshes.size(); i++) {
				PartMesh m = l.meshes.get(i);
				pass.drawIndexed(m.vertices / 4 * 6, l.draws[i * 2 + 1], 0, m.first, l.draws[i * 2]);
			}
		}
	}

	void drawThings(RenderPass pass, List<PreparedRenderType.Texture> textures, Matrix4f modelView, Vector3f offset, Matrix4f extra, Things... things) {
		if (this.corners == null) {
			return;
		}

		begin(pass, THINGS, textures, modelView, offset, extra);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.corners.slice());
		pass.setIndexBuffer(indices.getBuffer(6), indices.type());

		for (Things t : things) {
			if (t.count > 0 && t.upload.buffer != null) {
				pass.setVertexBuffer(1, t.upload.buffer.slice());
				pass.drawIndexed(6, t.count, 0, 0, 0);
			}
		}
	}
}
