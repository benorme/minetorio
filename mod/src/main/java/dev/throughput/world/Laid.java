package dev.throughput.world;

import java.util.Set;
import org.jspecify.annotations.Nullable;

/**
 * Tiles that were put down: floors, made ground and soils. They have art of their
 * own, which is laid by what is beside them, so the world has one block for all.
 */
public final class Laid {
	/** Names of their art, which is that of the item that lays them. */
	private static final Set<String> ART = Set.of("concrete", "hazard-concrete", "refined-concrete", "refined-hazard-concrete", "landfill", "foundation", "ice-platform",
			"space-platform-foundation", "artificial-yumako-soil", "overgrowth-yumako-soil", "artificial-jellynut-soil", "overgrowth-jellynut-soil");
	/** After the name of a hazard floor whose stripes lean the other way. */
	public static final String RIGHT = "/right";

	private Laid() {
	}

	/** The art of a tile, or null if it is natural. */
	public static @Nullable String art(String tile) {
		String name = tile.startsWith("frozen-") ? tile.substring(7) : tile;

		if (name.equals("stone-path")) {
			return "stone-brick";
		} else if (name.endsWith("-refined-concrete")) {
			// The painted ones; they have no art of their own yet.
			return "refined-concrete";
		} else if (name.endsWith("hazard-concrete-left")) {
			return name.substring(0, name.length() - 5);
		} else if (name.endsWith("hazard-concrete-right")) {
			return name.substring(0, name.length() - 6) + RIGHT;
		}

		return ART.contains(name) ? name : null;
	}
}
