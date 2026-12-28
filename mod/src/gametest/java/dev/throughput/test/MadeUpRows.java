package dev.throughput.test;

import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.Herd;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.Minecraft;

/** The heads of demolishers, one of each size, which the core does not have yet: each winds its way round a tile. */
final class MadeUpRows implements Herd.Source {
	private static final String[] SORTS = {"small-demolisher", "medium-demolisher", "big-demolisher"};
	private static final double[] RADIUS = {9, 17, 28};
	/** In the core's units to a tick; about three times what one goes when it is not after anything. */
	private static final int PACE = 14;

	private final int tileX;
	private final int tileZ;
	private final int[] protos = new int[SORTS.length];

	MadeUpRows(int tileX, int tileZ) {
		this.tileX = tileX;
		this.tileZ = tileZ;
	}

	private static long now() {
		ThroughputClient.View view = ThroughputClient.view(Minecraft.getInstance().level);
		return view == null ? 0 : view.sim().frame().tick();
	}

	@Override
	public int version(int cx, int cz) {
		return (int) now();
	}

	@Override
	public List<SectionFrame.Creature> in(int cx, int cz) {
		List<SectionFrame.Creature> out = new ArrayList<>();
		ThroughputClient.View view = ThroughputClient.view(Minecraft.getInstance().level);

		for (int i = 0; view != null && i < SORTS.length; i++) {
			double at = now() * (double) PACE / Layout.FX / RADIUS[i];
			// Not quite a ring, so that the row bends both ways.
			double r = RADIUS[i] * (1 + 0.12 * Math.sin(5 * at));
			double dr = RADIUS[i] * 0.6 * Math.cos(5 * at);
			double dx = dr * Math.sin(at) + r * Math.cos(at);
			double dz = -dr * Math.cos(at) + r * Math.sin(at);
			double way = Math.hypot(dx, dz);
			int x = (int) Math.round((this.tileX + r * Math.sin(at)) * Layout.FX);
			int z = (int) Math.round((this.tileZ - r * Math.cos(at)) * Layout.FX);

			if (x >> 13 != cx || z >> 13 != cz) {
				continue;
			}

			if (this.protos[i] == 0) {
				for (int p = 0; p < view.sim().entities().size(); p++) {
					this.protos[i] = view.sim().entities().get(p).name().equals(SORTS[i]) ? p : this.protos[i];
				}
			}

			double pace = PACE * way / RADIUS[i];
			out.add(new SectionFrame.Creature(i, 1, this.protos[i], 0, x, z, (int) Math.round(pace * dx / way), (int) Math.round(pace * dz / way),
					(int) (Math.atan2(dx, -dz) / (2 * Math.PI) * 65536) & 0xFFFF, Layout.CREATURE_MARCH, 255, 0, 0));
		}

		return out;
	}
}
