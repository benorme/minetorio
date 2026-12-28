package dev.throughput.client.map;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.client.Interaction;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;

/** The game goes on and stays in sight, but the mouse is free for what lies over it: the small map, and what comes beside it. */
public final class FreeMouse extends Screen {
	/** Left of the 1, on American and European keyboards alike. */
	public static final KeyMapping KEY = new KeyMapping("key.throughput.free_mouse", InputConstants.KEY_GRAVE, Interaction.ROTATE.getCategory());

	private FreeMouse() {
		super(Component.translatable("key.throughput.free_mouse"));
	}

	static void tick(Minecraft mc) {
		while (KEY.consumeClick()) {
			if (mc.gui.screen() == null && mc.player != null) {
				mc.gui.setScreen(new FreeMouse());
			}
		}
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (KEY.matches(event)) {
			onClose();
			return true;
		}

		return super.keyPressed(event);
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubled) {
		return SmallMap.click(this.minecraft, event.x(), event.y()) || super.mouseClicked(event, doubled);
	}

	@Override
	public boolean mouseScrolled(double x, double y, double sideways, double by) {
		SmallMap.zoom((int) Math.signum(by));
		return true;
	}

	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}
}
