package dev.throughput;

import java.nio.file.Path;
import java.util.stream.Collectors;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.loader.api.ModContainer;
import net.fabricmc.loader.api.entrypoint.PreLaunchEntrypoint;
import net.fabricmc.loader.api.metadata.ModOrigin;
import net.fabricmc.loader.impl.FormattedException;
import net.fabricmc.loader.impl.gui.FabricGuiEntry;
import org.slf4j.LoggerFactory;

/**
 * The file of before the mod got its name, still in the mods folder: to the loader these are two mods, and both would register
 * the same. It could be told to refuse that by itself, but then its advice is to replace this one, which is wrong.
 */
public final class BesideOld implements PreLaunchEntrypoint {
	@Override
	public void onPreLaunch() {
		if (OldName.ID.equals(Throughput.MOD_ID)) {
			return;
		}

		FabricLoader.getInstance().getModContainer(OldName.ID).ifPresent(old -> {
			String text = sentence(place(old));
			LoggerFactory.getLogger("Throughput").error(text);
			RuntimeException e = new RuntimeException(text);

			try {
				FormattedException shown = new FormattedException("There are two files of the same mod in your mods folder", text);
				// Where in the code this was noticed helps nobody who reads it.
				shown.setStackTrace(new StackTraceElement[0]);
				FabricGuiEntry.displayError(shown.getMainText(), shown, true);
			} catch (LinkageError changed) {
				e.addSuppressed(changed);
			}

			// If the loader's window is not to be had, the start ends with the same words.
			throw e;
		});
	}

	static String sentence(String file) {
		return "Throughput was called " + OldName.WRITTEN + " until now, and the file from then is still there. Take this one out and start the game again:\n" + file
				+ "\nWorlds, keys and settings from before are read by the new one.";
	}

	private static String place(ModContainer old) {
		return old.getOrigin().getKind() != ModOrigin.Kind.PATH ? old.getOrigin().toString()
				: old.getOrigin().getPaths().stream().map(Path::toString).collect(Collectors.joining(", "));
	}
}
