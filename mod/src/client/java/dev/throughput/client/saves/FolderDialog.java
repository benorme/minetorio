package dev.throughput.client.saves;

import dev.throughput.Throughput;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import org.jspecify.annotations.Nullable;
import org.lwjgl.sdl.SDLDialog;
import org.lwjgl.sdl.SDLError;
import org.lwjgl.sdl.SDL_DialogFileCallback;
import org.lwjgl.system.MemoryUtil;

/** The computer's own window for choosing a folder. */
public final class FolderDialog {
	/** Held until it has been called, or it would be gone by then. One at a time. */
	private static @Nullable SDL_DialogFileCallback open;

	private FolderDialog() {
	}

	/** Whether one is open. */
	public static boolean isOpen() {
		return open != null;
	}

	/** Client thread, on which the answer comes too, if there is one. */
	public static void open(@Nullable Path start, Consumer<Path> chosen) {
		if (open != null) {
			return;
		}

		Minecraft mc = Minecraft.getInstance();
		open = SDL_DialogFileCallback.create((data, list, filter) -> {
			// On any thread. No list: it went wrong; an empty one: nothing was chosen.
			long first = list == MemoryUtil.NULL ? MemoryUtil.NULL : MemoryUtil.memGetAddress(list);
			String path = first == MemoryUtil.NULL ? null : MemoryUtil.memUTF8(first);

			if (list == MemoryUtil.NULL) {
				Throughput.LOG.warn("No window for choosing a folder: {}", SDLError.SDL_GetError());
			}

			mc.execute(() -> {
				if (open != null) {
					open.free();
					open = null;
				}

				if (path != null) {
					try {
						chosen.accept(Path.of(path));
					} catch (InvalidPathException e) {
						Throughput.LOG.warn("Not a folder: {}", path);
					}
				}
			});
		});
		SDLDialog.SDL_ShowOpenFolderDialog(open, MemoryUtil.NULL, mc.getWindow().handle(), start == null ? null : start.toString(), false);
	}
}
