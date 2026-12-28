package dev.throughput.client.map;

import dev.throughput.Throughput;
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Properties;
import net.fabricmc.loader.api.FabricLoader;

/** What a player has chosen for the small map, kept from one session to the next. Client thread. */
final class Settings {
	private static final Path FILE = FabricLoader.getInstance().getConfigDir().resolve("throughput-map.properties");
	/** Whoever has one of these has a map in that corner already. */
	private static final List<String> OTHERS = List.of("xaerominimap", "xaerominimapfair", "journeymap", "voxelmap", "ftbchunks");
	private static final Properties ALL = read();

	private Settings() {
	}

	private static Properties read() {
		Properties p = new Properties();
		p.setProperty("shown", Boolean.toString(OTHERS.stream().noneMatch(FabricLoader.getInstance()::isModLoaded)));
		p.setProperty("zoom", "1");

		if (Files.exists(FILE)) {
			try (Reader in = Files.newBufferedReader(FILE)) {
				p.load(in);
			} catch (IOException | IllegalArgumentException e) {
				Throughput.LOG.warn("The settings of the small map cannot be read", e);
			}
		}

		return p;
	}

	private static void set(String what, String to) {
		if (to.equals(ALL.setProperty(what, to))) {
			return;
		}

		try (Writer out = Files.newBufferedWriter(FILE)) {
			ALL.store(out, null);
		} catch (IOException e) {
			Throughput.LOG.warn("The settings of the small map cannot be kept", e);
		}
	}

	static boolean map() {
		return Boolean.parseBoolean(ALL.getProperty("shown"));
	}

	static void map(boolean shown) {
		set("shown", Boolean.toString(shown));
	}

	/** Times the pixels of a tile are doubled. */
	static int zoom() {
		String s = ALL.getProperty("zoom");
		return s.matches("[0-2]") ? Integer.parseInt(s) : 1;
	}

	static void zoom(int to) {
		set("zoom", Integer.toString(to));
	}
}
