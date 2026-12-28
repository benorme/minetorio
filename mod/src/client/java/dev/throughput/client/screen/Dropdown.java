package dev.throughput.client.screen;

import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/**
 * One of several, chosen from a list that opens under a button. The screen that holds it hands it clicks and the wheel first, and
 * lets it draw its open list last.
 */
final class Dropdown<T> {
	private static final int LINE = 12;
	private static final int MOST = 10;

	private final List<T> options;
	private final Function<T, String> name;
	private final Consumer<T> choose;
	private final Font font = Minecraft.getInstance().font;
	private final int x;
	private final int y;
	private final int w;
	private final int h;
	private final int wide;
	final Button button;
	/** What it chooses; for the box beside the pointer. */
	final String tip;
	private @Nullable T now;
	private boolean open;
	private int from;

	Dropdown(int x, int y, int w, int h, String tip, List<T> options, T now, Function<T, String> name, Consumer<T> choose) {
		this.tip = tip;
		this.options = options;
		this.name = name;
		this.choose = choose;
		this.x = x;
		this.y = y;
		this.w = w;
		this.h = h;
		this.now = now;
		this.wide = Math.max(w, options.stream().mapToInt(o -> this.font.width(name.apply(o))).max().orElse(0) + 14);
		String label = name.apply(now);
		this.button = Button.builder(Component.literal(cut(label, w - 16) + " ▾"), b -> {
			this.open = !this.open;
			this.from = Math.clamp(this.options.indexOf(this.now) - 2, 0, Math.max(0, this.options.size() - MOST));
		}).bounds(x, y, w, h).build();
	}

	private String cut(String s, int most) {
		return this.font.width(s) <= most ? s : this.font.plainSubstrByWidth(s, most - this.font.width("...")) + "...";
	}

	private int left() {
		return this.x + this.w - this.wide;
	}

	private int lines() {
		return Math.min(MOST, this.options.size());
	}

	private int under(double mx, double my) {
		int i = (int) Math.floor((my - this.y - this.h - 2) / LINE);
		return mx >= left() && mx < this.x + this.w && i >= 0 && i < lines() ? i + this.from : -1;
	}

	boolean isOpen() {
		return this.open;
	}

	/** Every click while it is open is its own. */
	boolean click(double mx, double my) {
		if (!this.open) {
			return false;
		}

		int i = under(mx, my);
		this.open = false;

		if (i >= 0) {
			Button.playButtonClickSound(Minecraft.getInstance().getSoundManager());
			this.now = this.options.get(i);
			this.choose.accept(this.now);
		}

		return true;
	}

	boolean scroll(double by) {
		if (this.open) {
			this.from = Math.clamp(this.from - (int) Math.signum(by), 0, Math.max(0, this.options.size() - MOST));
		}

		return this.open;
	}

	boolean close() {
		boolean was = this.open;
		this.open = false;
		return was;
	}

	void draw(GuiGraphicsExtractor g) {
		if (!this.open) {
			return;
		}

		g.nextStratum();
		int x0 = left();
		int y0 = this.y + this.h;
		int high = lines() * LINE + 4;
		g.fill(x0, y0, x0 + this.wide, y0 + high, 0xFF000000);
		g.fill(x0 + 1, y0 + 1, x0 + this.wide - 1, y0 + high - 1, 0xFFC6C6C6);
		int hot = under(g.mouseX(), g.mouseY());
		boolean more = this.options.size() > MOST;

		for (int i = this.from; i < this.from + lines(); i++) {
			int at = y0 + 2 + (i - this.from) * LINE;

			if (i == hot) {
				g.fill(x0 + 1, at, x0 + this.wide - 1, at + LINE, 0xFF5B6EE1);
			} else if (this.options.get(i).equals(this.now)) {
				g.fill(x0 + 1, at, x0 + this.wide - 1, at + LINE, 0xFFA8A8A8);
			}

			g.text(this.font, this.name.apply(this.options.get(i)), x0 + 5, at + 2, i == hot ? 0xFFFFFFFF : Grey.TEXT, false);
		}

		if (more) {
			Grey.scroller(g, x0 + this.wide - 7, y0 + 1, high - 2, MOST, this.options.size(), this.from);
		}
	}

	/** Whether one was open. */
	static boolean closeAll(List<Dropdown<?>> all) {
		boolean any = false;

		for (Dropdown<?> d : all) {
			any |= d.close();
		}

		return any;
	}
}
