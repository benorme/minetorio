package dev.throughput;

import java.util.Arrays;
import java.util.stream.Collectors;
import net.minecraft.network.chat.Component;

/** Display names of sim things. */
public final class Names {
	private Names() {
	}

	/**
	 * A readable name for a prototype. This is the one place names are made: the
	 * importer's locale table will be looked up here first.
	 */
	public static Component of(String prototype) {
		return Component.literal(Arrays.stream(prototype.split("[-_ ]+")).filter(w -> !w.isEmpty())
				.map(w -> Character.toUpperCase(w.charAt(0)) + w.substring(1)).collect(Collectors.joining(" ")));
	}
}
