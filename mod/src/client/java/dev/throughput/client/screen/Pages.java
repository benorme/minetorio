package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.world.item.Items;

/**
 * Pages that go with what the core reports rather than with a class of machine:
 * whatever is wired has a page for its signals, whatever robots serve one for
 * their network. Lives as long as its screen.
 */
final class Pages {
	private final CircuitPage circuit;
	private final NetworkPage network;
	private final ResearchPage research;

	Pages(SimScreen screen) {
		this.circuit = new CircuitPage(screen);
		this.network = new NetworkPage();
		this.research = new ResearchPage();
	}

	List<SimScreen.Page> of(EntityDetail d) {
		List<SimScreen.Page> out = new ArrayList<>();

		if (d.has(Part.RESEARCH)) {
			out.add(new SimScreen.Page("Research", Icons.own(Items.EXPERIENCE_BOTTLE), true, this.research::build));
		}

		if (d.has(Part.CONTROL) || d.has(Part.SIGNALS)) {
			out.add(new SimScreen.Page("Circuit", Icons.own(Items.REDSTONE), true, this.circuit::build));
		}

		if (d.has(Part.LOGISTIC_NETWORK)) {
			out.add(new SimScreen.Page("Network", Icons.own(Items.ALLAY_SPAWN_EGG), true, this.network::build));
		}

		return out;
	}
}
