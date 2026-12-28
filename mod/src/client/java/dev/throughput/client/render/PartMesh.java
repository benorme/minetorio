package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import java.util.List;
import org.jspecify.annotations.Nullable;

/** Quads that move as one, in blocks in their model's own space, ready for the GPU. {@link Instances} keeps and draws them. */
final class PartMesh {
	static final VertexFormat FORMAT = VertexFormat.builder(0)
			.addAttribute("Position", GpuFormat.RGB32_FLOAT)
			.addAttribute("Color", GpuFormat.RGBA8_UNORM)
			.addAttribute("UV0", GpuFormat.RG32_FLOAT)
			.addAttribute("Normal", GpuFormat.RGBA8_SNORM)
			.addAttribute("Strip", GpuFormat.RGBA32_FLOAT)
			.build();
	/** Ints to a vertex. */
	static final int STRIDE = FORMAT.getVertexSize() / 4;

	final int[] data;
	final int vertices;
	/** Of the smallest ball around its middle, in blocks. */
	final float radius;
	/** Where the shared buffer has it, or -1. */
	int first = -1;
	/** For whoever is adding up a layer: instances so far, and where the next goes. */
	int counted;
	int next;

	private PartMesh(int[] data, float radius) {
		this.data = data;
		this.vertices = data.length / STRIDE;
		this.radius = radius;
	}

	/** {@code blink} in seconds. */
	static PartMesh of(List<BakedTpModel.BakedQuad> quads, float blink) {
		int[] out = new int[quads.size() * 4 * STRIDE];
		float[] lo = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE};
		float[] hi = {-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};
		int n = 0;

		for (BakedTpModel.BakedQuad q : quads) {
			TpModel.@Nullable Strip s = q.strip();
			int normal = q.face().getStepX() * 127 & 0xFF | (q.face().getStepY() * 127 & 0xFF) << 8 | (q.face().getStepZ() * 127 & 0xFF) << 16
					| (q.glow() ? 127 << 24 : 0);

			for (int k = 0; k < 4; k++) {
				for (int i = 0; i < 3; i++) {
					float v = q.pos()[k * 3 + i];
					lo[i] = Math.min(lo[i], v);
					hi[i] = Math.max(hi[i], v);
					out[n++] = Float.floatToRawIntBits(v);
				}

				int argb = q.color(k, 1);
				out[n++] = argb & 0xFF00FF00 | argb >> 16 & 0xFF | (argb & 0xFF) << 16;
				out[n++] = Float.floatToRawIntBits(q.uv()[k * 2]);
				out[n++] = Float.floatToRawIntBits(q.uv()[k * 2 + 1]);
				out[n++] = normal;
				out[n++] = Float.floatToRawIntBits(s == null ? 0 : s.frame());
				out[n++] = Float.floatToRawIntBits(s == null ? 0 : s.frames());
				out[n++] = Float.floatToRawIntBits(s == null ? 0 : s.rate());
				out[n++] = Float.floatToRawIntBits(blink * 60);
			}
		}

		float across = quads.isEmpty() ? 0 : (float) Math.sqrt((hi[0] - lo[0]) * (hi[0] - lo[0]) + (hi[1] - lo[1]) * (hi[1] - lo[1]) + (hi[2] - lo[2]) * (hi[2] - lo[2]));
		return new PartMesh(out, across / 2);
	}
}
