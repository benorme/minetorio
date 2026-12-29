package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.network.chat.Component;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.Level;
import org.jspecify.annotations.Nullable;

/**
 * Settings from one machine to others. While the key is held a right click takes them from the machine pointed at, and a left click
 * gives them; with the left button down, to every machine one passes. What goes over from which kind to which is the core's to say
 * ({@link SimClient#copying}). Only which machine they come from is kept, so what is given is what is set there at that moment.
 * {@link dev.throughput.client.render.WireGuide} draws the outlines. Client thread.
 */
public final class CopySettings {
	public static final KeyMapping KEY = new KeyMapping("key.throughput.copy", InputConstants.KEY_V, Interaction.KEYS);
	/** Machines given to in one go that keep their outline while the key is down. */
	private static final int SHOWN = 200;
	/** Ticks a click waits for the core to say whether anything goes over. */
	private static final int PATIENCE = 10;

	/** A machine and the level its feet stand at. */
	public record Mark(ChunkData.Entity entity, int y) {
	}

	private record Wanted(Mark mark, int until) {
	}

	private static boolean held;
	/** Whether a button is still down that went down for this. It does nothing else until it has been let go of once. */
	private static boolean attacking;
	private static boolean using;
	private static @Nullable Mark from;
	private static @Nullable Mark at;
	/** Whether what is pointed at would get anything; null while that is not known. */
	private static SimClient.@Nullable Copies takes;
	private static final List<Mark> given = new ArrayList<>();
	/** What the button has been over last, so that each is given to once. */
	private static int last = -1;
	/** Those the button went over, until it is known whether anything goes there. */
	private static final ArrayDeque<Wanted> wanted = new ArrayDeque<>();
	private static @Nullable Level level;

	private CopySettings() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
	}

	/** While the key is down, both mouse buttons are for this. */
	public static boolean holding() {
		return held;
	}

	/** Whether the left button breaks nothing now: the key is down, or was when the button went down. */
	public static boolean attacking() {
		return held || attacking;
	}

	/** The same for the right button and what is in the hand. */
	static boolean using() {
		return held || using;
	}

	/** Where the settings come from, or null. */
	public static @Nullable Mark from() {
		return from;
	}

	public static @Nullable Mark at() {
		return at;
	}

	public static SimClient.@Nullable Copies takes() {
		return takes;
	}

	/** Those given to since the key went down. */
	public static List<Mark> given() {
		return given;
	}

	/** Before the game looks at its buttons. */
	static void begin(Minecraft mc) {
		if (mc.player == null || mc.level != level) {
			level = mc.level;
			from = null;
			at = null;
			held = false;
			attacking = false;
			using = false;
			given.clear();
			wanted.clear();
			return;
		}

		boolean can = mc.gui.screen() == null && !mc.player.isSpectator() && ThroughputClient.view(mc.level) != null;
		boolean down = can && KEY.isDown();
		// Let go of since the last tick: what was clicked before that still counts.
		boolean ending = can && held && !down;
		boolean tapped = false;

		while (KEY.consumeClick()) {
			tapped = true;
		}

		if (can && (down || tapped) && !held && from == null) {
			tell(mc, Component.translatable("throughput.copy.how"));
		}

		attacking = mc.options.keyAttack.isDown() && (attacking || held || down);
		using = mc.options.keyUse.isDown() && (using || held || down);

		if (!down && !ending) {
			end();

			if (!wanted.isEmpty() && ThroughputClient.any() != null) {
				give(mc);
			}

			return;
		}

		held = true;
		look(mc);

		while (mc.options.keyUse.consumeClick()) {
			mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getInteractAnimation(), false);
			take(mc);
		}

		// A quick click is over before anyone looks whether the button is down.
		boolean clicked = false;

		while (mc.options.keyAttack.consumeClick()) {
			clicked = true;
			mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getInteractAnimation(), false);
			last = -1;

			if (from == null && at != null) {
				tell(mc, Component.translatable("throughput.copy.how"));
			}
		}

		if (from != null && (clicked || down && mc.options.keyAttack.isDown())) {
			if (at != null && at.entity.id() != last && at.entity.id() != from.entity.id()) {
				last = at.entity.id();
				wanted.add(new Wanted(at, mc.player.tickCount + PATIENCE));
			}
		} else {
			last = -1;
		}

		give(mc);

		if (ending) {
			end();
		}
	}

	/** What waits for its answer goes on waiting. */
	private static void end() {
		held = false;
		at = null;
		last = -1;
		given.clear();
	}

	private static void take(Minecraft mc) {
		if (at == null) {
			from = null;
			return;
		}

		SimClient sim = ThroughputClient.any();
		if (sim.copying(at.entity.id(), at.entity.id()) == SimClient.Copies.NOTHING) {
			tell(mc, Component.translatable("throughput.copy.nothing", name(sim, at)));
			return;
		}

		from = at;
		given.clear();
		wanted.clear();
		last = -1;
		tell(mc, Component.translatable("throughput.copy.taken", name(sim, at)));
		mc.getSoundManager().play(SimpleSoundInstance.forUI(SoundEvents.UI_BUTTON_CLICK, 1.4f, 0.4f));
	}

	private static void give(Minecraft mc) {
		SimClient sim = ThroughputClient.any();

		for (Iterator<Wanted> i = wanted.iterator(); from != null && i.hasNext();) {
			Wanted w = i.next();
			SimClient.Copies over = sim.copying(from.entity.id(), w.mark.entity.id());

			if (over == null && mc.player.tickCount <= w.until) {
				continue;
			}

			i.remove();

			if (over != SimClient.Copies.SOMETHING) {
				tell(mc, Component.translatable("throughput.copy.none", name(sim, w.mark)));
				continue;
			}

			sim.push(Action.copySettings(from.entity.id(), w.mark.entity.id()));

			if (given.size() < SHOWN && given.stream().noneMatch(m -> m.entity.id() == w.mark.entity.id())) {
				given.add(w.mark);
			}

			tell(mc, given.size() == 1 ? Component.translatable("throughput.copy.given", name(sim, w.mark)) : Component.translatable("throughput.copy.given.many", given.size()));
			mc.getSoundManager().play(SimpleSoundInstance.forUI(SoundEvents.UI_BUTTON_CLICK, 1, 0.4f));
		}
	}

	/** After the game's tick: the crosshair is elsewhere now. */
	static void tick(Minecraft mc) {
		if (held && mc.player != null && mc.level == level) {
			look(mc);
		}
	}

	private static void look(Minecraft mc) {
		SimClient sim = ThroughputClient.any();
		Wiring.At p = Wiring.aim(mc);
		at = p == null || p.entity() == null ? null : new Mark(p.entity(), p.y());

		if (from != null && sim.copying(from.entity.id(), from.entity.id()) == SimClient.Copies.GONE) {
			from = null;
		}

		takes = at == null ? null : sim.copying(from == null ? at.entity.id() : from.entity.id(), at.entity.id());
	}

	private static Component name(SimClient sim, Mark m) {
		Protos.EntityProto p = sim.entity(m.entity.proto());
		return p == null ? Component.empty() : Names.of(Names.Kind.ENTITY, p.name());
	}

	private static void tell(Minecraft mc, Component what) {
		mc.gui.chatListener().handleOverlay(what);
	}
}
