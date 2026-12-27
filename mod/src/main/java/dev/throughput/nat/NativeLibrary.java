package dev.throughput.nat;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;

/** Finds the bundled core for this platform and unpacks it once per build. */
public final class NativeLibrary {
	private NativeLibrary() {
	}

	/** {@code <os>-<arch>}, the directory name used under {@code natives/}. */
	public static String platform() {
		String os = System.getProperty("os.name").toLowerCase(Locale.ROOT);
		String arch = System.getProperty("os.arch").toLowerCase(Locale.ROOT);
		return (os.contains("mac") ? "macos" : os.contains("win") ? "windows" : "linux")
				+ (arch.equals("aarch64") || arch.equals("arm64") ? "-arm64" : "-x64");
	}

	private static String fileName(String platform) {
		return platform.startsWith("macos") ? "libtp_ffi.dylib" : platform.startsWith("windows") ? "tp_ffi.dll" : "libtp_ffi.so";
	}

	/** Extracts to a path keyed by content hash, so versions never collide. */
	public static Path extract(Path cacheDir) throws IOException {
		String platform = platform();
		String file = fileName(platform);
		byte[] bytes;

		try (InputStream in = NativeLibrary.class.getResourceAsStream("/natives/" + platform + "/" + file)) {
			if (in == null) {
				throw new IOException("This build of Throughput has no native core for " + platform);
			}

			bytes = in.readAllBytes();
		}

		String hash;

		try {
			hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes), 0, 8);
		} catch (NoSuchAlgorithmException e) {
			throw new AssertionError(e);
		}

		Path out = cacheDir.resolve(platform).resolve(hash).resolve(file);

		if (!Files.exists(out)) {
			Files.createDirectories(out.getParent());
			Path tmp = Files.createTempFile(out.getParent(), "extract", ".tmp");
			Files.write(tmp, bytes);

			try {
				Files.move(tmp, out, StandardCopyOption.ATOMIC_MOVE);
			} catch (AtomicMoveNotSupportedException e) {
				Files.move(tmp, out, StandardCopyOption.REPLACE_EXISTING);
			}
		}

		return out;
	}
}
