package dev.throughput.client.saves;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import net.minecraft.core.RegistryAccess;
import net.minecraft.world.level.gamerules.GameRules;
import net.minecraft.world.level.storage.LevelDataAndDimensions;
import net.minecraft.world.level.storage.LevelStorageSource;
import org.jspecify.annotations.Nullable;

/** Writes a new world as Minecraft would, into a folder that is not among its worlds yet. Its land is made when it is first opened. */
public final class Land {
	private Land() {
	}

	/** @param packs a folder with the data packs that were chosen for it, if any */
	public static void write(Path folder, RegistryAccess registries, LevelDataAndDimensions.WorldDataAndGenSettings data, @Nullable GameRules rules, @Nullable Path packs) throws IOException {
		try (LevelStorageSource.LevelStorageAccess to = LevelStorageSource.createDefault(folder.getParent()).createAccess(folder.getFileName().toString())) {
			to.saveDataTag(data.data());
			LevelStorageSource.writeWorldGenSettings(registries, folder, data.genSettings());

			if (rules != null) {
				LevelStorageSource.writeGameRules(data.data(), folder, rules);
			}

			if (packs != null) {
				copy(packs, folder.resolve("datapacks"));
			}
		}

		Files.deleteIfExists(folder.resolve("session.lock"));
	}

	private static void copy(Path from, Path to) throws IOException {
		try (Stream<Path> all = Files.walk(from)) {
			for (Path p : (Iterable<Path>) all::iterator) {
				Path there = to.resolve(from.relativize(p).toString());

				if (Files.isDirectory(p)) {
					Files.createDirectories(there);
				} else {
					Files.copy(p, there);
				}
			}
		}
	}
}
