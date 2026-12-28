package dev.throughput.client.render;

import com.mojang.blaze3d.pipeline.RenderPipeline;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.pipeline.PrimitiveTopology;
import dev.throughput.Throughput;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;
import java.util.List;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * Draws what flies from who shoots to who is shot at: one record to a shot, written once. The record says
 * when it leaves and how long it takes, so the GPU moves it by the clock and hides it when it is over; a
 * shot that hits at once is there for a moment and grows thin. All of them are one draw. Render thread.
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
			.build();
	/** Ints to a shot. */
	static final int STRIDE = SHOT.getVertexSize() / 4;
	/** Light of what gives its own. */
	private static final int BRIGHT = 240 | 240 << 16;

	/** Apart, as it can be made in the running game only. */
	private static final class Drawn {
		static final RenderPipeline PIPELINE = Instances.pipeline("shot").withFragmentShader(Throughput.id("core/shot")).withCull(false)
				.withVertexBinding(0, CORNER).withVertexBinding(1, SHOT).build();
	}

	/**
	 * What a kind of shot looks like. In blocks: half as wide as it is; as long as a piece of it is, 0 for one that is there all the way at
	 * once; and how high above the straight line it flies, as a part of its way. {@code apart} are the ticks from piece to piece, 0 if it is
	 * a single one, or how far a flash strays. {@code ticks} is how long one that hits at once is there. {@code height} is where it hits.
	 */
	private record Look(float width, float length, float arc, float apart, int ticks, float height, boolean bright, int tint) {
	}

	/** By {@code Layout.LOOK_*}. The tints are ABGR, as the GPU reads them. */
	private static final Look[] LOOKS = {null,
			new Look(0.03f, 3, 0, 0, 3, 1, true, 0xFFB4E2FF),
			new Look(0.045f, 0, 0, 0, 12, 1, true, 0xFFFFF4EC),
			new Look(0.04f, 0, 0, 0.45f, 12, 1, true, 0xFFFFE8D8),
			new Look(0.13f, 0.5f, 0.14f, 1.2f, 20, 0.3f, false, 0xFF3C8A84),
			new Look(0.2f, 0.7f, 0.06f, 1, 20, 0.3f, true, 0xFF5AB4FF),
			new Look(0.2f, 1.1f, 0.22f, 0, 20, 0.2f, false, 0xFF3E4246),
			new Look(0.12f, 1.1f, 0.04f, 0, 20, 0.6f, false, 0xFF6E747A)};

	/** Those of one sim chunk, from its corner. */
	static final class Volley {
		int[] data = {};
		int count;

		/** Makes room for so many. */
		void begin(int most) {
			this.count = 0;

			if (this.data.length < most * STRIDE) {
				this.data = new int[most * STRIDE];
			}
		}

		/**
		 * One shot. It leaves at {@code x}, {@code y}, {@code z} at a time of the shaders' clock and is on its way for {@code ticks}, or hits at
		 * once if they are 0. Says nothing of what flies nowhere, as a bite.
		 */
		void add(int look, float x, float y, float z, float toX, float toZ, int leaves, int ticks, int light) {
			Look l = look < LOOKS.length ? LOOKS[look] : null;

			if (l == null) {
				return;
			}

			float way = (float) Math.hypot(toX - x, toZ - z);
			int at = this.count++ * STRIDE;
			float[] f = {x, y, z, leaves, toX, l.height, toZ, ticks > 0 ? ticks : l.ticks, l.width, l.length, l.arc * way, l.apart};

			for (int i = 0; i < f.length; i++) {
				this.data[at + i] = Float.floatToRawIntBits(f[i]);
			}

			this.data[at + 12] = l.bright ? BRIGHT : light;
			this.data[at + 13] = l.tint;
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
		IntBuffer to = this.upload.room(this.used + v.count * STRIDE);
		to.put(this.used, v.data, 0, v.count * STRIDE);

		for (int k = 0; k < v.count * STRIDE; k += STRIDE) {
			to.put(this.used + k, Instances.Upload.moved(v.data[k], x));
			to.put(this.used + k + 2, Instances.Upload.moved(v.data[k + 2], z));
			to.put(this.used + k + 4, Instances.Upload.moved(v.data[k + 4], x));
			to.put(this.used + k + 6, Instances.Upload.moved(v.data[k + 6], z));
		}

		this.used += v.count * STRIDE;
	}

	void finish() {
		this.count = this.used / STRIDE;

		if (this.count == 0) {
			return;
		}

		this.upload.send(this.used);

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
		if (this.count == 0 || this.corners == null) {
			return;
		}

		Instances.begin(pass, Drawn.PIPELINE, textures, modelView, offset, clock);
		RenderSystem.AutoStorageIndexBuffer indices = RenderSystem.getSequentialBuffer(PrimitiveTopology.QUADS);
		pass.setVertexBuffer(0, this.corners.slice());
		pass.setVertexBuffer(1, this.upload.slice());
		pass.setIndexBuffer(indices.getBuffer(PIECES * 6), indices.type());
		pass.drawIndexed(PIECES * 6, this.count, 0, 0, 0);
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
