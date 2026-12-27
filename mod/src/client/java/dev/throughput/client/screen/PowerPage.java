package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Protos;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.LongFunction;
import java.util.function.ToLongFunction;
import net.minecraft.client.gui.GuiGraphicsExtractor;

/** What an electric network gives, takes and stores, now and over the last minutes. */
final class PowerPage {
	private static final int X = SimScreen.LEFT;
	private static final int W = SimScreen.INNER;
	/** Told apart with any colour vision on the dark well; the legend and the tooltip name them too. */
	private static final int SUPPLY = 0xFFC08226;
	private static final int DEMAND = 0xFF3F8FD0;
	private static final int STORED = 0xFF7F9A4A;
	private static final int GRID = 0xFF3A3B3A;
	private static final int BACK = 0xFF1A1B1B;
	private static final List<String> SPANS = List.of("1 minute", "5 minutes", "10 minutes");
	private static final int[] MINUTES = {1, 5, 10};
	private int span = 1;
	private int chosen;

	private record Series(int color, ToLongFunction<PowerHistory.Sample> value) {
	}

	void build(Ui ui, EntityDetail d, Protos p) {
		PowerHistory.follow(d);
		Map<Integer, PowerHistory.Sample> all = PowerHistory.now(d);
		List<Integer> nets = List.copyOf(all.keySet());
		int net = nets.get(this.chosen % nets.size());
		PowerHistory.Sample now = all.get(net);
		int y = SimScreen.TOP;

		if (nets.size() > 1) {
			ui.choice(X, y - 2, 90, nets.stream().map(n -> "Network " + n).toList(), this.chosen % nets.size(), "Which network", v -> this.chosen = v);
		} else {
			ui.text(X, y, "Network " + net, Style.DIM);
		}

		ui.choice(X + W - 64, y - 2, 64, SPANS, this.span, "How far back", v -> this.span = v);
		int percent = (int) (now.satisfied() * 100 / 65536);
		ui.text(X, y + 15, "Satisfied", Style.DIM);
		ui.bar(X + 52, y + 14, W - 52 - 32, 10, now.satisfied() / 65536.0, percent >= 100 ? Style.GREEN : percent >= 50 ? Style.AMBER : Style.RED);
		ui.right(X + W, y + 15, percent + "%", Style.TEXT);

		LongFunction<String> watts = v -> Facts.scaled(v * 60 / 1e6, "W");
		LongFunction<String> joules = v -> Facts.scaled(v / 1e6, "J");
		legend(ui, X, y + 31, SUPPLY, "Supply " + watts.apply(now.supply()));
		legend(ui, X + W / 2, y + 31, DEMAND, "Demand " + watts.apply(now.demand()));
		List<PowerHistory.Sample> past = PowerHistory.of(net);
		graph(ui, X, y + 43, 72, past, watts, new Series(SUPPLY, PowerHistory.Sample::supply), new Series(DEMAND, PowerHistory.Sample::demand));
		ui.text(X, y + 118, "-" + MINUTES[this.span] + " min", Style.DIM);
		ui.right(X + W, y + 118, "now", Style.DIM);

		if (now.capacity() > 0) {
			legend(ui, X, y + 134, STORED, "Stored " + joules.apply(now.stored()) + " of " + joules.apply(now.capacity()));
			graph(ui, X, y + 146, 40, past, joules, new Series(STORED, PowerHistory.Sample::stored));
		} else {
			ui.text(X, y + 134, "Nothing on it stores energy", Style.DIM);
		}

		if (past.size() < MINUTES[this.span] * PowerHistory.PER_MINUTE) {
			ui.text(X, SimScreen.FULL_BOTTOM - 8, "Recorded since you first looked at it", Style.DIM);
		}
	}

	private static void legend(Ui ui, int x, int y, int color, String text) {
		ui.paint(x, y + 3, (g, px, py, hot) -> g.fill(px, py, px + 8, py + 2, color));
		ui.text(x + 12, y, text, Style.TEXT);
	}

	/** Lines over time from zero, all on one scale; under the mouse, the values of that moment. */
	private void graph(Ui ui, int x, int y, int h, List<PowerHistory.Sample> past, LongFunction<String> print, Series... series) {
		int slots = MINUTES[this.span] * PowerHistory.PER_MINUTE;
		int inner = W - 2;
		List<PowerHistory.Sample> shown = past.subList(Math.max(0, past.size() - slots), past.size());
		long most = 1;

		for (PowerHistory.Sample s : shown) {
			for (Series k : series) {
				most = Math.max(most, k.value.applyAsLong(s));
			}
		}

		long top = nice(most);
		// One column a pixel, the mean of what falls into it; -1 where nothing is known.
		long[][] at = new long[series.length][inner];

		for (int k = 0; k < series.length; k++) {
			for (int c = 0; c < inner; c++) {
				int from = (int) ((long) c * slots / inner) - (slots - shown.size());
				int to = Math.max(from + 1, (int) ((c + 1L) * slots / inner) - (slots - shown.size()));
				double sum = 0;
				int n = 0;

				for (int i = Math.max(0, from); i < Math.min(shown.size(), to); i++, n++) {
					sum += series[k].value.applyAsLong(shown.get(i));
				}

				at[k][c] = n == 0 ? -1 : (long) (sum / n);
			}
		}

		ui.add(x, y, W, h, "graph", (g, px, py, hot) -> {
			g.fill(px, py, px + W, py + h, BACK);

			for (int i = 1; i < 4; i++) {
				g.fill(px, py + h * i / 4, px + W, py + h * i / 4 + 1, GRID);
			}

			for (int k = 0; k < series.length; k++) {
				line(g, px + 1, py + 2, h - 5, at[k], top, series[k].color);
			}

			g.text(ui.font, print.apply(top), px + 3, py + 2, Style.DIM, false);
			int c = g.mouseX() - px - 1;

			if (hot && c >= 0 && c < inner && at[0][c] >= 0) {
				g.fill(px + 1 + c, py, px + 2 + c, py + h, 0x80C9C5BA);
				String[] lines = new String[series.length + 1];
				lines[0] = String.format(Locale.ROOT, "%.0f s ago", (inner - 1 - c) * (double) slots / inner * PowerHistory.EVERY / 20);

				for (int k = 0; k < series.length; k++) {
					lines[k + 1] = (series.length == 1 ? "Stored " : k == 0 ? "Supply " : "Demand ") + print.apply(at[k][c]);
				}

				g.setTooltipForNextFrame(ui.font, Ui.tip(lines), java.util.Optional.empty(), g.mouseX(), g.mouseY());
			}
		}, null, List.of());
	}

	private static void line(GuiGraphicsExtractor g, int x, int y, int h, long[] at, long top, int color) {
		int before = -1;

		for (int c = 0; c < at.length; c++) {
			if (at[c] < 0) {
				before = -1;
				continue;
			}

			int v = y + h - (int) Math.round((double) at[c] / top * h);
			int from = before < 0 ? v : Math.min(before, v);
			int to = before < 0 ? v : Math.max(before, v);
			g.fill(x + c, from, x + c + 1, to + 2, color);
			before = v;
		}
	}

	/** The next 1, 2 or 5 with zeros, so that the scale seldom moves. */
	private static long nice(long v) {
		long unit = 1;

		while (unit <= Long.MAX_VALUE / 10 && unit * 10 <= v) {
			unit *= 10;
		}

		return v <= unit ? unit : v <= 2 * unit ? 2 * unit : v <= 5 * unit ? 5 * unit : 10 * unit;
	}
}
