package dev.throughput.client.screen;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.mixin.client.GuiGraphicsAccessor;
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.DoubleFunction;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.client.gui.render.TextureSetup;
import net.minecraft.client.renderer.state.gui.GuiElementRenderState;
import org.joml.Matrix3x2f;
import org.joml.Matrix3x2fc;
import org.jspecify.annotations.Nullable;

/**
 * Lines over time with their scale: the highest point lies just below the upper edge, and round numbers are the lines of the grid.
 * The lines are drawn in the pixels of the window and not in those of the menu: slanting pieces from point to point, soft at
 * their edges, equally thick at every scale of the menu. The shape is made anew when there is an answer or another size or scale;
 * between two answers it glides on with the time.
 */
final class Graph {
	/** Points the core keeps of a span; fewer come while it knows less. */
	private static final int POINTS = 300;
	/** Of the window's pixels, on an ordinary screen and on a dense one. */
	private static final float THICK = 1.75f;
	private static final float THICK_DENSE = 2.8f;
	/** Beyond this many times half its thickness a corner is cut off. */
	private static final float LONGEST_CORNER = 1.5f;
	/** What is left of the other lines while one is pointed at. */
	private static final float BEHIND = 0.3f;
	private static final int FIGURES = 0xFFB0B0B0;

	/** Above the lines there is room for the unit, and left of them for the figures of the grid; in the menu's pixels. */
	private static final int ABOVE = 9;
	private static final String WIDEST = "000k";

	/** How a scale is written: the unit once above it, and a figure to every line of the grid. */
	enum Unit {
		PER_MINUTE {
			@Override
			String name(double top) {
				return "per minute";
			}

			@Override
			String figure(double v, double top) {
				return v >= 1e9 ? plain(v / 1e9) + "G" : v >= 1e6 ? plain(v / 1e6) + "M" : v >= 1e3 ? plain(v / 1e3) + "k" : plain(v);
			}
		},
		WATT {
			@Override
			String name(double top) {
				return (top >= 1e12 ? "T" : top >= 1e9 ? "G" : top >= 1e6 ? "M" : top >= 1e3 ? "k" : "") + "W";
			}

			@Override
			String figure(double v, double top) {
				return plain(v / (top >= 1e12 ? 1e12 : top >= 1e9 ? 1e9 : top >= 1e6 ? 1e6 : top >= 1e3 ? 1e3 : 1));
			}
		};

		abstract String name(double top);

		abstract String figure(double v, double top);

		private static String plain(double v) {
			return new BigDecimal(v).round(new MathContext(3)).stripTrailingZeros().toPlainString();
		}
	}

	/** What the upper edge stands for. It follows the largest value, but does not move with every small change of it. */
	static final class Scale {
		/** A largest value that still reaches so high leaves the scale as it is. */
		private static final double ENOUGH = 0.85;
		private static final double GLIDE_MS = 250;
		private double from = 1;
		private double to = 1;
		private double began = Double.NEGATIVE_INFINITY;

		/**
		 * @param most the largest value now shown
		 * @param anew if something else is shown than before, and not the same a little later
		 */
		void aim(double most, boolean anew, double now) {
			double high = at(now);

			if (most <= 0) {
				return;
			}

			if (most >= high) {
				// At once: nothing may be cut off.
				this.from = this.to = most;
			} else if (anew || most > this.to || most < ENOUGH * this.to) {
				this.from = high;
				this.to = most;
				this.began = now;
			}
		}

		/** Without a glide: for what begins. */
		void start(double most) {
			this.from = this.to = most > 0 ? most : 1;
		}

		double at(double now) {
			double t = Math.clamp((now - this.began) / GLIDE_MS, 0, 1);
			return this.from + (this.to - this.from) * t * t * (3 - 2 * t);
		}
	}

	/** @param points what went on in each step, the newest last; the last may have been cut short */
	record Line(int color, String name, double[] points) {
	}

	private List<Line> lines = List.of();
	/** Ticks a point stands for, ticks the last one stands for, and ticks from edge to edge. */
	private double step = 1;
	private double last = 1;
	private double span = 1;
	private double tick;
	private final Scale scale = new Scale();
	/** The upper edge as last drawn, and the line that reaches highest. */
	private double top = 1;
	private String highest = "";
	private int answer;

	// The shape, and what it was made for.
	private Mesh[] meshes = {};
	private int madeFor = -1;
	private int madeWide;
	private int madeHigh;
	private float madeScale;
	private double madeTop;

	private final Clock clock = new Clock();

	private static double now() {
		return System.nanoTime() / 1e6;
	}

	private double shift;

	/** The time of the core between two answers. */
	private static final class Clock {
		private double told;
		private double toldAt;
		private double shown;
		private double shownAt;
		private double pace = 0.06;

		private void hear(double tick) {
			double at = now();

			if (tick > this.told && this.told > 0 && at - this.toldAt < 5000 && at > this.toldAt) {
				this.pace += (Math.min((tick - this.told) / (at - this.toldAt), 0.24) - this.pace) * 0.3;
			}

			this.told = tick;
			this.toldAt = at;
		}

		/** Glides to where the time should be, and never far beyond what is known. */
		private double tick() {
			double at = now();
			double due = this.told + Math.min(at - this.toldAt, 1500) * this.pace;
			double gone = Math.min(at - this.shownAt, 1000);
			this.shown += gone * this.pace;
			this.shown = Math.abs(due - this.shown) > 120 ? due : this.shown + (due - this.shown) * Math.min(1, gone / 300);
			this.shownAt = at;
			return this.shown;
		}
	}

	/**
	 * @param tick when the last point was cut off
	 * @param together so many points are taken together: of a few ticks alone one has none or many of a thing
	 */
	void set(double tick, double step, double last, double span, int together, List<Line> lines) {
		// All of the time grows with every answer.
		boolean begins = this.lines.isEmpty() || Math.abs(span / this.span - 1) > 0.5;
		this.tick = tick;
		this.step = step;
		this.last = last;
		this.span = span;
		this.lines = lines.stream().map(l -> new Line(l.color, l.name, mean(l.points, together))).toList();
		this.clock.hear(tick);
		this.answer++;
		double most = 0;
		String before = this.highest;
		this.highest = "";

		for (Line l : this.lines) {
			for (int i = 0; i < full(l.points); i++) {
				if (l.points[i] > most) {
					most = l.points[i];
					this.highest = l.name;
				}
			}
		}

		if (begins) {
			this.scale.start(most);
		} else {
			this.scale.aim(most, this.lines.stream().noneMatch(l -> l.name.equals(before)), now());
		}

		this.top = this.scale.at(now());
	}

	void clear() {
		if (!this.lines.isEmpty()) {
			this.lines = List.of();
			this.answer++;
		}
	}

	boolean isEmpty() {
		return this.lines.isEmpty();
	}

	/** For tests: the highest point there is, which may lie a little below the edge. */
	double most() {
		return this.lines.stream().flatMapToDouble(l -> Arrays.stream(l.points, 0, full(l.points))).max().orElse(0);
	}

	/** The value at the upper edge. */
	double top() {
		return this.top;
	}

	/** From one line of the grid to the next: the least 1, 2 or 5 with zeros of which no more than {@code most} fit; with three or more there is always one. */
	static double grid(double top, int most) {
		double least = top / most;
		double unit = Math.pow(10, Math.floor(Math.log10(least)));

		for (int k : new int[] {1, 2, 5}) {
			// A little less, for 0.3 / 3 is not quite 0.1.
			if (k * unit >= least * (1 - 1e-9)) {
				return k * unit;
			}
		}

		return 10 * unit;
	}

	/** What the figures of the grid need on the left, before the lines begin. */
	static int beside(GuiGraphicsExtractor g, Font font) {
		return smallWidth(g, font, WIDEST) + 4;
	}

	private static double[] mean(double[] v, int together) {
		if (together <= 1) {
			return v;
		}

		double[] out = new double[v.length];
		double sum = 0;

		for (int i = 0; i < v.length; i++) {
			sum += v[i] - (i >= together ? v[i - together] : 0);
			out[i] = Math.max(0, sum / Math.min(i + 1, together));
		}

		return out;
	}

	/** A point still under way swings too much to be shown. */
	private int full(double[] points) {
		return this.last < this.step && points.length > 1 ? points.length - 1 : points.length;
	}

	/** Ticks from the middle of point {@code i} to the answer. */
	private double age(double[] points, int i) {
		int n = full(points);
		return (n - 1 - i) * this.step + this.step / 2 + (n < points.length ? this.last : 0);
	}

	// ---- drawing ----

	/**
	 * With the scale, in a room given in the menu's pixels.
	 *
	 * @param front the line that is pointed at, or -1
	 */
	void draw(GuiGraphicsExtractor g, Font font, int left, int above, int wide, int high, Unit unit, int grid, int front) {
		int x = left + beside(g, font);
		int y = above + ABOVE;
		int w = wide - beside(g, font);
		int h = high - ABOVE;
		Minecraft mc = Minecraft.getInstance();
		float scale = Math.max(0.5f, g.pose().m00() * mc.getWindow().getGuiScale());

		this.top = this.scale.at(now());

		if (this.madeFor != this.answer || this.madeTop != this.top || this.madeWide != w || this.madeHigh != h || this.madeScale != scale) {
			float thick = mc.getWindow().getPixelDensity() > 1.5f ? THICK_DENSE : THICK;
			this.meshes = this.lines.stream().map(l -> shape(l, w * scale, h * scale, thick)).toArray(Mesh[]::new);
			this.madeFor = this.answer;
			this.madeWide = w;
			this.madeHigh = h;
			this.madeScale = scale;
			this.madeTop = this.top;
		}

		this.shift = this.clock.tick() - this.tick;
		double mouse = mouse(g) - x;
		boolean over = mouse >= 0 && mouse < w && mouseY(g) >= y && mouseY(g) < y + h && !this.lines.isEmpty();
		int count = this.lines.size();
		int[] colors = new int[count];

		for (int i = 0; i < count; i++) {
			colors[i] = this.lines.get(i).color;
		}

		float[] across = {0};

		if (this.highest.isEmpty() || isEmpty()) {
			across = new float[] {0, h * scale / 4, h * scale / 2, h * scale * 3 / 4};
		} else {
			double step = grid(this.top, Math.clamp(h / 16, 3, 5));
			across = new float[(int) (this.top / step * (1 + 1e-9))];

			for (int i = 0; i < across.length; i++) {
				across[i] = high((i + 1) * step, h * scale, mc.getWindow().getPixelDensity() > 1.5f ? THICK_DENSE : THICK);
				String s = unit.figure((i + 1) * step, this.top);
				small(g, font, s, x - 2 - smallWidth(g, font, s), y + Math.round(across[i] / scale) - 3, FIGURES, false);
			}

			small(g, font, unit.name(this.top), x + 2, above + 2, FIGURES, false);
		}

		ScreenRectangle area = new ScreenRectangle(x, y, w, h).transformAxisAligned(g.pose());
		Matrix3x2f pose = new Matrix3x2f(g.pose()).translate(x, y).scale(1 / scale);
		((GuiGraphicsAccessor) g).throughput$state().addGuiElement(new Shape(pose, area, this.meshes, colors, front, w * scale, h * scale,
				(float) (-this.shift / this.span * w * scale), across, grid, over ? (float) Math.floor(mouse * scale) : -1));
	}

	/** Where the mouse really is, between the menu's pixels. */
	private static double mouse(GuiGraphicsExtractor g) {
		Minecraft mc = Minecraft.getInstance();
		return (mc.mouseHandler.getScaledXPos(mc.getWindow()) - g.pose().m20()) / g.pose().m00();
	}

	private static double mouseY(GuiGraphicsExtractor g) {
		Minecraft mc = Minecraft.getInstance();
		return (mc.mouseHandler.getScaledYPos(mc.getWindow()) - g.pose().m21()) / g.pose().m11();
	}

	private double value(double[] points, double age) {
		int n = full(points);
		double at = n - 1 - (age - age(points, n - 1)) / this.step;

		if (n == 0 || at < -0.5) {
			return Double.NaN;
		}

		int lo = (int) Math.clamp(Math.floor(at), 0, n - 1);
		int hi = Math.min(lo + 1, n - 1);
		return points[lo] + (points[hi] - points[lo]) * Math.clamp(at - lo, 0, 1);
	}

	/** The line under the mouse, or -1. For a graph drawn at the same place. */
	int under(GuiGraphicsExtractor g, Font font, int left, int above, int wide, int tall) {
		int x = left + beside(g, font);
		int y = above + ABOVE;
		int w = wide - beside(g, font);
		int h = tall - ABOVE;
		double at = mouse(g) - x;
		double high = mouseY(g) - y;
		int best = -1;

		if (at < 0 || at >= w || high < 0 || high >= h) {
			return -1;
		}

		double near = 5;

		for (int k = 0; k < this.lines.size(); k++) {
			// A steep line is near if it passes by a little to the left or right.
			for (int d = -2; d <= 2; d++) {
				double v = value(this.lines.get(k).points, (w - at - d) / w * this.span - this.shift);
				double off = Math.hypot(h * (1 - v / this.top) - high, d);

				if (off < near) {
					near = off;
					best = k;
				}
			}
		}

		return best;
	}

	/** What there was at the moment under the mouse, the most first; null if the mouse is elsewhere. */
	@Nullable List<net.minecraft.network.chat.Component> told(GuiGraphicsExtractor g, Font font, int left, int above, int wide, int high, DoubleFunction<String> print) {
		int x = left + beside(g, font);
		int y = above + ABOVE;
		int w = wide - beside(g, font);
		int h = high - ABOVE;
		double at = mouse(g) - x;

		if (at < 0 || at >= w || mouseY(g) < y || mouseY(g) >= y + h || this.lines.isEmpty()) {
			return null;
		}

		double age = (w - at) / w * this.span - this.shift;
		List<net.minecraft.network.chat.Component> out = new java.util.ArrayList<>();
		out.add(net.minecraft.network.chat.Component.literal(ago(Math.max(0, age + this.shift) / 60)));
		this.lines.stream().filter(l -> value(l.points, age) >= 0).sorted((a, b) -> Double.compare(value(b.points, age), value(a.points, age)))
				.forEach(l -> out.add(net.minecraft.network.chat.Component.literal("\u25A0 ").withColor(l.color & 0xFFFFFF)
						.append(net.minecraft.network.chat.Component.literal(l.name + ": " + print.apply(value(l.points, age))).withColor(0xE0E0E0))));
		return out.size() > 1 ? out : null;
	}

	private static String ago(double s) {
		return s < 1 ? "Now" : s < 120 ? String.format(Locale.ROOT, "%.0f s ago", s) : s < 7200 ? String.format(Locale.ROOT, "%.0f min ago", s / 60)
				: String.format(Locale.ROOT, "%.0f h ago", s / 3600);
	}

	/** About three quarters, but such that a pixel of a letter is a whole number of the window's. */
	private static float smaller(GuiGraphicsExtractor g) {
		float scale = Math.max(1, g.pose().m00() * Minecraft.getInstance().getWindow().getGuiScale());
		return Math.max(1, Math.round(0.75f * scale)) / scale;
	}

	/** Small writing beside a graph. */
	static void small(GuiGraphicsExtractor g, Font font, String s, int x, int y, int color, boolean shadow) {
		g.pose().pushMatrix();
		g.pose().translate(x, y);
		float k = smaller(g);
		g.pose().scale(k, k);
		g.text(font, s, 0, 0, color, shadow);
		g.pose().popMatrix();
	}

	static int smallWidth(GuiGraphicsExtractor g, Font font, String s) {
		return (int) Math.ceil(font.width(s) * smaller(g));
	}

	// ---- shapes, in pixels of the window ----

	/** Four corners after each other: across, down, how solid. */
	static final class Mesh {
		float[] v = new float[3 * 4 * 256];
		int n;

		private void put(float x, float y, float a) {
			this.v[this.n++] = x;
			this.v[this.n++] = y;
			this.v[this.n++] = a;
		}

		private void quad(float ax, float ay, float a, float bx, float by, float b, float cx, float cy, float c, float dx, float dy, float d) {
			if (this.n + 12 > this.v.length) {
				this.v = Arrays.copyOf(this.v, this.v.length * 2);
			}

			// All the same way round, or some would be taken for backs.
			boolean turned = (cx - ax) * (dy - by) - (cy - ay) * (dx - bx) > 0;
			put(ax, ay, a);
			put(turned ? dx : bx, turned ? dy : by, turned ? d : b);
			put(cx, cy, c);
			put(turned ? bx : dx, turned ? by : dy, turned ? b : d);
		}
	}

	/** Where a value lies, from above; a line at either edge is whole. */
	private float high(double v, float h, float thick) {
		float pad = thick / 2 + 0.5f;
		return (float) (pad + (h - 2 * pad) * (1 - Math.min(1, v / this.top)));
	}

	/** One line as it lies when the answer has just come, in a room of {@code w} by {@code h} pixels. */
	Mesh shape(Line l, float w, float h, float thick) {
		int n = full(l.points);
		float[] x = new float[n + 2];
		float[] y = new float[n + 2];

		for (int i = 0; i < n; i++) {
			x[i + 1] = (float) (w * (1 - age(l.points, i) / this.span));
			y[i + 1] = high(l.points[i], h, thick);
		}

		Mesh m = new Mesh();

		if (n == 0) {
			return m;
		}

		// Level from the beginning of the first point, and on beyond the edge, into which it glides.
		x[0] = x[1] - (float) (w * this.step / this.span);
		y[0] = y[1];
		x[n + 1] = Math.max(x[n], w) + (float) (w * Math.min(1, 240 / this.span));
		y[n + 1] = y[n];
		stroke(m, x, y, thin(x, y), thick);
		return m;
	}

	/** Leaves out what cannot be told apart; of several points on one pixel the lowest and the highest stay. */
	private static int thin(float[] x, float[] y) {
		int n = 0;

		for (int i = 0; i < x.length;) {
			int end = i;
			int lo = i;
			int hi = i;

			while (end < x.length && Math.floor(x[end]) == Math.floor(x[i])) {
				lo = y[end] < y[lo] ? end : lo;
				hi = y[end] > y[hi] ? end : hi;
				end++;
			}

			int a = Math.min(lo, hi);
			int b = Math.max(lo, hi);
			n = keep(x, y, n, a);
			n = a == b ? n : keep(x, y, n, b);
			i = end;
		}

		return n;
	}

	private static int keep(float[] x, float[] y, int n, int i) {
		// A level run is one piece.
		if (n >= 2 && Math.abs(y[n - 1] - y[i]) < 0.02f && Math.abs(y[n - 2] - y[i]) < 0.02f) {
			x[n - 1] = x[i];
			return n;
		}

		x[n] = x[i];
		y[n] = y[i];
		return n + 1;
	}

	/** Each piece is a solid strip with a soft one on either side; corners are joined. */
	private static void stroke(Mesh m, float[] x, float[] y, int n, float thick) {
		float in = Math.max(0, thick / 2 - 0.5f);
		float out = thick / 2 + 0.5f;

		if (n < 2) {
			return;
		}

		float[] nx = new float[n - 1];
		float[] ny = new float[n - 1];

		for (int i = 0; i + 1 < n; i++) {
			float dx = x[i + 1] - x[i];
			float dy = y[i + 1] - y[i];
			float len = Math.max(1e-6f, (float) Math.hypot(dx, dy));
			nx[i] = dy / len;
			ny[i] = -dx / len;
		}

		// Where the piece begins, across.
		float sx = nx[0];
		float sy = ny[0];

		for (int i = 0; i + 1 < n; i++) {
			float ex = nx[i];
			float ey = ny[i];
			float bx = ex;
			float by = ey;

			if (i + 2 < n) {
				float mx = nx[i] + nx[i + 1];
				float my = ny[i] + ny[i + 1];
				float square = mx * mx + my * my;
				// Twice the half sum over its square: as long as the corner needs.
				float corner = square < 1e-6f ? Float.MAX_VALUE : 2 / (float) Math.sqrt(square);

				if (corner <= LONGEST_CORNER) {
					ex = bx = mx * 2 / square;
					ey = by = my * 2 / square;
				} else {
					bx = nx[i + 1];
					by = ny[i + 1];
					float side = nx[i] * ny[i + 1] - ny[i] * nx[i + 1] > 0 ? 1 : -1;
					float px = x[i + 1];
					float py = y[i + 1];
					m.quad(px, py, 1, px + side * ex * in, py + side * ey * in, 1, px + side * bx * in, py + side * by * in, 1, px, py, 1);
					m.quad(px + side * ex * in, py + side * ey * in, 1, px + side * ex * out, py + side * ey * out, 0, px + side * bx * out, py + side * by * out, 0,
							px + side * bx * in, py + side * by * in, 1);
				}
			}

			float ax = x[i];
			float ay = y[i];
			float cx = x[i + 1];
			float cy = y[i + 1];
			m.quad(ax + sx * out, ay + sy * out, 0, ax + sx * in, ay + sy * in, 1, cx + ex * in, cy + ey * in, 1, cx + ex * out, cy + ey * out, 0);
			m.quad(ax + sx * in, ay + sy * in, 1, ax - sx * in, ay - sy * in, 1, cx - ex * in, cy - ey * in, 1, cx + ex * in, cy + ey * in, 1);
			m.quad(ax - sx * in, ay - sy * in, 1, ax - sx * out, ay - sy * out, 0, cx - ex * out, cy - ey * out, 0, cx - ex * in, cy - ey * in, 1);
			sx = bx;
			sy = by;
		}
	}

	/** One graph with its grid, in one batch. */
	private record Shape(Matrix3x2fc pose, ScreenRectangle area, Mesh[] meshes, int[] colors, int front, float w, float h, float shift, float[] across, int grid, float cursor)
			implements GuiElementRenderState {
		@Override
		public void buildVertices(VertexConsumer to) {
			for (float v : this.across) {
				float y = Math.round(v - 0.5f);
				rect(to, 0, y, this.w, y + 1, this.grid);
			}

			for (int i = 0; i < 4; i++) {
				float x = Math.round(this.w * i / 4);
				rect(to, x, 0, x + 1, this.h, this.grid);
			}

			if (this.cursor >= 0) {
				rect(to, this.cursor, 0, this.cursor + 1, this.h, 0x90FFFFFF);
			}

			// The largest last, so that it lies on top, and over all of them the one pointed at.
			for (int i = this.meshes.length - 1; i >= 0; i--) {
				if (i != this.front) {
					line(to, i, this.front < 0 || this.front >= this.meshes.length ? 1 : BEHIND);
				}
			}

			if (this.front >= 0 && this.front < this.meshes.length) {
				line(to, this.front, 1);
			}
		}

		private void line(VertexConsumer to, int i, float strength) {
			Mesh m = this.meshes[i];
			int rgb = this.colors[i] & 0xFFFFFF;
			int solid = Math.round(255 * strength) << 24 | rgb;

			for (int k = 0; k < m.n; k += 3) {
				to.addVertexWith2DPose(this.pose, m.v[k] + this.shift, m.v[k + 1]).setColor(m.v[k + 2] > 0 ? solid : rgb);
			}
		}

		private void rect(VertexConsumer to, float x0, float y0, float x1, float y1, int color) {
			to.addVertexWith2DPose(this.pose, x0, y0).setColor(color);
			to.addVertexWith2DPose(this.pose, x0, y1).setColor(color);
			to.addVertexWith2DPose(this.pose, x1, y1).setColor(color);
			to.addVertexWith2DPose(this.pose, x1, y0).setColor(color);
		}

		@Override
		public GuiPipeline pipeline() {
			return GuiPipeline.DEFAULT;
		}

		@Override
		public TextureSetup textureSetup() {
			return TextureSetup.noTexture();
		}

		@Override
		public ScreenRectangle scissorArea() {
			return this.area;
		}

		@Override
		public ScreenRectangle bounds() {
			return this.area;
		}
	}
}
