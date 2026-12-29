package dev.throughput.client;

import dev.throughput.mixin.client.PickInvoker;
import dev.throughput.sim.GatherPayload;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;

/**
 * The key that picks blocks, held down, gathers what lies round the player on belts and on the ground, also while they walk. A tap picks
 * as ever, as soon as it has turned out to be one: when the key is let go. Where there is no factory the key is the game's alone.
 */
final class Gathering {
	/** Down for longer than this, in ticks, it is held. */
	private static final int TAP = 4;
	/** Ticks from one time to the next: a belt brings no more than the next few pieces meanwhile. */
	private static final int AGAIN = 2;
	/** For how many ticks it has been down, or -1. */
	private static int down = -1;

	private Gathering() {
	}

	/** Before the game looks at its keys. */
	static void tick(Minecraft mc) {
		KeyMapping key = mc.options.keyPickItem;

		if (mc.player == null || mc.player.isSpectator() || mc.gui.screen() != null || ThroughputClient.view(mc.level) == null) {
			down = -1;
			return;
		}

		while (key.consumeClick()) {
			down = Math.max(down, 0);
		}

		if (down < 0) {
			return;
		}

		if (key.isDown()) {
			if (++down > TAP && down % AGAIN == 0) {
				ClientPlayNetworking.send(new GatherPayload());
			}

			return;
		}

		if (down <= TAP) {
			((PickInvoker) mc).throughput$pickNow();
		}

		down = -1;
	}
}
