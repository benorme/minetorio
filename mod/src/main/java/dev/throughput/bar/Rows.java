package dev.throughput.bar;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentSyncPredicate;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import org.jspecify.annotations.Nullable;

/**
 * The rows of a player's toolbar: what each place is for. The things themselves are always
 * in the game's own nine slots and the bag. Stays with the player, through death too, and
 * only they are told of it. Unchanging: a change makes a new one.
 */
@SuppressWarnings("UnstableApiUsage")
public record Rows(int now, List<Place> places) {
	public static final int WIDE = 9;
	public static final int COUNT = 10;

	/** @param kept whether the player said so; if not, it is only what lay there when the row was put away */
	public record Place(int at, ItemStackTemplate thing, boolean kept) {
		static final Codec<Place> CODEC = RecordCodecBuilder.create(i -> i.group(Codec.intRange(0, WIDE * COUNT - 1).fieldOf("at").forGetter(Place::at),
				ItemStackTemplate.CODEC.fieldOf("thing").forGetter(Place::thing), Codec.BOOL.fieldOf("kept").forGetter(Place::kept)).apply(i, Place::new));

		/** Whether a stack is of what the place is for. Of what wears out, any. */
		public boolean takes(ItemStack stack) {
			ItemStack one = this.thing.create();
			return one.isDamageableItem() ? ItemStack.isSameItem(one, stack) : ItemStack.isSameItemSameComponents(one, stack);
		}
	}

	public static final Rows NONE = new Rows(0, List.of());
	private static final Codec<Rows> CODEC = RecordCodecBuilder.create(i -> i.group(Codec.intRange(0, COUNT - 1).fieldOf("now").forGetter(Rows::now),
			Place.CODEC.listOf().fieldOf("places").forGetter(Rows::places)).apply(i, Rows::new));
	public static final AttachmentType<Rows> TYPE = AttachmentRegistry.create(Throughput.id("toolbar"),
			b -> b.persistent(CODEC).copyOnDeath().syncWith(ByteBufCodecs.fromCodecWithRegistries(CODEC), AttachmentSyncPredicate.targetOnly()));

	public @Nullable Place place(int row, int slot) {
		for (Place p : this.places) {
			if (p.at == row * WIDE + slot) {
				return p;
			}
		}

		return null;
	}

	/** Of the row in hand, if the player keeps the slot for something. */
	public @Nullable Place kept(int slot) {
		Place p = place(this.now, slot);
		return p != null && p.kept ? p : null;
	}

	/** With a place for {@code thing}, or for nothing. */
	Rows with(int row, int slot, @Nullable ItemStackTemplate thing, boolean kept) {
		List<Place> all = new ArrayList<>(this.places);
		all.removeIf(p -> p.at == row * WIDE + slot);

		if (thing != null) {
			all.add(new Place(row * WIDE + slot, thing, kept));
		}

		return new Rows(this.now, List.copyOf(all));
	}

	Rows at(int row) {
		return new Rows(Math.floorMod(row, COUNT), this.places);
	}

	// ---- what lies where ----

	// A wish says of a thing whether it is what a slot is for; null if the slot is for nothing.

	/**
	 * Lays the bag out for a row: into each of its first nine places what is wished for there, and what
	 * nobody wishes for behind them, as far as there is room. Things only ever change places, two at a time.
	 */
	static <T> void lay(List<T> bag, Predicate<T> empty, List<@Nullable Predicate<T>> wishes) {
		for (int s = 0; s < WIDE; s++) {
			if (wishes.get(s) != null && !right(bag, wishes, s)) {
				int from = find(bag, wishes, wishes.get(s), 0);

				if (from >= 0) {
					Collections.swap(bag, s, from);
				}
			}
		}

		for (int s = 0; s < WIDE; s++) {
			if (!empty.test(bag.get(s)) && !right(bag, wishes, s)) {
				away(bag, empty, wishes, s);
			}
		}
	}

	private static <T> boolean right(List<T> bag, List<@Nullable Predicate<T>> wishes, int slot) {
		Predicate<T> w = slot < WIDE ? wishes.get(slot) : null;
		return w != null && w.test(bag.get(slot));
	}

	/** From behind the bar first, then from slots where it is not what they are for; -1 for none. */
	private static <T> int find(List<T> bag, List<@Nullable Predicate<T>> wishes, Predicate<T> wish, int from) {
		for (int k = 0; k < bag.size(); k++) {
			int i = (k + WIDE) % bag.size();

			if (i >= from && wish.test(bag.get(i)) && !right(bag, wishes, i)) {
				return i;
			}
		}

		return -1;
	}

	/** Behind the bar, or else into a slot of it that is for nothing. */
	private static <T> void away(List<T> bag, Predicate<T> empty, List<@Nullable Predicate<T>> wishes, int slot) {
		for (int i = WIDE; i < bag.size(); i++) {
			if (empty.test(bag.get(i))) {
				Collections.swap(bag, slot, i);
				return;
			}
		}

		for (int i = 0; i < WIDE && wishes.get(slot) != null; i++) {
			if (empty.test(bag.get(i)) && wishes.get(i) == null) {
				Collections.swap(bag, slot, i);
				return;
			}
		}
	}

	/**
	 * Fills a kept slot that has run out, and takes out of it what it is not for, unless the player has
	 * that in hand. True if anything changed.
	 */
	static <T> boolean tidy(List<T> bag, Predicate<T> empty, List<@Nullable Predicate<T>> wishes, int hand) {
		boolean changed = false;

		for (int s = 0; s < WIDE; s++) {
			boolean out = empty.test(bag.get(s));

			if (wishes.get(s) == null || right(bag, wishes, s) || !out && s == hand) {
				continue;
			}

			T was = bag.get(s);
			int from = find(bag, wishes, wishes.get(s), WIDE);

			if (from >= 0) {
				Collections.swap(bag, s, from);
			} else if (!out) {
				away(bag, empty, wishes, s);
			}

			changed |= bag.get(s) != was;
		}

		return changed;
	}
}
