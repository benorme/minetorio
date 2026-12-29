package dev.throughput.client;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.WirePlaces;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.Objects;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import org.jspecify.annotations.Nullable;

/**
 * Copper, red and green wire by hand. One takes a wire in hand and clicks its two ends; the same again takes it away. Where a machine
 * takes a wire, how far one goes and whether there is one already is the core's to say ({@link SimClient#wiring}), so this and the map
 * go by one rule. Here is what has been chosen and what a click would do; {@link dev.throughput.client.render.WireGuide} draws it, and
 * nothing here knows of a camera but {@link #aim}. Client thread.
 *
 * <p>A wire is asked for as laid or as cut, never as the other way round of what it is: two who click the same two ends at once both
 * get what they saw coming.
 */
public final class Wiring {
	public static final KeyMapping KEY = new KeyMapping("key.throughput.wire", InputConstants.KEY_J, Interaction.KEYS);

	public enum Kind {
		COPPER(Layout.WIRE_COPPER, "copper-wire"),
		RED(Layout.WIRE_RED, "red-wire"),
		GREEN(Layout.WIRE_GREEN, "green-wire");

		public final int code;
		/** The item that is this wire, by its prototype's name. */
		public final String item;

		Kind(int code, String item) {
			this.code = code;
			this.item = item;
		}
	}

	/** Where a wire has begun: one of the places of a machine. */
	public record End(ChunkData.Entity entity, int side, int surface, int y) {
	}

	/** What is pointed at, however that is done: a place in tiles, and the machine there if there is one. */
	public record At(int surface, int y, ChunkData.@Nullable Entity entity, double x, double z) {
	}

	/** What a click would do. */
	public enum Deed {
		/** Nothing: there is no machine. */
		NONE,
		/** That machine takes no such wire. */
		REFUSED,
		BEGIN,
		LAY,
		CUT,
		TOO_FAR,
		/** Nothing: it is the end the wire has begun at. */
		SAME
	}

	/** Ticks a click waits for the core to say what is there, and for what has been asked for to be so. */
	private static final int PATIENCE = 10;

	/** Taken in hand with the key, and in which slot; it lies over whatever is in that slot. */
	private static @Nullable Kind taken;
	private static int slot;
	private static Kind lastTaken = Kind.COPPER;
	private static @Nullable Kind held;
	private static @Nullable End from;
	private static @Nullable At at;
	private static WirePlaces.@Nullable Place place;
	/** Those of the machine pointed at. */
	private static @Nullable WirePlaces places;
	private static @Nullable WirePlaces span;
	private static Deed deed = Deed.NONE;
	private static @Nullable Level level;
	/** A click that waits for the core's answer: until when. */
	private static int waits = -1;
	/** What has been asked for and is not told yet: whether that wire is there, and until when that counts. */
	private static @Nullable End askedA;
	private static @Nullable End askedB;
	private static boolean askedOn;
	private static int askedUntil;

	private Wiring() {
	}

	static void register() {
		KeyMappingHelper.registerKeyMapping(KEY);
	}

	/** The wire in hand, or null. */
	public static @Nullable Kind kind() {
		return held;
	}

	public static @Nullable End from() {
		return from;
	}

	public static @Nullable At at() {
		return at;
	}

	/** Which place of the machine pointed at is meant; null if there is none. */
	public static WirePlaces.@Nullable Place place() {
		return place;
	}

	/** Of the machine where the wire has begun: how far it goes, and its own places. Null before it is known. */
	public static @Nullable WirePlaces span() {
		return span;
	}

	public static Deed deed() {
		return deed;
	}

	/** What to show in the hand instead of what is in the slot, or null. */
	public static @Nullable ItemStack shown() {
		Kind k = taken;
		SimClient sim = k == null ? null : ThroughputClient.any();
		Protos protos = sim == null ? null : sim.protos();

		if (protos == null) {
			return null;
		}

		if (shownKind != k || shown == null) {
			shownKind = k;
			shown = new ItemStack(Throughput.ITEM);
			shown.set(Throughput.SIM_ITEM, k.item);
		}

		return shown;
	}

	private static @Nullable Kind shownKind;
	private static @Nullable ItemStack shown;

	private static @Nullable Kind find(Minecraft mc) {
		if (mc.player.isSpectator() || mc.level.dimension() == Gallery.DIMENSION || ThroughputClient.view(mc.level) == null) {
			taken = null;
			return null;
		}

		if (taken != null && mc.player.getInventory().getSelectedSlot() == slot) {
			return taken;
		}

		taken = null;
		String name = Exchange.name(mc.player.getMainHandItem());

		for (Kind k : Kind.values()) {
			if (k.item.equals(name)) {
				return k;
			}
		}

		return null;
	}

	/** Before the game looks at its keys, and before {@link Placing} does. */
	static void begin(Minecraft mc) {
		if (mc.player == null || mc.level != level) {
			level = mc.level;
			taken = null;
			held = null;
			forget();
			return;
		}

		held = find(mc);

		while (KEY.consumeClick()) {
			if (mc.gui.screen() == null && ThroughputClient.view(mc.level) != null && !mc.player.isSpectator()) {
				take(mc);
			}
		}

		if (held == null) {
			forget();
			return;
		}

		// First the end is let go of, then the wire that is only in the hand as long as one uses it. What lies in the slot behind it stays.
		while ((taken != null || from != null) && mc.options.keyDrop.consumeClick()) {
			if (from != null) {
				letGo(mc);
			} else {
				taken = null;
			}
		}

		if (taken == null && (held = find(mc)) == null) {
			forget();
			return;
		}

		look(mc);
		boolean clicked = false;

		while (mc.options.keyUse.consumeClick()) {
			clicked = true;
		}

		if (clicked && mc.gui.screen() == null) {
			mc.player.swing(InteractionHand.MAIN_HAND, mc.player.getMainHandItem().getInteractAnimation(), false);
			waits = mc.player.tickCount + PATIENCE;
		}

		if (waits >= 0 && (deed != Deed.NONE || at == null || at.entity == null)) {
			waits = -1;
			click(mc);
		} else if (mc.player.tickCount > waits) {
			waits = -1;
		}
	}

	private static void take(Minecraft mc) {
		Kind next = held == null ? lastTaken : Kind.values()[(held.ordinal() + 1) % Kind.values().length];
		taken = next;
		lastTaken = next;
		held = next;
		slot = mc.player.getInventory().getSelectedSlot();
		// Another kind of wire has other ends.
		forget();
		mc.gui.chatListener().handleOverlay(Names.of(Names.Kind.ITEM, next.item));
	}

	private static void forget() {
		from = null;
		at = null;
		place = null;
		span = null;
		deed = Deed.NONE;
		waits = -1;
		askedA = null;
		askedB = null;
	}

	/** What the crosshair points at. The map has a mouse of its own for this. */
	private static @Nullable At aim(Minecraft mc) {
		if (!(mc.hitResult instanceof BlockHitResult hit) || hit.getType() != HitResult.Type.BLOCK) {
			return null;
		}

		double x = Scale.tiles(hit.getLocation().x);
		double z = Scale.tiles(hit.getLocation().z);
		ThroughputClient.View view = ThroughputClient.view(mc.level);
		boolean machine = mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART);
		int surface = !machine ? view.surface() : Surfaces.at(mc.level, hit.getBlockPos().getY(), s -> view.statics().peekAt(s, hit.getBlockPos()) != null);
		ChunkData.Entity e = machine && surface >= 0 ? view.statics().peekAt(surface, hit.getBlockPos()) : null;
		return new At(e == null ? view.surface() : surface, e == null ? view.y() : Surfaces.partY(surface), e, x, z);
	}

	/** After the game's tick: the crosshair is elsewhere now. */
	static void tick(Minecraft mc) {
		if (held != null && mc.player != null && mc.level == level) {
			look(mc);
		}
	}

	/** The spool by the crosshair, and what a click would do. */
	static void hud(GuiGraphicsExtractor out) {
		Minecraft mc = Minecraft.getInstance();

		if (held == null || mc.gui.screen() != null) {
			return;
		}

		int x = out.guiWidth() / 2 + 8;
		int y = out.guiHeight() / 2 + 6;
		ItemStack spool = new ItemStack(Throughput.ITEM);
		spool.set(Throughput.SIM_ITEM, held.item);
		out.item(spool, x, y);
		Component said = said();

		if (said != null) {
			out.text(mc.font, said, x + 19, y + 4, deed == Deed.TOO_FAR || deed == Deed.REFUSED ? 0xFFFFB0A0 : 0xFFFFFFFF, true);
		}
	}

	/** What a click would do, in a word or two; null for nothing. */
	public static @Nullable Component said() {
		String side = place == null || from == null && deed != Deed.BEGIN ? null : side(place);
		String what = switch (deed) {
		case LAY -> "lay";
		case CUT -> "cut";
		case TOO_FAR -> "far";
		case REFUSED -> "refused";
		default -> null;
		};

		if (what == null) {
			return side == null || deed != Deed.BEGIN ? null : Component.translatable("throughput.wire." + side);
		}

		Component said = Component.translatable("throughput.wire." + what, Names.of(Names.Kind.ITEM, held.item));
		return side == null || deed == Deed.REFUSED ? said : Component.empty().append(said).append(": ").append(Component.translatable("throughput.wire." + side));
	}

	/** Of a machine with two ends, which one. */
	private static @Nullable String side(WirePlaces.Place p) {
		ChunkData.Entity e = at.entity;
		WirePlaces all = places;
		return e == null || all == null || all.places().size() < 2 ? null : held == Kind.COPPER ? p.side() == 0 ? "left" : "right" : p.side() == 0 ? "input" : "output";
	}

	private static void look(Minecraft mc) {
		point(ThroughputClient.any(), aim(mc), mc.player.tickCount);
	}

	/** Sets what is pointed at and works out what a click there would do. */
	static void point(SimClient sim, @Nullable At to, int now) {
		at = to;
		place = null;
		deed = Deed.NONE;

		if (from != null) {
			SimClient.WireAnswer own = sim.wiring(held.code, from.entity.id(), from.entity.id());

			if (own != null && own.places() == null) {
				// Somebody has taken the machine away.
				from = null;
				span = null;
			} else if (own != null) {
				span = own.places();
			}
		}

		if (to == null || to.entity == null) {
			return;
		}

		SimClient.WireAnswer a = sim.wiring(held.code, from == null ? -1 : from.entity.id(), to.entity.id());

		if (a == null || a.places() == null) {
			return;
		}

		places = a.places();
		place = places.at(to.x, to.z);
		deed = place == null ? Deed.REFUSED : from == null ? Deed.BEGIN : between(to, now);
	}

	private static Deed between(At to, int now) {
		if (from.entity.id() == to.entity.id() && from.side == place.side()) {
			return Deed.SAME;
		}

		int state = place.from(from.side);
		End other = new End(to.entity, place.side(), to.surface, to.y);

		if (askedA != null && now <= askedUntil && (same(askedA, from) && same(askedB, other) || same(askedA, other) && same(askedB, from))) {
			// The core has not told yet of what was clicked a moment ago.
			state = askedOn ? Layout.WIRING_THERE : Layout.WIRING_FREE;
		}

		return switch (state) {
		case Layout.WIRING_THERE -> Deed.CUT;
		case Layout.WIRING_FREE -> Deed.LAY;
		case Layout.WIRING_FAR -> Deed.TOO_FAR;
		default -> Deed.REFUSED;
		};
	}

	private static boolean same(End a, End b) {
		return a.entity.id() == b.entity.id() && a.side == b.side && Objects.equals(a.surface, b.surface);
	}

	private static void click(Minecraft mc) {
		switch (deed) {
		case NONE, SAME -> {
		}
		case REFUSED -> tell(mc, "throughput.wire.refused");
		case TOO_FAR -> tell(mc, "throughput.wire.far");
		case BEGIN -> {
			from = new End(at.entity, place.side(), at.surface, at.y);
			sound(mc, named(SoundEvents.LEAD_TIED));
		}
		case LAY, CUT -> {
			End to = new End(at.entity, place.side(), at.surface, at.y);
			boolean on = deed == Deed.LAY;
			ask(ThroughputClient.any(), held, to, from, on);
			askedA = from;
			askedB = to;
			askedOn = on;
			askedUntil = mc.player.tickCount + PATIENCE;
			sound(mc, on ? named(SoundEvents.LEAD_TIED) : SoundEvents.SHEARS_SNIP);
			// A wire that was laid goes on from there. One that was cut does not, nor does copper from a switch.
			from = on && (held != Kind.COPPER || places.places().size() == 1) ? to : null;
			span = null;
		}
		}

		look(mc);
	}

	/** The hand is wanted for something else. */
	static void putAway() {
		taken = null;
	}

	private static void letGo(Minecraft mc) {
		from = null;
		span = null;
		sound(mc, named(SoundEvents.LEAD_UNTIED));
	}

	/** {@code near} is the one the player is at: the server asks for that. */
	private static void ask(SimClient sim, Kind kind, End near, End far, boolean on) {
		Action.WireEnd a = new Action.WireEnd(near.entity.id(), near.side);
		Action.WireEnd b = new Action.WireEnd(far.entity.id(), far.side);
		sim.push(kind == Kind.COPPER ? Action.wireCopper(a, b, on) : Action.wireSignal(a, b, kind == Kind.GREEN, on));
	}

	private static void tell(Minecraft mc, String key) {
		mc.gui.chatListener().handleOverlay(Component.translatable(key, Names.of(Names.Kind.ITEM, held.item)));
	}

	private static Holder<SoundEvent> named(SoundEvent what) {
		return BuiltInRegistries.SOUND_EVENT.wrapAsHolder(what);
	}

	private static void sound(Minecraft mc, Holder<SoundEvent> what) {
		mc.getSoundManager().play(SimpleSoundInstance.forUI(what, 1, 0.5f));
	}
}
