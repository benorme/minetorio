package dev.throughput.client.saves;

import dev.throughput.Throughput;
import dev.throughput.client.screen.SavesScreen;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Util;
import org.jspecify.annotations.Nullable;

/** The saves in Factorio's folder and the worlds that are copies of some, as last looked at. Client thread, but for the looking. */
public final class Saves {
	/** A world here that is a copy of a save. {@code id} is its folder. */
	public record Copied(String id, WorldKind kind, long touched, Path icon) {
	}

	/** Of the message that a copy is ready. */
	public static final SystemToast.SystemToastId TOLD = new SystemToast.SystemToastId();
	private static List<FactorioSave> theirs = List.of();
	private static List<Copied> ours = List.of();
	private static @Nullable CompletableFuture<Void> looking;
	private static @Nullable String wrong;
	private static @Nullable CopyJob job;

	private Saves() {
	}

	public static List<FactorioSave> theirs() {
		return theirs;
	}

	public static List<Copied> ours() {
		return ours;
	}

	/** The last copying there was, running or not; null if there was none or it has been put away. */
	public static @Nullable CopyJob job() {
		return job;
	}

	public static void job(@Nullable CopyJob j) {
		job = j;
	}

	/** Sets a copying going that goes on whatever the player does meanwhile. */
	public static void start(Copying c) {
		job = c;
		c.start(j -> Minecraft.getInstance().execute(() -> ended(Minecraft.getInstance(), j)));
	}

	/** Whoever has gone on to something else is told that it is ready, or that it went wrong. */
	private static void ended(Minecraft mc, CopyJob j) {
		if (j.save != null && j.end() != CopyJob.End.STOPPED && !(mc.gui.screen() instanceof SavesScreen)) {
			String how = "throughput.saves." + (j.end() == CopyJob.End.DONE ? "ready" : "failed");
			SystemToast.add(mc.gui.toastManager(), TOLD, Component.translatable(how, j.save), Component.translatable(how + ".about"));
		}
	}

	/** The game is about to end. */
	public static void stopping() {
		if (job instanceof Copying c && c.end() == null) {
			c.cancelAndWait();
		}
	}

	/** Why the saves cannot be seen, or null. */
	public static @Nullable String wrong() {
		return wrong;
	}

	public static boolean looking() {
		return looking != null && !looking.isDone();
	}

	/** The newest copy of a save. Those of another folder with the same name cannot be told apart. */
	public static Optional<Copied> copy(FactorioSave save) {
		return ours.stream().filter(c -> save.name().equals(c.kind.save())).max(Comparator.comparingLong(c -> c.kind.copied()));
	}

	/** Whether a save has been played on in Factorio since it was copied. Some disks keep times to two seconds only. */
	public static boolean newer(FactorioSave save, Copied copy) {
		return save.played() > copy.kind.played() + 2000;
	}

	/** Looks again, aside. */
	public static void look() {
		Minecraft mc = Minecraft.getInstance();
		Path worlds = mc.getLevelSource().getBaseDir();
		Path folder = Factorio.get().saves();
		looking = CompletableFuture.runAsync(() -> {
			List<FactorioSave> t = List.of();
			String w = null;

			try {
				t = folder == null ? List.of() : FactorioSave.in(folder);
			} catch (IOException e) {
				Throughput.LOG.warn("Could not look into Factorio's folder of saves", e);
				w = String.valueOf(e.getMessage());
			}

			List<FactorioSave> found = t;
			List<Copied> o = copied(worlds);
			String why = w;
			mc.execute(() -> {
				theirs = found;
				ours = o;
				wrong = why;
			});
		}, Util.ioPool());
	}

	private static List<Copied> copied(Path worlds) {
		List<Copied> out = new ArrayList<>();

		try (DirectoryStream<Path> all = Files.newDirectoryStream(worlds, Files::isDirectory)) {
			for (Path p : all) {
				Path level = p.resolve("level.dat");
				WorldKind kind = WorldKind.read(p);

				if (kind.kind() == WorldKind.Kind.SAVE && Files.isRegularFile(level)) {
					out.add(new Copied(p.getFileName().toString(), kind, Files.getLastModifiedTime(level).toMillis(), p.resolve("icon.png")));
				}
			}
		} catch (IOException e) {
			Throughput.LOG.warn("Could not look into the folder of worlds", e);
		}

		out.sort(Comparator.comparingLong(Copied::touched).reversed());
		return out;
	}
}
