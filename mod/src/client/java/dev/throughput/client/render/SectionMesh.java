package dev.throughput.client.render;


import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.BufferBuilder;
import com.mojang.blaze3d.vertex.ByteBufferBuilder;
import com.mojang.blaze3d.vertex.DefaultVertexFormat;
import com.mojang.blaze3d.vertex.MeshData;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.buffers.GpuBufferSlice;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.DepthStencilState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import it.unimi.dsi.fastutil.longs.Long2LongOpenHashMap;
import java.nio.ByteBuffer;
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
 * Quads of one section that stand still, kept on the GPU. Each thing in it has a
 * key, and can be blotted out when it starts to move without building the rest
 * again. Render thread.
 */
final class SectionMesh {
	static final RenderPipeline PIPELINE = RenderPipeline.builder(RenderPipelines.MATRICES_FOG_SNIPPET)
			.withLocation(Throughput.id("pipeline/section"))
			.withVertexShader(Throughput.id("core/section"))
			.withFragmentShader("core/item")
			.withBindGroupLayout(BindGroupLayouts.LIGHTING)
			.withBindGroupLayout(BindGroupLayouts.SAMPLER0)
			.withBindGroupLayout(BindGroupLayouts.SAMPLER1)
			.withBindGroupLayout(BindGroupLayouts.SAMPLER2)
			.withVertexBinding(0, DefaultVertexFormat.ENTITY)
			.withShaderDefine("ALPHA_CUTOUT", 0.1f)
			.withPrimitiveTopology(PrimitiveTopology.QUADS)
			.withColorTargetState(ItemRenderPipelineVariant.CUTOUT.nonOitColorTargetState())
			.withDepthStencilState(DepthStencilState.DEFAULT)
			.build();

	private static final ByteBufferBuilder SCRATCH = new ByteBufferBuilder(1 << 20);
	private static final Matrix4f NO_TEXTURE_MATRIX = new Matrix4f();
	private static final Vector4f WHITE = new Vector4f(1, 1, 1, 1);
	private static ByteBuffer blank = ByteBuffer.allocateDirect(4096);

	private @Nullable GpuBuffer buffer;
	private int vertices;
	/** Key to first vertex and count, packed. */
	private final Long2LongOpenHashMap where = new Long2LongOpenHashMap();

	/** Collects a new mesh. Only one at a time. */
	static final class Builder {
		final BufferBuilder out = new BufferBuilder(SCRATCH, PrimitiveTopology.QUADS, DefaultVertexFormat.ENTITY);
		private final Long2LongOpenHashMap where = new Long2LongOpenHashMap();
		private int vertices;

		/** Says that the last {@code n} vertices written belong to {@code key}. */
		void mark(long key, int n) {
			if (n > 0) {
				this.where.put(key, (long) this.vertices << 32 | n);
				this.vertices += n;
			}
		}
	}

	boolean has(long key) {
		return this.where.containsKey(key);
	}

	/** Things in it, blotted out ones not counted. */
	int size() {
		return this.where.size();
	}

	int vertices() {
		return this.vertices;
	}

	Iterable<Long> keys() {
		return this.where.keySet();
	}

	void set(Builder b) {
		close();

		try (MeshData mesh = b.out.build()) {
			if (mesh != null) {
				this.vertices = mesh.drawState().vertexCount();
				this.buffer = RenderSystem.getDevice().createBuffer(() -> "Throughput section", GpuBuffer.USAGE_VERTEX | GpuBuffer.USAGE_COPY_DST,
						mesh.vertexBuffer());
				this.where.putAll(b.where);
				// Grows a shared buffer, which must not happen inside a render pass.
				RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS).getBuffer(mesh.drawState().indexCount());
			}
		}
	}

	/** Collapses a thing's quads to nothing. */
	void remove(long key) {
		long at = this.where.remove(key);

		if (at == 0 || this.buffer == null) {
			return;
		}

		int stride = DefaultVertexFormat.ENTITY.getVertexSize();
		int size = (int) at * stride;

		if (blank.capacity() < size) {
			blank = ByteBuffer.allocateDirect(size * 2);
		}

		RenderSystem.getDevice().createCommandEncoder().writeToBuffer(this.buffer.slice((at >>> 32) * stride, size), blank.clear().limit(size));
	}

	void close() {
		if (this.buffer != null) {
			this.buffer.close();
			this.buffer = null;
		}

		this.vertices = 0;
		this.where.clear();
	}

	/** Once before the draws of one atlas. */
	static void begin(RenderPass pass, List<PreparedRenderType.Texture> textures) {
		pass.setPipeline(RenderSystem.getCompiledPipeline(PIPELINE, pass.activeSubpass()));
		RenderSystem.bindDefaultUniforms(pass);
		textures.forEach(t -> pass.setUniform(t.name(), t.textureView(), t.sampler()));
	}

	/** {@code x, y, z}: from the camera to the section's corner. */
	void draw(RenderPass pass, Matrix4f modelView, float x, float y, float z) {
		if (this.buffer == null || this.where.isEmpty()) {
			return;
		}

		GpuBufferSlice transform = RenderSystem.getDynamicUniforms().writeTransform(modelView, WHITE, new Vector3f(x, y, z), NO_TEXTURE_MATRIX);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		int count = this.vertices / 4 * 6;
		pass.setUniform("DynamicTransforms", transform);
		pass.setVertexBuffer(0, this.buffer.slice());
		pass.setIndexBuffer(indices.getBuffer(count), indices.type());
		pass.drawIndexed(count, 1, 0, 0, 0);
	}
}
