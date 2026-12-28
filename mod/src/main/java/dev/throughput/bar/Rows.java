package dev.throughput.bar;

import com.mojang.serialization.Codec;
import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentSyncPredicate;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.minecraft.core.component.DataComponentPatch;
import net.minecraft.core.component.DataComponents;
import net.minecraft.nbt.NbtOps;
import net.minecraft.nbt.Tag;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.resources.RegistryOps;
import net.minecraft.core.HolderLookup;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import org.jspecify.annotations.Nullable;

/**
 * The rows of a player's toolbar: what each place is for. The things themselves are always in the game's own nine slots and
 * the bag, and nothing here holds any. Stays with the player, through death too, and only they are told of it. Unchanging: a
 * change makes a new one. See {@code docs/TOOLBAR.md}.
 *
 * @param hand the row that lies in the game's own nine slots
 * @param above the row shown over it, or -1
 * @param stuck slots of the row in hand, as bits, holding what found no room elsewhere and is not of that row
 */
@SuppressWarnings("UnstableApiUsage")
public record Rows(int hand, int above, int stuck, List<Place> places) {
	public static final int WIDE = Bag.WIDE;
	public static final int COUNT = 10;
	/** A thing with more data than this many bytes (a box full of books) is remembered without them. */
	private static final int LARGE = 2048;

	/**
	 * @param set whether the player said so. If not, it is what lay there when the row was put away, or what of the factory's was
	 *        used up there; of the row in hand there is none of that kind but where the thing is missing
	 * @param mark if the thing is remembered without its data, their hash; else 0
	 */
	public record Place(int at, ItemStackTemplate thing, boolean set, int mark) {
		static final Codec<Place> CODEC = RecordCodecBuilder.create(i -> i.group(Codec.intRange(0, WIDE * COUNT - 1).fieldOf("at").forGetter(Place::at),
				ItemStackTemplate.CODEC.fieldOf("thing").forGetter(Place::thing), Codec.BOOL.optionalFieldOf("set", false).forGetter(Place::set),
				Codec.INT.optionalFieldOf("mark", 0).forGetter(Place::mark)).apply(i, Place::new));

		public static Place of(int at, ItemStackTemplate thing, boolean set, HolderLookup.Provider registries) {
			if (!thing.components().isEmpty()) {
				Tag all = ItemStackTemplate.CODEC.encodeStart(RegistryOps.create(NbtOps.INSTANCE, registries), thing).result().orElse(null);

				if (all == null || all.sizeInBytes() > LARGE) {
					int hash = thing.components().hashCode();
					return new Place(at, new ItemStackTemplate(thing.item(), thing.count(), DataComponentPatch.EMPTY), set, hash == 0 ? 1 : hash);
				}
			}

			return new Place(at, thing, set, 0);
		}

		public int row() {
			return this.at / WIDE;
		}

		public int slot() {
			return this.at % WIDE;
		}

		/** One of {@link Bag#NO}, {@link Bag#LIKE} and {@link Bag#SAME}. Of what wears out, any will do, and of bags whatever is in them. */
		int fit(ItemStack stack) {
			if (stack.isEmpty() || !stack.typeHolder().equals(this.thing.item())) {
				return Bag.NO;
			}

			DataComponentPatch data = stack.getComponentsPatch();

			if (this.mark != 0) {
				return data.hashCode() == this.mark ? Bag.SAME : Bag.LIKE;
			}

			if (data.equals(this.thing.components())) {
				return Bag.SAME;
			}

			if (stack.isDamageableItem()) {
				return data.forget(t -> t == DataComponents.DAMAGE).equals(this.thing.components().forget(t -> t == DataComponents.DAMAGE)) ? Bag.SAME : Bag.LIKE;
			}

			return stack.get(DataComponents.BUNDLE_CONTENTS) != null ? Bag.LIKE : Bag.NO;
		}

		public boolean takes(ItemStack stack) {
			return fit(stack) > Bag.NO;
		}
	}

	public static final Rows NONE = new Rows(0, -1, 0, List.of());
	/** A thing of a mod that is no longer there takes only its own place with it. */
	private static final Codec<List<Place>> KNOWN = Codec.withAlternative(Place.CODEC.xmap(Optional::of, Optional::orElseThrow), MapCodec.unitCodec(Optional.<Place>empty())).listOf()
			.xmap(all -> all.stream().flatMap(Optional::stream).toList(), all -> all.stream().map(Optional::of).toList());
	public static final Codec<Rows> CODEC = RecordCodecBuilder.create(i -> i.group(Codec.intRange(0, COUNT - 1).optionalFieldOf("hand", 0).forGetter(Rows::hand),
			Codec.intRange(-1, COUNT - 1).optionalFieldOf("above", -1).forGetter(Rows::above), Codec.intRange(0, (1 << WIDE) - 1).optionalFieldOf("stuck", 0).forGetter(Rows::stuck),
			KNOWN.optionalFieldOf("places", List.of()).forGetter(Rows::places)).apply(i, Rows::new));
	public static final AttachmentType<Rows> TYPE = AttachmentRegistry.create(Throughput.id("toolbar"),
			b -> b.persistent(CODEC).copyOnDeath().syncWith(ByteBufCodecs.fromCodecWithRegistries(CODEC), AttachmentSyncPredicate.targetOnly(), 1 << 19));

	public @Nullable Place place(int row, int slot) {
		for (Place p : this.places) {
			if (p.at == row * WIDE + slot) {
				return p;
			}
		}

		return null;
	}

	/** What the slots of a row are for; null where one is for nothing in particular. */
	public List<@Nullable Place> row(int row) {
		Place[] out = new Place[WIDE];

		for (Place p : this.places) {
			if (p.row() == row) {
				out[p.slot()] = p;
			}
		}

		return Collections.unmodifiableList(java.util.Arrays.asList(out));
	}

	Rows with(Place place) {
		List<Place> all = new ArrayList<>(this.places);
		all.removeIf(p -> p.at == place.at);
		all.add(place);
		return new Rows(this.hand, this.above, this.stuck, List.copyOf(all));
	}

	Rows without(int at) {
		return this.places.stream().noneMatch(p -> p.at == at) ? this
				: new Rows(this.hand, this.above, this.stuck, this.places.stream().filter(p -> p.at != at).toList());
	}

	Rows stuck(int slots) {
		return new Rows(this.hand, this.above, slots, this.places);
	}

	/** Shows {@code row} over the one in hand; -1 for none. */
	Rows over(int row) {
		return new Rows(this.hand, row < 0 || row >= COUNT || row == this.hand ? -1 : row, this.stuck, this.places);
	}

	/** With another row in hand. If it was the one above, they change places, so that two different ones are shown. */
	Rows take(int row) {
		return new Rows(row, this.above == row ? this.hand : this.above, 0, this.places);
	}
}
