package dev.throughput.client.render;

import java.util.List;
import net.minecraft.client.renderer.texture.Stitcher;
import net.minecraft.client.renderer.texture.StitcherException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/** Keeps the sheet that all pictures of blocks lie on within what the graphics chip takes. */
public final class SheetSize {
	/** Its own, so that this runs without the game. */
	private static final Logger LOG = LoggerFactory.getLogger("Throughput");

	private SheetSize() {
	}

	/**
	 * How much smoothing of faces seen at a slant the sheet can be made ready for, at most what the player has set (1 to 4, 0 for none).
	 * Each step doubles the rim round every picture: with the fourth the game's own pictures alone take a sheet of 16384 by 8192. The
	 * game does not start if they do not fit; so rather a narrower rim, which shows, if at all, as a thin line where a face runs out of sight.
	 */
	public static int smoothing(List<? extends Stitcher.Entry> pictures, int width, int height, int halvings, int wanted) {
		int s = wanted;

		// With 1 there is no rim more than with 0, so that is left to the game.
		while (s > 1 && !fits(pictures, width, height, halvings, s)) {
			s--;
		}

		if (s < wanted) {
			LOG.warn("Not all pictures of blocks fit on a sheet of {} by {} with rims for {}-fold smoothing, so they are for {}-fold", width, height, 1 << wanted, 1 << s);
		}

		return s;
	}

	private static boolean fits(List<? extends Stitcher.Entry> pictures, int width, int height, int halvings, int smoothing) {
		Stitcher<Stitcher.Entry> trial = new Stitcher<>(width, height, halvings, smoothing);
		pictures.forEach(trial::registerSprite);

		try {
			trial.stitch();
			return true;
		} catch (StitcherException e) {
			return false;
		}
	}
}
