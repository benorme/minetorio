package dev.throughput.client.saves;

import com.mojang.blaze3d.platform.NativeImage;
import dev.throughput.Throughput;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Callable;
import javax.imageio.ImageIO;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.FaviconTexture;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Util;
import org.jspecify.annotations.Nullable;

/** Small square pictures of saves and worlds, read aside and shown once they are there. Client thread. */
public final class Thumbs implements AutoCloseable {
	private static final int SIDE = 64;
	private final Map<String, FaviconTexture> shown = new HashMap<>();
	private boolean closed;

	/** The picture in a save, or null while there is none. */
	public @Nullable Identifier of(FactorioSave save) {
		return get("save/" + save.name() + "/" + save.played(), save::picture);
	}

	/** The picture Minecraft took of a world, or null while there is none. */
	public @Nullable Identifier of(Saves.Copied world) {
		Path icon = world.icon();
		return get("world/" + world.id(), () -> Files.isRegularFile(icon) ? Files.readAllBytes(icon) : new byte[0]);
	}

	private @Nullable Identifier get(String key, Callable<byte[]> bytes) {
		FaviconTexture t = this.shown.get(key);

		if (t == null) {
			Minecraft mc = Minecraft.getInstance();
			FaviconTexture made = FaviconTexture.forServer(mc.getTextureManager(), "throughput/" + key);
			this.shown.put(key, t = made);
			Util.ioPool().execute(() -> {
				try {
					NativeImage image = square(bytes.call());

					if (image != null) {
						mc.execute(() -> {
							if (this.closed) {
								image.close();
							} else {
								made.upload(image);
							}
						});
					}
				} catch (Exception e) {
					Throughput.LOG.debug("No picture for {}", key, e);
				}
			});
		}

		return t.textureLocation().getPath().startsWith("textures/misc/") ? null : t.textureLocation();
	}

	private static @Nullable NativeImage square(byte[] bytes) throws IOException {
		BufferedImage in = bytes.length == 0 ? null : ImageIO.read(new ByteArrayInputStream(bytes));

		if (in == null) {
			return null;
		}

		int side = Math.min(in.getWidth(), in.getHeight());
		int x = (in.getWidth() - side) / 2;
		int y = (in.getHeight() - side) / 2;

		// Half by half, or most of the picture would be left out.
		while (true) {
			int next = Math.max(SIDE, side / 2);
			BufferedImage out = new BufferedImage(next, next, BufferedImage.TYPE_INT_ARGB);
			Graphics2D g = out.createGraphics();
			g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
			g.drawImage(in, 0, 0, next, next, x, y, x + side, y + side, null);
			g.dispose();
			in = out;
			side = next;
			x = y = 0;

			if (next == SIDE) {
				break;
			}
		}

		NativeImage image = new NativeImage(SIDE, SIDE, false);

		for (int i = 0; i < SIDE * SIDE; i++) {
			image.setPixel(i % SIDE, i / SIDE, in.getRGB(i % SIDE, i / SIDE));
		}

		return image;
	}

	@Override
	public void close() {
		this.closed = true;
		this.shown.values().forEach(FaviconTexture::close);
		this.shown.clear();
	}
}
