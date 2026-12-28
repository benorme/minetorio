package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.world.WorldKind;
import java.util.Arrays;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.network.chat.contents.TranslatableContents;

/** Which tests a start of the game is for: {@code -Ponly=} names them, with commas between. */
final class Which {
	private Which() {
	}

	/** The kind of world that has fields of ore lying open in it. */
	static void fields(WorldCreationUiState w) {
		w.setWorldType(w.getNormalPresetList().stream().filter(e -> e.preset().is(WorldKind.FIELDS)).findFirst().orElseThrow(() -> new AssertionError("no such kind of world")));
	}

	/** Presses the one button whose text begins with this key and may have something filled in, which a press by its text does not find. */
	static void press(ClientGameTestContext context, String key) {
		context.runOnClient(mc -> {
			Button b = (Button) mc.gui.screen().children().stream()
					.filter(c -> c instanceof Button x && x.active && x.getMessage().getContents() instanceof TranslatableContents t && t.getKey().startsWith(key))
					.findFirst().orElseThrow(() -> new AssertionError("no button to press: " + key));
			b.onPress(new KeyEvent(InputConstants.KEY_RETURN, 0, 0, false));
		});
	}

	/** @param otherwise whether it runs when nothing is named */
	static boolean runs(Object test, boolean otherwise) {
		String only = System.getProperty("throughput.test.only");
		return only == null ? otherwise : Arrays.asList(only.split(",")).contains(test.getClass().getSimpleName());
	}
}
