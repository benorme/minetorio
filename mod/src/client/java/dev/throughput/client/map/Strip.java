package dev.throughput.client.map;

import dev.throughput.client.Hands;
import dev.throughput.client.SimClient;
import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.HandPayload;
import java.util.Locale;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/** What is being researched and how far it is, on a strip as wide as the map and right below it. */
final class Strip {
	static final int HIGH = 15;
	/** Ticks until it is asked for again. */
	private static final int AGE = 20;
	private static final int BAR = 0xFF7FA84C;
	private static @Nullable SimClient sim;
	private static @Nullable String name;
	private static double done;
	private static int asked;

	private Strip() {
	}

	/** {@code by} is who tells of the factory one is in, or null. */
	static void tick(@Nullable SimClient by) {
		if (by != sim) {
			sim = by;
			name = null;
			asked = 0;

			if (by != null) {
				// The answer says whose side one is on.
				Hands.ask(HandPayload.LOOK, 0, 0);
			}
		}

		Protos p = by == null ? null : by.protos();

		if (p == null || name != null && asked++ % AGE != 0) {
			return;
		}

		ForceDetail f = by.force(Hands.now().force());
		Part.Research r = f == null ? null : f.research();

		if (r != null) {
			boolean any = r.current() >= 0 && r.current() < Math.min(p.techs.size(), r.techs().size());
			name = any ? ResearchScreen.name(p, r, r.current()) : "";
			done = any ? r.techs().get(r.current()).done() / 65536.0 : 0;
		}
	}

	/** For tests: what it says is being researched, "" for nothing, or null while it is not there. */
	static @Nullable String says() {
		return shown() ? name : null;
	}

	static boolean shown() {
		return name != null && ResearchScreen.possible();
	}

	static void draw(GuiGraphicsExtractor g, int left, int top, int wide, boolean hot) {
		Font font = Minecraft.getInstance().font;
		g.fill(left - 2, top, left + wide + 2, top + HIGH, 0xFF17191C);
		g.fill(left - 1, top + 1, left + wide + 1, top + HIGH - 1, hot ? 0xFF8A9096 : 0xFF6F7478);
		g.fill(left, top + 2, left + wide, top + HIGH - 2, 0xFF24272B);
		String part = name.isEmpty() ? "" : String.format(Locale.ROOT, "%.0f%%", done * 100);
		int room = wide - 4 - (part.isEmpty() ? 0 : font.width(part) + 4);
		// In a small window the short word has to do.
		String text = !name.isEmpty() ? name : font.width("No research") <= room ? "No research" : "Research";
		String cut = font.width(text) <= room ? text : font.plainSubstrByWidth(text, room - font.width("…")).stripTrailing() + "…";
		g.text(font, cut, left + 2, top + 3, name.isEmpty() ? 0xFF9A9FA4 : 0xFFE8E8E8, false);
		g.text(font, part, left + wide - 2 - font.width(part), top + 3, 0xFFB8BCC0, false);

		if (hot && !cut.equals(name) && !name.isEmpty()) {
			g.setTooltipForNextFrame(Component.literal(name), g.mouseX(), g.mouseY());
		}

		g.fill(left, top + HIGH - 3, left + (int) Math.round(wide * done), top + HIGH - 2, BAR);
	}
}
