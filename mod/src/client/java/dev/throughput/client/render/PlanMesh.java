package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.DefaultVertexFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.BlendFunction;
import com.mojang.renderpearl.api.pipeline.ColorTargetState;
import com.mojang.renderpearl.api.pipeline.CompareOp;
import com.mojang.renderpearl.api.pipeline.DepthStencilState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.Optional;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.BindGroupLayouts;
import net.minecraft.client.renderer.RenderPassLayouts;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.pipeline.RenderPipelines;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.client.renderer.state.level.CameraRenderState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.joml.Vector4f;
import org.jspecify.annotations.Nullable;

/**
 * Draws what is to be built, see-through and in its own shape, and a frame round what is to be taken away: one buffer
 * for each sim chunk, written aside and only when something in it is another. A frame costs two draws for each chunk in sight
 * that has any, and nothing where there are none. The first draw only says how near the nearest face is, so that of
 * each piece just the outside is seen through and not all it is made of. Render thread, where nothing else is said.
 */
public final class PlanMesh {
	public static final PlanMesh INSTANCE = new PlanMesh();

	private static final RenderPipeline NEAREST = pipeline("plan_depth").withColorTargetState(new ColorTargetState(Optional.empty(), ColorTargetState.WRITE_NONE))
			.withDepthStencilState(new DepthStencilState(CompareOp.GREATER_THAN_OR_EQUAL, true)).build();
	private static final RenderPipeline SEEN = pipeline("plan").withColorTargetState(new ColorTargetState(BlendFunction.TRANSLUCENT_PREMULTIPLIED_ALPHA))
			.withDepthStencilState(new DepthStencilState(CompareOp.EQUAL, false)).build();
	private static final int STRIDE = DefaultVertexFormat.POSITION_TEX_COLOR.getVertexSize();
	private static final Matrix4f NO_TEXTURE_MATRIX = new Matrix4f();
	/** Over the tint: as {@link Hologram.Tone#ASKED}, and none on the red of a frame. */
	private static final Vector4f GLOW = new Vector4f(0.10f, 0.28f, 0.5f, 0.35f);
	private static final int TINT = 0xA08CD2FF;
	private static final int FRAME = 0xE0FF4030;
	/** Machines reach out of their chunk. */
	private static final int ROOM = 16;
	/** Faces of a chunk from which on the shapes for afar are taken: a hundred large machines. */
	private static final int MANY = 200_000;
	/** Of a frame, how wide its bars are and how far it stands off, in blocks. */
	private static final float BAR = 0.09f;
	private static final float OFF = 0.05f;

	/** Something to draw. Its shapes may still be in the making. {@code shape} is null for a frame, which is then so high. Places are in 1/256 tile, sizes in tiles. */
	public record Piece(@Nullable CompletableFuture<Hologram> shape, @Nullable CompletableFuture<Hologram> simple, int x, int z, int dir, int w, int d, float top) {
	}

	/** Where a plain spot lies in the picture of all blocks. */
	public record Plain(float u, float v) {
	}

	private static final class Mesh {
		final int x;
		final int z;
		@Nullable GpuBuffer buffer;
		int faces;

		Mesh(int cx, int cz) {
			this.x = cx * Scale.CHUNK;
			this.z = cz * Scale.CHUNK;
		}

		void close() {
			if (this.buffer != null) {
				this.buffer.close();
				this.buffer = null;
			}

			this.faces = 0;
		}
	}

	private final Map<Long, Mesh> meshes = new HashMap<>();
	private int y;
	private @Nullable Models shown;
	private int drawn;
	private long nanos;

	private PlanMesh() {
	}

	private static RenderPipeline.Builder pipeline(String name) {
		return RenderPipeline.builder(RenderPipelines.MATRICES_FOG_SNIPPET)
				.withLocation(Throughput.id("pipeline/" + name))
				.withVertexShader(Throughput.id("core/plan"))
				.withFragmentShader(Throughput.id("core/plan"))
				.withBindGroupLayout(BindGroupLayouts.SAMPLER0)
				.withVertexBinding(0, DefaultVertexFormat.POSITION_TEX_COLOR)
				.withPrimitiveTopology(PrimitiveTopology.QUADS);
	}

	private static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	/** The shapes of a kind of machine, near and far. */
	public static Piece piece(Protos.EntityProto p, ChunkData.Entity e) {
		return new Piece(Hologram.of(p), Hologram.simple(p), e.x(), e.z(), e.dir(), e.width(p), e.depth(p), 0);
	}

	/** A frame round something that stands. */
	public static Piece frame(Protos.EntityProto p, ChunkData.Entity e, float top) {
		return new Piece(null, null, e.x(), e.z(), 0, e.width(p), e.depth(p), top);
	}

	/** Pictures were loaded anew and lie elsewhere now. */
	public boolean outdated() {
		return this.shown != null && this.shown != Models.current();
	}

	public static Plain plain() {
		INSTANCE.shown = Models.current();
		var s = INSTANCE.shown.plain();
		return new Plain((s.getU0() + s.getU1()) / 2, (s.getV0() + s.getV1()) / 2);
	}

	/** All corners of a chunk, or null if there is nothing. Not on the render thread, as it waits for the shapes. */
	public static @Nullable ByteBuffer write(int cx, int cz, List<Piece> pieces, Plain plain) {
		long all = 0;

		for (Piece p : pieces) {
			all += p.shape == null ? 0 : p.shape.join().faces();
		}

		boolean simple = all > MANY;
		int faces = 0;

		for (Piece p : pieces) {
			faces += p.shape == null ? 12 * 6 : (simple ? p.simple : p.shape).join().faces();
		}

		if (faces == 0) {
			return null;
		}

		ByteBuffer out = ByteBuffer.allocateDirect(faces * 4 * STRIDE).order(ByteOrder.nativeOrder());

		for (Piece p : pieces) {
			float x = (float) (p.x * Scale.FX - cx * Scale.CHUNK);
			float z = (float) (p.z * Scale.FX - cz * Scale.CHUNK);

			if (p.shape != null) {
				(simple ? p.simple : p.shape).join().write(out, x, 0.01f, z, p.dir, TINT);
			} else {
				frame(out, plain, x, z, Scale.block(p.w) / 2f + OFF, Scale.block(p.d) / 2f + OFF, p.top + OFF);
			}
		}

		return out.flip();
	}

	/** Twelve bars along the edges of a box. */
	private static void frame(ByteBuffer out, Plain plain, float x, float z, float w, float d, float top) {
		for (int i = 0; i < 4; i++) {
			float sx = (i & 1) * 2 - 1;
			float sz = (i >> 1) * 2 - 1;
			float up = (i & 1) == 0 ? 0 : top;
			box(out, plain, x + sx * w, top / 2, z + sz * d, BAR / 2, top / 2 + BAR / 2, BAR / 2);
			box(out, plain, x, up, z + sz * d, w + BAR / 2, BAR / 2, BAR / 2);
			box(out, plain, x + sz * w, up, z, BAR / 2, BAR / 2, d + BAR / 2);
		}
	}

	/** Corners of a box by their bits, 1 for east, 2 for up, 4 for south: anticlockwise from outside. */
	private static final int[][] SIDES = {{2, 3, 1, 0}, {5, 7, 6, 4}, {1, 5, 4, 0}, {6, 7, 3, 2}, {4, 6, 2, 0}, {3, 7, 5, 1}};

	private static void box(ByteBuffer out, Plain plain, float x, float y, float z, float w, float h, float d) {
		for (int[] side : SIDES) {
			for (int c : side) {
				corner(out, x + ((c & 1) == 0 ? -w : w), y + ((c & 2) == 0 ? -h : h), z + ((c & 4) == 0 ? -d : d), plain.u, plain.v, FRAME);
			}
		}
	}

	static void corner(ByteBuffer out, float x, float y, float z, float u, float v, int argb) {
		out.putFloat(x).putFloat(y).putFloat(z).putFloat(u).putFloat(v);
		out.put((byte) (argb >> 16)).put((byte) (argb >> 8)).put((byte) argb).put((byte) (argb >>> 24));
	}

	/** What a sim chunk has from now on; {@code y} is the lowest block of the machines there. */
	public void put(int cx, int cz, int y, @Nullable ByteBuffer corners) {
		this.y = y;

		if (corners == null) {
			drop(cx, cz);
			return;
		}

		Mesh m = this.meshes.computeIfAbsent(key(cx, cz), k -> new Mesh(cx, cz));
		m.close();
		m.faces = corners.remaining() / (4 * STRIDE);
		m.buffer = RenderSystem.getDevice().createBuffer(() -> "Throughput plans", GpuBuffer.USAGE_VERTEX, corners);
	}

	public void drop(int cx, int cz) {
		Mesh m = this.meshes.remove(key(cx, cz));

		if (m != null) {
			m.close();
		}
	}

	public void clear() {
		this.meshes.values().forEach(Mesh::close);
		this.meshes.clear();
		this.shown = null;
	}

	/** Faces handed to the graphics chip for the last frame. */
	public int drawn() {
		return this.drawn;
	}

	/** What the last frame cost the processor. */
	public double millis() {
		return this.nanos / 1e6;
	}

	/** Over the finished world, with its depth. */
	public void draw(CameraRenderState camera) {
		this.drawn = 0;
		this.nanos = 0;

		if (this.meshes.isEmpty()) {
			return;
		}

		long start = System.nanoTime();
		Vec3 eye = camera.pos;
		List<Mesh> near = new ArrayList<>();

		for (Mesh m : this.meshes.values()) {
			if (m.buffer != null && camera.cullFrustum.isVisible(new AABB(m.x - ROOM, this.y - 1, m.z - ROOM, m.x + Scale.CHUNK + ROOM, this.y + 24, m.z + Scale.CHUNK + ROOM))) {
				near.add(m);
				this.drawn += m.faces;
			}
		}

		if (!near.isEmpty()) {
			draw(camera.viewRotationMatrix, eye, near);
		}

		this.nanos = System.nanoTime() - start;
	}

	private void draw(Matrix4f view, Vec3 eye, List<Mesh> near) {
		RenderTarget target = Minecraft.getInstance().gameRenderer.mainRenderTarget();
		List<PreparedRenderType.Texture> textures = Sheets.cutoutBlockItemSheet().prepare().textures();
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		int most = 0;

		for (Mesh m : near) {
			most = Math.max(most, m.faces * 6);
		}

		// Grows a shared buffer, which must not happen inside a render pass.
		GpuBuffer order = indices.getBuffer(most);

		try (RenderPass pass = RenderSystem.getDevice().createCommandEncoder().createRenderPass(() -> "Throughput plans", RenderPassLayouts.COLOR_DEPTH,
				target.getColorTextureView(), target.getDepthTextureView())) {
			for (RenderPipeline p : new RenderPipeline[] {NEAREST, SEEN}) {
				pass.setPipeline(RenderSystem.getCompiledPipeline(p, pass.activeSubpass()));
				RenderSystem.bindDefaultUniforms(pass);
				textures.stream().filter(t -> t.name().equals("Sampler0")).forEach(t -> pass.setUniform(t.name(), t.textureView(), t.sampler()));
				pass.setIndexBuffer(order, indices.type());

				for (Mesh m : near) {
					pass.setUniform("DynamicTransforms", RenderSystem.getDynamicUniforms().writeTransform(view, GLOW,
							new Vector3f((float) (m.x - eye.x), (float) (this.y - eye.y), (float) (m.z - eye.z)), NO_TEXTURE_MATRIX));
					pass.setVertexBuffer(0, m.buffer.slice());
					pass.drawIndexed(m.faces * 6, 1, 0, 0, 0);
				}
			}
		}
	}
}
