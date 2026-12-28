package dev.throughput;

import com.google.gson.Gson;
import com.google.gson.JsonParseException;
import com.google.gson.reflect.TypeToken;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Supplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;

/**
 * Display names of sim things. They come from the export the player made of
 * their own game, are kept beside the world that was made from it, and never
 * ship with the mod. Without them, a prototype's own name is made readable.
 */
public final class Names {
	public enum Kind {
		ITEM, ENTITY, FLUID, RECIPE, TECHNOLOGY, QUALITY, VIRTUAL_SIGNAL, SPACE_LOCATION, ASTEROID_CHUNK, ITEM_GROUP;

		public String key() {
			return name().toLowerCase(Locale.ROOT).replace('_', '-');
		}
	}

	/** Markup such as {@code [entity=...]} and {@code [color=red]}. */
	private static final Pattern MARKUP = Pattern.compile("\\[/?[a-z-]+(=[^\\]]*)?\\]");
	private static final Pattern LEVEL = Pattern.compile("(.+)-(\\d+)");
	private static volatile Map<String, Map<String, String>> table = Map.of();

	private Names() {
	}

	/** Reads a table, or forgets the last one if the file is not there. */
	public static void load(Path file) {
		table = read(file);
	}

	/** The table in a file as it is kept beside a world, without a change to the one that is in use. */
	public static String of(Path file) {
		return new Gson().toJson(read(file));
	}

	private static Map<String, Map<String, String>> read(Path file) {
		Map<String, Map<String, String>> read = Map.of();

		if (Files.isRegularFile(file)) {
			try {
				read = new Gson().fromJson(Files.readString(file), new TypeToken<Map<String, Map<String, String>>>() {
				}.getType());
			} catch (IOException | JsonParseException e) {
				Throughput.LOG.error("Could not read names from {}", file, e);
			}
		}

		Map<String, Map<String, String>> kept = new HashMap<>();

		for (Kind k : Kind.values()) {
			kept.put(k.key(), read == null ? Map.of() : read.getOrDefault(k.key(), Map.of()));
		}

		return kept;
	}

	/** The table as it is now, to be written beside a world, so that it outlives the export. */
	public static Supplier<String> saved() {
		Map<String, Map<String, String>> now = table;
		return () -> new Gson().toJson(now);
	}

	/** What these are called now. */
	public static Map<String, String> some(Kind kind, List<String> names) {
		return names.stream().collect(Collectors.toMap(n -> n, n -> of(kind, n).getString(), (a, b) -> a));
	}

	/** On a computer without the factory: what its server says things are called, and nothing once one has left. */
	public static void lend(Map<String, Map<String, String>> names) {
		table = Map.copyOf(names);
	}

	private static String find(Kind kind, String name) {
		return table.getOrDefault(kind.key(), Map.of()).get(name);
	}

	public static Component of(Kind kind, String prototype) {
		String found = find(kind, prototype);

		// Many things are named only as what they place, or what they make.
		for (Kind other : new Kind[] {Kind.ITEM, Kind.ENTITY, Kind.FLUID}) {
			found = found == null && kind != Kind.QUALITY && kind != Kind.TECHNOLOGY && kind != Kind.ITEM_GROUP ? find(other, prototype) : found;
		}

		Matcher level = LEVEL.matcher(prototype);

		if (found == null && kind == Kind.TECHNOLOGY && level.matches() && find(kind, level.group(1)) != null) {
			found = find(kind, level.group(1)) + " " + level.group(2);
		}

		return Component.literal(found == null ? readable(prototype) : MARKUP.matcher(found).replaceAll("").strip());
	}

	/** What a surface is called: a planet by its own name, a level of one of the game's worlds as the game calls that world. */
	public static Component surface(String name) {
		Matcher m = Surfaces.SHEET.matcher(name);

		if (!m.matches()) {
			return of(Kind.SPACE_LOCATION, name);
		}

		Identifier world = Identifier.tryParse(m.group(1));

		if (world == null) {
			return Component.literal(readable(m.group(1)));
		}

		// The game has no list of such names, but the words stand elsewhere. Mods that name theirs do it like the last.
		String key = switch (world.toString()) {
		case "minecraft:overworld" -> "flat_world_preset.minecraft.overworld";
		case "minecraft:the_nether" -> "advancements.nether.root.title";
		case "minecraft:the_end" -> "biome.minecraft.the_end";
		default -> world.toLanguageKey("dimension");
		};
		return Component.translatableWithFallback(key, readable(world.getPath()));
	}

	private static String readable(String prototype) {
		return Arrays.stream(prototype.split("[-_ /]+")).filter(w -> !w.isEmpty())
				.map(w -> Character.toUpperCase(w.charAt(0)) + w.substring(1)).collect(Collectors.joining(" "));
	}
}
