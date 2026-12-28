package dev.throughput.client.render;

import dev.throughput.world.ModelBox;
import java.util.List;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * How much of its light a spot on a model keeps, by how full the space in front
 * of it is. The same measure as the art's own previews, so that a model looks in
 * the game as it did when it was approved: cells of one unit, summed so that any
 * region is eight look-ups; what lies below the ground counts as full.
 */
final class Darkness {
	/** How far things are felt, in units, and how dark a spot fully shut in would be. */
	private static final int REACH = 4;
	private static final float DEPTH = 0.6f;

	/** A box, and where it stands. */
	record Placed(ModelBox box, @Nullable Matrix4f at) {
	}

	/** Brightness over one face, sampled at the middles of {@code w} by {@code h} fields. */
	record Field(int w, int h, float[] light) {
		/** {@code s, t}: 0 to 1 across and down. */
		float at(float s, float t) {
			float x = Math.clamp(s * this.w - 0.5f, 0, this.w - 1);
			float y = Math.clamp(t * this.h - 0.5f, 0, this.h - 1);
			int x0 = (int) x;
			int y0 = (int) y;
			int x1 = Math.min(x0 + 1, this.w - 1);
			int y1 = Math.min(y0 + 1, this.h - 1);
			float a = this.light[y0 * this.w + x0] + (this.light[y0 * this.w + x1] - this.light[y0 * this.w + x0]) * (x - x0);
			float b = this.light[y1 * this.w + x0] + (this.light[y1 * this.w + x1] - this.light[y1 * this.w + x0]) * (x - x0);
			return a + (b - a) * (y - y0);
		}
	}

	private final int[] o = new int[3];
	private final int[] n = new int[3];
	private final int sx;
	private final int sy;
	/** Filled cells between the origin and a corner. */
	private final int[] sum;

	/** Null for nothing at all. */
	static @Nullable Darkness of(List<Placed> boxes) {
		return boxes.isEmpty() ? null : new Darkness(boxes);
	}

	private Darkness(List<Placed> boxes) {
		int[][] spans = new int[boxes.size()][];
		java.util.Arrays.fill(this.o, Integer.MAX_VALUE);
		int[] end = {Integer.MIN_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE};

		for (int i = 0; i < spans.length; i++) {
			float[] b = boxes.get(i).box.bounds(boxes.get(i).at);
			spans[i] = new int[6];

			for (int k = 0; k < 6; k++) {
				// The slack keeps a rounding error from filling one row more.
				spans[i][k] = (int) Math.ceil(b[k] - 0.5f - 1e-3f);
			}

			for (int k = 0; k < 3; k++) {
				this.o[k] = Math.min(this.o[k], spans[i][k]);
				end[k] = Math.max(end[k], spans[i][k + 3]);
			}
		}

		this.o[1] = Math.max(this.o[1], 0);

		for (int k = 0; k < 3; k++) {
			this.n[k] = Math.max(end[k] - this.o[k], 1);
		}

		boolean[] full = new boolean[this.n[0] * this.n[1] * this.n[2]];

		for (int i = 0; i < spans.length; i++) {
			fill(full, spans[i], boxes.get(i));
		}

		this.sx = this.n[0] + 1;
		this.sy = this.sx * (this.n[1] + 1);
		this.sum = new int[this.sy * (this.n[2] + 1)];

		for (int z = 0; z < this.n[2]; z++) {
			for (int y = 0; y < this.n[1]; y++) {
				int row = 0;

				for (int x = 0; x < this.n[0]; x++) {
					row += full[(z * this.n[1] + y) * this.n[0] + x] ? 1 : 0;
					int at = (z + 1) * this.sy + (y + 1) * this.sx + x + 1;
					this.sum[at] = row + this.sum[at - this.sx] + this.sum[at - this.sy] - this.sum[at - this.sx - this.sy];
				}
			}
		}
	}

	private void fill(boolean[] full, int[] span, Placed p) {
		int x0 = Math.max(span[0] - this.o[0], 0);
		int y0 = Math.max(span[1] - this.o[1], 0);
		int z0 = Math.max(span[2] - this.o[2], 0);
		Matrix4f back = p.at == null || upright(p.at) ? null : new Matrix4f(p.at).invert();
		Vector3f v = new Vector3f();

		for (int z = z0; z < span[5] - this.o[2]; z++) {
			for (int y = y0; y < span[4] - this.o[1]; y++) {
				for (int x = x0; x < span[3] - this.o[0]; x++) {
					// Half a unit of slack, or thin turned plates would fall between the cells.
					if (back == null || p.box.holds(back.transformPosition(x + this.o[0] + 0.5f, y + this.o[1] + 0.5f, z + this.o[2] + 0.5f, v), 0.5f)) {
						full[(z * this.n[1] + y) * this.n[0] + x] = true;
					}
				}
			}
		}
	}

	private static boolean upright(Matrix4f m) {
		for (int i = 0; i < 3; i++) {
			int axes = 0;

			for (int j = 0; j < 3; j++) {
				axes += Math.abs(m.get(j, i)) > 1e-4f ? 1 : 0;
			}

			if (axes > 1) {
				return false;
			}
		}

		return true;
	}

	private int filled(int ax, int ay, int az, int bx, int by, int bz) {
		int under = Math.max(0, Math.min(by, 0) - ay) * (bx - ax) * (bz - az);
		int x0 = Math.clamp(ax - this.o[0], 0, this.n[0]);
		int y0 = Math.clamp(ay - this.o[1], 0, this.n[1]);
		int z0 = Math.clamp(az - this.o[2], 0, this.n[2]);
		int x1 = Math.clamp(bx - this.o[0], 0, this.n[0]);
		int y1 = Math.clamp(by - this.o[1], 0, this.n[1]);
		int z1 = Math.clamp(bz - this.o[2], 0, this.n[2]);

		if (x1 <= x0 || y1 <= y0 || z1 <= z0) {
			return under;
		}

		int p = z0 * this.sy + y0 * this.sx;
		int q = z0 * this.sy + y1 * this.sx;
		int r = z1 * this.sy + y0 * this.sx;
		int t = z1 * this.sy + y1 * this.sx;
		int[] s = this.sum;
		return under + s[t + x1] - s[t + x0] - s[r + x1] + s[r + x0] - s[q + x1] + s[q + x0] + s[p + x1] - s[p + x0];
	}

	/** Over a face with corners as {@link TpModel.Quad} has them; null where nothing is near. */
	@Nullable Field over(float[] pos) {
		Vector3f p = new Vector3f(pos[0], pos[1], pos[2]);
		Vector3f u = new Vector3f(pos[9], pos[10], pos[11]).sub(p);
		Vector3f v = new Vector3f(pos[3], pos[4], pos[5]).sub(p);
		float lu = u.length();
		float lv = v.length();
		int w = Math.max(1, (int) Math.rint(lu / 2));
		int h = Math.max(1, (int) Math.rint(lv / 2));
		Vector3f normal = new Vector3f(v).cross(u).normalize();
		int axis = Math.abs(normal.x) >= Math.abs(normal.y) && Math.abs(normal.x) >= Math.abs(normal.z) ? 0 : Math.abs(normal.y) >= Math.abs(normal.z) ? 1 : 2;
		boolean flat = Math.abs(normal.get(axis)) > 0.999f;
		float[] out = new float[w * h];
		float least = 1;
		int[] lo = new int[3];
		int[] hi = new int[3];

		for (int j = 0; j < h; j++) {
			for (int i = 0; i < w; i++) {
				float a = (i + 0.5f) / w;
				float b = (j + 0.5f) / h;
				float f = 0;

				if (flat) {
					for (int k = 0; k < 3; k++) {
						int c = (int) Math.rint(p.get(k) + a * u.get(k) + b * v.get(k));
						lo[k] = c - REACH;
						hi[k] = c + REACH;
					}

					float c = p.get(axis) + a * u.get(axis) + b * v.get(axis);

					if (normal.get(axis) > 0) {
						lo[axis] = (int) Math.ceil(c - 0.01f);
						hi[axis] = lo[axis] + REACH;
					} else {
						hi[axis] = (int) Math.floor(c + 0.01f);
						lo[axis] = hi[axis] - REACH;
					}

					f = filled(lo[0], lo[1], lo[2], hi[0], hi[1], hi[2]) / (float) (REACH * 4 * REACH * REACH);
				} else {
					// A turned face: a few points off its surface.
					for (int d = 0; d < 8; d++) {
						float off = d < 4 ? 1.5f : 3.2f;
						float su = (d & 3) == 0 ? off / lu : (d & 3) == 1 ? -off / lu : 0;
						float sv = (d & 3) == 2 ? off / lv : (d & 3) == 3 ? -off / lv : 0;

						for (int k = 0; k < 3; k++) {
							lo[k] = (int) Math.floor(p.get(k) + (a + su) * u.get(k) + (b + sv) * v.get(k) + normal.get(k) * off);
						}

						f += filled(lo[0], lo[1], lo[2], lo[0] + 1, lo[1] + 1, lo[2] + 1) / 8f;
					}
				}

				out[j * w + i] = 1 - DEPTH * f;
				least = Math.min(least, out[j * w + i]);
			}
		}

		return least < 252 / 255f ? new Field(w, h, out) : null;
	}
}
