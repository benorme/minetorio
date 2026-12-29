package dev.throughput.client.screen;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.client.Hands;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.sim.HandPayload;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;
import org.jspecify.annotations.Nullable;

/** Research from anywhere: the page a lab has, on a plate of its own. */
public final class ResearchScreen extends Screen {
	/** The original has it on T, where the game has its chat; this lies beside it. */
	public static final KeyMapping KEY = new KeyMapping("key.throughput.research", InputConstants.KEY_Y, Interaction.ROTATE.getCategory());
	private static final int EDGE = 8;
	private static final int HEAD = 24;
	private static final int FOOT = 7;
	private static final int WIDE = SimScreen.WIDE + 2 * EDGE + 2;
	/** What was typed and chosen stays for the next time. */
	private static final ResearchPage PAGE = new ResearchPage();

	private final Ui ui;
	private int left;
	private int top;
	private int high;

	public ResearchScreen() {
		super(Component.translatable("key.throughput.research"));
		this.ui = new Ui(this.font);
	}

	public static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
		ClientTickEvents.END_CLIENT_TICK.register(mc -> {
			while (KEY.consumeClick()) {
				if (mc.gui.screen() == null && mc.player != null && possible()) {
					Hands.ask(HandPayload.LOOK, 0, 0);
					mc.gui.setScreen(new ResearchScreen());
				}
			}
		});
	}

	/** Whether there is anything to research here. */
	public static boolean possible() {
		SimClient sim = ThroughputClient.any();
		Protos p = sim == null ? null : sim.protos();
		return p != null && !p.techs.isEmpty();
	}

	/** What a technology is called, with the level it would reach. */
	public static String name(Protos p, Part.Research r, int tech) {
		return ResearchPage.name(p, r, tech);
	}

	@Override
	protected void init() {
		this.high = Math.min(HEAD + SimScreen.WIDE_HIGH + FOOT, this.height - 8);
		this.left = (this.width - WIDE) / 2;
		this.top = (this.height - this.high) / 2;
		this.ui.screen(this.left, this.top, this.width, this.height);
		refresh();
	}

	@Override
	public void tick() {
		refresh();
	}

	private void refresh() {
		SimClient sim = ThroughputClient.any();
		Protos p = sim == null ? null : sim.protos();

		if (p == null || Minecraft.getInstance().player == null) {
			onClose();
			return;
		}

		int force = Hands.now().force();
		ForceDetail f = sim.force(force);
		this.ui.begin();
		this.ui.area(0, 0, WIDE, this.high);
		this.ui.text(EDGE, 8, this.title.getString(), Grey.TEXT);
		this.ui.remove(WIDE - EDGE - 15, 5, "Close", this::onClose);
		this.ui.body(EDGE, HEAD, SimScreen.WIDE, this.high - HEAD - FOOT, SimScreen.WIDE_HIGH);

		if (f == null || f.research() == null) {
			this.ui.text(0, 2, "One moment", Grey.DIM);
		} else {
			PAGE.build(this.ui, force, f.research(), p);
		}

		this.ui.end(p);
	}

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);
		Grey.panel(g, this.left, this.top, WIDE, this.high);
		this.ui.drawBase(g, () -> {
		});
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g) {
		super.extractRenderState(g);
		this.ui.drawTop(g);
		this.ui.tooltip(g);
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubled) {
		if (this.ui.click(event.x() - this.left, event.y() - this.top, event)) {
			// It may have closed this.
			if (this.minecraft.gui.screen() == this) {
				refresh();
			}

			return true;
		}

		return super.mouseClicked(event, doubled);
	}

	@Override
	public boolean mouseScrolled(double x, double y, double sideways, double by) {
		if (this.ui.wheel(x - this.left, y - this.top, by)) {
			refresh();
			return true;
		}

		return super.mouseScrolled(x, y, sideways, by);
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (this.ui.key(event)) {
			refresh();
			return true;
		}

		if (KEY.matches(event) || this.minecraft.options.keyInventory.matches(event)) {
			onClose();
			return true;
		}

		return super.keyPressed(event);
	}

	@Override
	public boolean charTyped(CharacterEvent event) {
		if (this.ui.typed(event)) {
			refresh();
			return true;
		}

		return super.charTyped(event);
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	/** For tests: the middle of the button or line whose name starts like this, or null. */
	public double @Nullable [] buttonCentre(String name) {
		double[] at = this.ui.centre(name);
		return at == null ? null : new double[] {this.left + at[0], this.top + at[1]};
	}
}
