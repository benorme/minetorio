package dev.throughput;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStack;
import org.jspecify.annotations.Nullable;

/**
 * The factory's things as a player looks for them: in the groups, rows and order that the original's own lists have by the rules of
 * this world, without what those lists hide. All of it is names, so that whoever joins from another computer can be told it.
 */
public record Goods(List<Group> groups, List<Quality> qualities) {
	/** {@code name} is the prototype's, or empty where the rules know of no groups. A row is of one kind, however long. */
	public record Group(String name, List<List<String>> rows) {
		public Component title() {
			return this.name.isEmpty() ? Component.translatable("itemGroup.throughput") : Names.of(Names.Kind.ITEM_GROUP, this.name);
		}

		/** What stands on its tab: something one knows the group by, or the first there is. */
		public String sign() {
			String known = SIGNS.get(this.name);
			return known != null && this.rows.stream().anyMatch(r -> r.contains(known)) ? known : this.rows.getFirst().getFirst();
		}
	}

	/** {@code level} is how far above the ordinary one it is. */
	public record Quality(String name, int level) {
	}

	/** Our choice; the original has pictures of its own for its groups. */
	private static final Map<String, String> SIGNS = Map.of("logistics", "transport-belt", "production", "assembling-machine-1", "intermediate-products", "iron-gear-wheel",
			"space", "rocket-silo", "combat", "gun-turret");
	private static final Goods NONE = new Goods(List.of(), List.of());
	/** What the server told whoever plays on another computer. */
	private static volatile Goods told = NONE;

	/** Those of the factory in the world one is in; nothing where there is none. */
	public static Goods now() {
		SimHost host = SimHost.active();
		return host == null ? told : host.goods();
	}

	/** For a player on another computer; null once they have left. */
	public static void tell(@Nullable Goods goods) {
		told = goods == null ? NONE : goods;
	}

	/** Whether another computer has told us something that still holds. */
	public static boolean lent() {
		return told != NONE;
	}

	/** At most {@code most} groups: what comes after those goes into the last one. */
	public static Goods of(Protos p, int most) {
		// Groups and rows are counted over everything in the lists, so there are gaps.
		Map<Integer, Map<Integer, List<String>>> found = new TreeMap<>();
		Map<Integer, String> names = new TreeMap<>();

		for (Protos.Place at : p.places) {
			Protos.ItemProto item = at.kind() == Protos.SignalKind.ITEM ? p.item(at.index()) : null;

			if (item != null && !standIn(item.name())) {
				names.putIfAbsent(at.group(), at.name());
				found.computeIfAbsent(at.group(), g -> new TreeMap<>()).computeIfAbsent(at.row(), r -> new ArrayList<>()).add(item.name());
			}
		}

		if (found.isEmpty()) {
			for (int i = 0; i < p.items.size(); i++) {
				if (!standIn(p.items.get(i).name())) {
					found.computeIfAbsent(0, g -> new TreeMap<>()).computeIfAbsent(kind(p, i), r -> new ArrayList<>()).add(p.items.get(i).name());
				}
			}
		}

		List<Group> groups = new ArrayList<>();

		found.forEach((group, rows) -> {
			List<List<String>> all = new ArrayList<>();
			String name = names.getOrDefault(group, "");

			if (groups.size() == most) {
				Group last = groups.removeLast();
				all.addAll(last.rows);
				name = last.name;
			}

			rows.values().forEach(r -> all.add(List.copyOf(r)));
			groups.add(new Group(name, List.copyOf(all)));
		});

		int base = p.baseQuality < p.qualities.size() ? p.qualities.get(p.baseQuality).level() : 0;
		return new Goods(List.copyOf(groups), p.qualities.stream().filter(q -> !standIn(q.name())).map(q -> new Quality(q.name(), q.level() - base))
				.sorted(Comparator.comparingInt(Quality::level)).toList());
	}

	/** Stand-ins for things a blueprint leaves open or a save no longer knows. */
	private static boolean standIn(String name) {
		return name.startsWith("parameter-") || name.contains("-unknown");
	}

	/** What is alike stands together; what does nothing yet comes after it, and what cannot be placed last. */
	private static int kind(Protos p, int item) {
		Protos.EntityProto e = p.entity(p.items.get(item).places());
		return e == null ? Integer.MAX_VALUE : e.entityClass() == Layout.CLASS_INERT ? Integer.MAX_VALUE - 1 : e.entityClass();
	}

	/** All there are, in that order. */
	public List<String> all() {
		return this.groups.stream().flatMap(g -> g.rows.stream()).flatMap(List::stream).toList();
	}

	/** Those in whose name every word typed is found; the one called just that comes first, then what begins like it. */
	public static <T> List<T> find(List<T> all, String typed, Function<T, String> name) {
		String wanted = typed.strip().toLowerCase(Locale.ROOT);

		if (wanted.isEmpty()) {
			return all;
		}

		List<String> words = List.of(wanted.split("\\s+"));
		return all.stream().filter(t -> words.stream().allMatch(name.apply(t).toLowerCase(Locale.ROOT)::contains)).sorted(Comparator.comparingInt(t -> {
			String n = name.apply(t).toLowerCase(Locale.ROOT);
			return n.equals(wanted) ? 0 : n.startsWith(wanted) ? 1 : 2;
		})).toList();
	}

	/** One of that thing in one of {@link #qualities}, or in the ordinary one if there is none of that number. */
	public ItemStack one(String item, int quality) {
		boolean plain = quality < 0 || quality >= this.qualities.size() || this.qualities.get(quality).level == 0;
		return Throughput.stack(item, plain ? null : this.qualities.get(quality).name, 1);
	}

	/** How far above the ordinary a thing is that one holds. */
	public int level(ItemStack stack) {
		String quality = stack.get(Throughput.SIM_QUALITY);
		return quality == null ? 0 : this.qualities.stream().filter(q -> q.name.equals(quality)).mapToInt(Quality::level).findFirst().orElse(1);
	}
}
