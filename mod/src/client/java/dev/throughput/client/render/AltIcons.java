package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.BlendFunction;
import com.mojang.renderpearl.api.pipeline.ColorTargetState;
import com.mojang.renderpearl.api.pipeline.CompareOp;
import com.mojang.renderpearl.api.pipeline.DepthStencilState;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import com.mojang.renderpearl.api.textures.AddressMode;
import com.mojang.renderpearl.api.textures.FilterMode;
import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.world.Scale;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.BindGroupLayouts;
import net.minecraft.client.renderer.RenderPassLayouts;
import net.minecraft.client.renderer.pipeline.RenderPipelines;
import net.minecraft.client.renderer.state.level.CameraRenderState;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.renderer.texture.TextureHandle;
import net.minecraft.data.AtlasIds;
import net.minecraft.resources.Identifier;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.joml.Vector4f;
import org.jspecify.annotations.Nullable;

/**
 * Draws what machines are set to over the finished picture: one buffer and one
 * draw for each sim chunk, written only when something in it is different. The
 * graphics chip turns and sizes them; a frame costs the draws and, for each
 * carriage, a copy to where it is drawn. Render thread.
 */
public final class AltIcons {
	public static final AltIcons INSTANCE = new AltIcons();

	private static final VertexFormat CORNER = VertexFormat.builder(0).addAttribute("Corner", GpuFormat.RG32_FLOAT).build();
	private static final VertexFormat MARK = VertexFormat.builder(1)
			.addAttribute("Anchor", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Place", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Picture", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Form", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Tint", GpuFormat.RGBA8_UNORM)
			.build();
	/** Bytes to a mark, and ints. */
	private static final int STRIDE = MARK.getVertexSize();
	private static final int INTS = STRIDE / 4;
	/** Nearer is greater. Of two on one machine the later lies on top. */
	private static final RenderPipeline PIPELINE = RenderPipeline.builder(RenderPipelines.MATRICES_FOG_SNIPPET)
			.withLocation(Throughput.id("pipeline/marks"))
			.withVertexShader(Throughput.id("core/marks"))
			.withFragmentShader(Throughput.id("core/marks"))
			.withBindGroupLayout(BindGroupLayouts.SAMPLER0)
			.withBindGroupLayout(BindGroupLayouts.SAMPLER1)
			.withVertexBinding(0, CORNER)
			.withVertexBinding(1, MARK)
			.withPrimitiveTopology(PrimitiveTopology.QUADS)
			.withColorTargetState(new ColorTargetState(BlendFunction.TRANSLUCENT))
			.withDepthStencilState(new DepthStencilState(CompareOp.GREATER_THAN_OR_EQUAL, true))
			.build();
	private static final Identifier FONT = Identifier.withDefaultNamespace("textures/font/ascii.png");
	private static final Matrix4f NO_TEXTURE_MATRIX = new Matrix4f();
	private static final Vector4f WHITE = new Vector4f(1, 1, 1, 1);
	private static final int BLOCKS = Scale.block(Layout.CHUNK);
	/** The game's chunks under one of the sim's. */
	private static final int CELLS = Scale.GAME_CHUNKS * Scale.GAME_CHUNKS;
	/** Machines reach out of their chunk, and icons out of them. */
	private static final int ROOM = 16;

	/** The marks of one chunk, those of one cell after those of another. */
	private static final class Mesh {
		final int cx;
		final int cz;
		final int x;
		final int z;
		final int[] ends = new int[CELLS];
		@Nullable GpuBuffer buffer;
		int count;

		Mesh(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
			this.x = cx * BLOCKS;
			this.z = cz * BLOCKS;
		}

		void close() {
			if (this.buffer != null) {
				this.buffer.close();
				this.buffer = null;
			}

			this.count = 0;
		}
	}

	private final Map<Long, Mesh> meshes = new HashMap<>();
	private final AltMarks writer = new AltMarks();
	private int y;
	private @Nullable TextureAtlasSprite atlas;
	/** Where the carriages drawn in this frame are, by id, and what is on each of those there are. */
	private final Map<Integer, Vec3> carriages = new LinkedHashMap<>();
	private Map<Integer, int[]> loads = Map.of();
	private boolean shown;
	private int[] seen = {};
	private final Instances.Upload moving = new Instances.Upload("Throughput marks on trains");
	private @Nullable GpuBuffer corners;
	private int drawn;
	private long nanos;

	private AltIcons() {
	}

	private static TextureAtlas items() {
		return Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(AtlasIds.ITEMS);
	}

	private static long key(int cx, int cz) {
		return (long) cx << 32 | cz & 0xFFFFFFFFL;
	}

	/** Pictures were loaded anew and lie elsewhere now. */
	public boolean outdated() {
		return this.atlas != null && this.atlas != items().missingSprite();
	}

	/** What a sim chunk shows from now on. */
	public void put(ThroughputClient.View view, int cx, int cz, Marks marks) {
		begin(view);
		Mesh m = this.meshes.computeIfAbsent(key(cx, cz), k -> new Mesh(cx, cz));
		m.close();
		this.writer.begin(view.sim().protos(), m.x, m.z);

		for (int cell = 0; cell < CELLS; cell++) {
			for (Marks.Entity e : marks.entities()) {
				if (cell(e, cx, cz) == cell) {
					this.writer.entity(e);
				}
			}

			m.ends[cell] = this.writer.count();
		}

		m.count = this.writer.count();

		if (m.count > 0) {
			ByteBuffer b = ByteBuffer.allocateDirect(m.count * STRIDE).order(ByteOrder.nativeOrder());
			b.asIntBuffer().put(this.writer.ints(), 0, m.count * INTS);
			m.buffer = RenderSystem.getDevice().createBuffer(() -> "Throughput marks", GpuBuffer.USAGE_VERTEX, b);
		}
	}

	/** Where the middle of a machine is; one whose middle is beyond the chunk counts to the edge. */
	private static int cell(Marks.Entity e, int cx, int cz) {
		return DynamicRenderer.cell(Math.clamp(e.x() >> 8, cx * Layout.CHUNK, (cx + 1) * Layout.CHUNK - 1), Math.clamp(e.z() >> 8, cz * Layout.CHUNK, (cz + 1) * Layout.CHUNK - 1));
	}

	private void begin(ThroughputClient.View view) {
		this.shown = true;
		this.y = view.y();
		this.atlas = items().missingSprite();
	}

	/** What carriages show from now on, wherever they go. */
	public void trains(ThroughputClient.View view, Marks marks) {
		begin(view);
		Map<Integer, int[]> all = new HashMap<>();

		for (Marks.Entity e : marks.entities()) {
			// It is given its place when it is drawn.
			this.writer.begin(view.sim().protos(), Scale.blocks(e.x() / 256.0), Scale.blocks(e.z() / 256.0));
			this.writer.entity(e);
			all.put(e.id(), java.util.Arrays.copyOf(this.writer.ints(), this.writer.count() * INTS));
		}

		this.loads = all;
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
		this.loads = Map.of();
		this.carriages.clear();
		this.seen = new int[0];
		this.moving.close();
		this.shown = false;
		this.atlas = null;
		this.drawn = 0;
		this.nanos = 0;
	}

	/** Told by whoever draws a carriage, with the middle of its foot. */
	void carriage(int entity, double x, double y, double z) {
		if (this.shown) {
			this.carriages.put(entity, new Vec3(x, y, z));
		}
	}

	/** Ids of the carriages drawn last. */
	public int[] carriages() {
		return this.seen;
	}

	/** Pictures handed to the graphics chip for the last frame. */
	public int drawn() {
		return this.drawn;
	}

	/** What the last frame cost the processor. */
	public double millis() {
		return this.nanos / 1e6;
	}

	/** Over the finished world, with its depth. */
	public void draw(CameraRenderState camera) {
		if (!this.shown) {
			return;
		}

		long start = System.nanoTime();
		Vec3 eye = camera.pos;
		int trains = this.trains(eye);
		List<Mesh> near = new ArrayList<>();

		for (Mesh m : this.meshes.values()) {
			if (m.count > 0 && DynamicRenderer.INSTANCE.built(m.cx, m.cz) != 0 && camera.cullFrustum.isVisible(new AABB(m.x - ROOM, this.y - 1, m.z - ROOM, m.x + BLOCKS + ROOM, this.y + 24, m.z + BLOCKS + ROOM))) {
				near.add(m);
			}
		}

		this.drawn = trains;

		if (trains > 0 || !near.isEmpty()) {
			// Far ones first, so that a near spot darkens them.
			near.sort(Comparator.comparingDouble(m -> -Math.hypot(m.x + BLOCKS / 2.0 - eye.x, m.z + BLOCKS / 2.0 - eye.z)));
			draw(camera.viewRotationMatrix, eye, near, trains);
		}

		this.nanos = System.nanoTime() - start;
	}

	/** Puts the marks of the carriages of this frame where those are. */
	private int trains(Vec3 eye) {
		this.seen = this.carriages.keySet().stream().mapToInt(i -> i).limit(256).toArray();
		int n = 0;

		for (int id : this.seen) {
			n += this.loads.getOrDefault(id, new int[0]).length;
		}

		if (n > 0) {
			java.nio.IntBuffer to = this.moving.room(n);
			int at = 0;

			for (int id : this.seen) {
				int[] from = this.loads.getOrDefault(id, new int[0]);
				Vec3 p = this.carriages.get(id);
				to.put(at, from, 0, from.length);

				for (int i = 0; i < from.length; i += INTS) {
					to.put(at + i, Instances.Upload.moved(from[i], (float) (p.x - eye.x)));
					to.put(at + i + 1, Instances.Upload.moved(from[i + 1], (float) (p.y - eye.y)));
					to.put(at + i + 2, Instances.Upload.moved(from[i + 2], (float) (p.z - eye.z)));
				}

				at += from.length;
			}

			this.moving.send(n);
		}

		this.carriages.clear();
		return n / INTS;
	}

	private void draw(Matrix4f view, Vec3 eye, List<Mesh> near, int trains) {
		Minecraft mc = Minecraft.getInstance();
		RenderTarget target = mc.gameRenderer.mainRenderTarget();
		TextureHandle font = mc.getTextureManager().getTexture(FONT);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		GpuBuffer quad = indices.getBuffer(6);

		if (this.corners == null) {
			ByteBuffer b = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder());
			b.asFloatBuffer().put(new float[] {0, 0, 1, 0, 1, 1, 0, 1});
			this.corners = RenderSystem.getDevice().createBuffer(() -> "Throughput marks' corners", GpuBuffer.USAGE_VERTEX, b);
		}

		try (RenderPass pass = RenderSystem.getDevice().createCommandEncoder().createRenderPass(() -> "Throughput marks", RenderPassLayouts.COLOR_DEPTH,
				target.getColorTextureView(), target.getDepthTextureView())) {
			pass.setPipeline(RenderSystem.getCompiledPipeline(PIPELINE, pass.activeSubpass()));
			RenderSystem.bindDefaultUniforms(pass);
			pass.setUniform("Sampler0", items().getTexture().textureView(),
					RenderSystem.getSamplerCache().getSampler(AddressMode.CLAMP_TO_EDGE, AddressMode.CLAMP_TO_EDGE, FilterMode.LINEAR, FilterMode.NEAREST, true));
			pass.setUniform("Sampler1", font.textureView(), font.sampler());
			pass.setVertexBuffer(0, this.corners.slice());
			pass.setIndexBuffer(quad, indices.type());

			for (Mesh m : near) {
				at(pass, view, new Vector3f((float) (m.x - eye.x), (float) (this.y - eye.y), (float) (m.z - eye.z)));
				drawBuilt(pass, m, DynamicRenderer.INSTANCE.built(m.cx, m.cz));
			}

			if (trains > 0) {
				at(pass, view, new Vector3f());
				draw(pass, this.moving.slice(), trains);
			}
		}
	}

	/** Nothing hangs over land that is not there yet, or no longer. Cells next to each other go in one draw. */
	private void drawBuilt(RenderPass pass, Mesh m, int built) {
		int from = 0;

		for (int cell = 0; cell < CELLS; cell++) {
			boolean is = (built >> cell & 1) != 0;

			if (is && (cell == CELLS - 1 || (built >> cell + 1 & 1) == 0) && m.ends[cell] > from) {
				int n = m.ends[cell] - from;
				draw(pass, m.buffer.slice((long) from * STRIDE, (long) n * STRIDE), n);
				this.drawn += n;
			}

			from = is ? from : m.ends[cell];
		}
	}

	private static void at(RenderPass pass, Matrix4f view, Vector3f offset) {
		pass.setUniform("DynamicTransforms", RenderSystem.getDynamicUniforms().writeTransform(view, WHITE, offset, NO_TEXTURE_MATRIX));
	}

	private static void draw(RenderPass pass, com.mojang.renderpearl.api.buffers.GpuBufferSlice from, int count) {
		pass.setVertexBuffer(1, from);
		pass.drawIndexed(6, count, 0, 0, 0);
	}
}
