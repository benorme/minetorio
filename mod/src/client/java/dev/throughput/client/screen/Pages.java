package dev.throughput.client.screen;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import java.util.ArrayList;
import java.util.List;

/**
 * Pages that go with what the core reports rather than with a class of machine:
 * whatever is wired has a page for its signals, whatever is on a power network
 * one for that. Lives as long as its screen.
 */
final class Pages {
	private final CircuitPage circuit;
	private final NetworkPage network;
	private final PowerPage power;
	private final ResearchPage research;

	Pages(SimScreen screen) {
		this.circuit = new CircuitPage(screen);
		this.network = new NetworkPage();
		this.power = new PowerPage();
		this.research = new ResearchPage();
	}

	List<SimScreen.Page> of(EntityDetail d) {
		List<SimScreen.Page> out = new ArrayList<>();

		if (d.has(Part.RESEARCH)) {
			out.add(new SimScreen.Page("Research", true, this.research::build));
		}

		if (d.has(Part.CONTROL) || d.has(Part.SIGNALS)) {
			out.add(new SimScreen.Page("Circuit", true, this.circuit::build));
		}

		if (d.has(Part.LOGISTIC_NETWORK)) {
			out.add(new SimScreen.Page("Network", true, this.network::build));
		}

		if (d.fact(Layout.FACT_NETWORK, -1) >= 0) {
			out.add(new SimScreen.Page("Power", true, this.power::build));
		}

		return out;
	}
}
