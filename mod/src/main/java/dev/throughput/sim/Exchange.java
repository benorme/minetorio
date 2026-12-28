package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Surfaces;
import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.jspecify.annotations.Nullable;

/**
 * The goods that are the same thing in Minecraft and in the factory, one for one and both ways. In a player's hands
 * they are Minecraft's, in the factory its own; there is nothing between the two but a chest or a machine.
 */
public final class Exchange {
	private record Pair(String factory, Item minecraft) {
	}

	private static final List<Pair> PAIRS = List.of(new Pair("iron-plate", Items.IRON_INGOT), new Pair("copper-plate", Items.COPPER_INGOT), new Pair("coal", Items.COAL),
			new Pair("stone", Items.COBBLESTONE), new Pair("wood", Items.OAK_LOG), new Pair("iron-ore", Items.RAW_IRON), new Pair("copper-ore", Items.RAW_COPPER));

	private Exchange() {
	}

	/** What a stack is to the factory, or null if it is nothing to it. What a player has renamed is something of its own. */
	public static @Nullable String name(ItemStack stack) {
		String own = stack.isEmpty() ? null : stack.get(Throughput.SIM_ITEM);

		if (own != null || stack.isEmpty() || !stack.getComponentsPatch().isEmpty()) {
			return own;
		}

		for (Pair p : PAIRS) {
			if (stack.is(p.minecraft)) {
				return p.factory;
			}
		}

		return stack.is(ItemTags.LOGS) ? "wood" : null;
	}

	/** Minecraft's form of what the factory calls {@code name}, or null if it has none. */
	public static @Nullable Item minecraft(String name) {
		return PAIRS.stream().filter(p -> p.factory.equals(name)).map(Pair::minecraft).findFirst().orElse(null);
	}

	/**
	 * One of an item as a player there has it in hand. In a factory brought over from elsewhere all is the factory's own, as it
	 * was; everywhere else one lives by Minecraft's rules too, and needs logs for a table and stone for a pickaxe.
	 */
	public static ItemStack one(Protos protos, int item, int quality, ServerLevel level) {
		boolean ours = quality != protos.baseQuality || Surfaces.of(level) >= 0 && !FactoryLand.wild(level);
		Item minecraft = ours ? null : minecraft(protos.item(item).name());
		return minecraft == null ? Throughput.stack(protos, item, quality, 1) : new ItemStack(minecraft);
	}
}
