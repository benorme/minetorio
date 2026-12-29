package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.sim.Action;
import java.util.Optional;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.core.Holder;
import net.minecraft.network.protocol.game.ServerboundPunchPacket;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.RandomSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.block.sounds.BlockSoundSet;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Taking a carriage away with the attack key. It has no blocks, so the game knows nothing to break there: it takes as long
 * as any machine of ours does, at once for whoever builds in creative mode, and what is in it comes along. Client thread.
 */
public final class TakeAway {
	/** As between two blocks of the game's. */
	private static final int PAUSE = 5;
	/** From one knock to the next, in ticks. */
	private static final int KNOCK = 4;

	private static int entity = -1;
	private static float done;
	private static int ticks;
	private static int pause;

	private TakeAway() {
	}

	/** The key goes down. True if it is on a carriage, and then the game does nothing with it. */
	public static boolean begin(Minecraft mc) {
		if (!meant(mc)) {
			return false;
		}

		pause = 0;
		return true;
	}

	/** Every tick, with the key {@code down} or not. True if the game is to leave its blocks alone. */
	public static boolean go(Minecraft mc, boolean down) {
		pause = Math.max(0, pause - 1);

		if (!down || !meant(mc)) {
			entity = -1;
			return false;
		}

		mc.gameMode.stopDestroyBlock();

		if (pause > 0 || mc.player.isUsingItem()) {
			return true;
		}

		LocalPlayer player = mc.player;
		int at = Interaction.carriage();
		BlockState like = Throughput.PART.defaultBlockState();

		if (at != entity) {
			entity = at;
			done = 0;
			ticks = 0;
		}

		done += player.getAbilities().instabuild ? 1 : like.getDestroyProgress(player, mc.level, player.blockPosition());
		BlockSoundSet sound = like.getSounds(mc.level);

		if (done >= 1) {
			ThroughputClient.View view = ThroughputClient.view(mc.level);

			if (view != null) {
				view.sim().push(Action.mine(entity));
				sound(mc, sound.breakSound(), (sound.volume() + 1) / 2, sound.pitch() * 0.8f);
			}

			entity = -1;
			pause = PAUSE;
		} else if (ticks++ % KNOCK == 0) {
			sound(mc, sound.hitSound(), (sound.volume() + 1) / 8, sound.pitch() * 0.5f);
		}

		player.swing(InteractionHand.MAIN_HAND, player.getMainHandItem().getAttackAnimation(), false);
		player.connection.send(ServerboundPunchPacket.INSTANCE);
		return true;
	}

	private static boolean meant(Minecraft mc) {
		return mc.player != null && Interaction.carriage() >= 0 && !mc.player.isSpectator() && mc.player.getAbilities().mayBuild && !mc.player.isHandsBusy();
	}

	private static void sound(Minecraft mc, Optional<Holder<SoundEvent>> what, float loud, float pitch) {
		what.ifPresent(s -> mc.getSoundManager().play(new SimpleSoundInstance(s.value(), SoundSource.BLOCKS, loud, pitch, RandomSource.create(), mc.player.getX(), mc.player.getEyeY(), mc.player.getZ())));
	}
}
