package dev.throughput.client.screen;

import dev.throughput.Names;
import dev.throughput.client.SimClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * Puts what the core reports about an entity into words. Labels go by key and
 * numbers by unit, so a fact this has never heard of still shows.
 */
public final class Facts {
	public record Line(String label, String value) {
	}

	private Facts() {
	}

	/** Empty for things that have no state, such as chests. */
	public static String status(EntityDetail d) {
		return switch (d.status()) {
		case Layout.STATUS_NONE -> "";
		case Layout.STATUS_WORKING -> "Working";
		case Layout.STATUS_LOW_POWER -> "Low power";
		case Layout.STATUS_NO_POWER -> "No power";
		case Layout.STATUS_NO_FUEL -> "Out of fuel";
		case Layout.STATUS_NO_TASK -> switch (d.entityClass()) {
		case Layout.CLASS_CRAFTER -> "No recipe";
		case Layout.CLASS_DRILL -> "Nothing left to mine";
		case Layout.CLASS_LAB -> "No research";
		default -> "Nothing to do";
		};
		case Layout.STATUS_WAIT_INPUT -> switch (d.entityClass()) {
		case Layout.CLASS_BOILER -> "Waiting for water";
		case Layout.CLASS_LAB -> "Waiting for packs";
		case Layout.CLASS_CRAFTER -> "Waiting for ingredients";
		default -> "Waiting for items";
		};
		case Layout.STATUS_WAIT_OUTPUT -> "Output full";
		default -> "Status " + d.status();
		};
	}

	/** All but the keys {@code without}. */
	public static List<Line> lines(EntityDetail d, SimClient sim, Protos p, int... without) {
		List<Line> out = new ArrayList<>();
		int wires = 0;
		String fluid = null;

		for (EntityDetail.Fact f : d.facts()) {
			if (Arrays.stream(without).anyMatch(k -> k == f.key())) {
				continue;
			}

			switch (f.key()) {
			// An entity says more than its coordinates; those only serve for bare ground.
			case Layout.FACT_PICKUP_X, Layout.FACT_PICKUP_Z, Layout.FACT_DROP_X, Layout.FACT_DROP_Z -> {
			}
			case Layout.FACT_PICKUP_ENTITY -> out.add(target("Takes from", f, d, Layout.FACT_PICKUP_X, Layout.FACT_PICKUP_Z, sim, p));
			case Layout.FACT_DROP_ENTITY -> out.add(target("Gives to", f, d, Layout.FACT_DROP_X, Layout.FACT_DROP_Z, sim, p));
			case Layout.FACT_FLUID_IN, Layout.FACT_FLUID_OUT -> fluid = value(f, sim, p);
			case Layout.FACT_FLUID_AMOUNT -> out.add(new Line(fluid == null ? "Fluid" : fluid, value(f, sim, p)));
			case Layout.FACT_WIRE -> wires++;
			default -> out.add(new Line(label(f.key()), value(f, sim, p)));
			}
		}

		if (wires > 0) {
			out.add(new Line("Wired to", wires + (wires == 1 ? " pole" : " poles")));
		}

		return out;
	}

	private static Line target(String label, EntityDetail.Fact f, EntityDetail d, int kx, int kz, SimClient sim, Protos p) {
		return new Line(label, f.value() >= 0 ? value(f, sim, p)
				: String.format(Locale.ROOT, "ground %d, %d", Math.floorDiv(d.fact(kx, 0), 256L), Math.floorDiv(d.fact(kz, 0), 256L)));
	}

	private static String label(int key) {
		return switch (key) {
		case Layout.FACT_HAND_SIZE -> "Hand holds";
		case Layout.FACT_SWING_TICKS -> "Swing";
		case Layout.FACT_ORE -> "Ore";
		case Layout.FACT_ORE_LEFT -> "Left in reach";
		case Layout.FACT_RESEARCH -> "Research";
		case Layout.FACT_RESEARCH_PROGRESS -> "Done";
		case Layout.FACT_BELT_ITEMS -> "Items on it";
		case Layout.FACT_BELT_SPEED -> "Speed";
		case Layout.FACT_FUEL_ENERGY -> "Fuel burning";
		case Layout.FACT_CRAFT_ENERGY -> "Fuel a craft";
		case Layout.FACT_NETWORK -> "Network";
		case Layout.FACT_NET_SATISFACTION -> "Satisfied";
		case Layout.FACT_NET_DEMAND -> "Demand";
		case Layout.FACT_NET_SUPPLY -> "Supply";
		case Layout.FACT_NET_STORED -> "Stored";
		case Layout.FACT_NET_CAPACITY -> "Can store";
		case Layout.FACT_CHARGE -> "Charge";
		case Layout.FACT_CHARGE_CAPACITY -> "Holds";
		case Layout.FACT_HAND_LIMIT -> "Hand limit";
		case Layout.FACT_LEAVE_LISTED -> "Filters leave out";
		case Layout.FACT_LANES -> "Takes from";
		case Layout.FACT_IN_SIDE -> "Input first";
		case Layout.FACT_OUT_SIDE -> "Output first";
		case Layout.FACT_SPLIT_FILTER -> "Filter";
		case Layout.FACT_STORE -> "Works on";
		case Layout.FACT_PRODUCED -> "Gives";
		case Layout.FACT_TEMPERATURE -> "Temperature";
		case Layout.FACT_PUMP_FLOW -> "Moves a second";
		case Layout.FACT_MADE -> "Makes a second";
		case Layout.FACT_OFFERED -> "Could give";
		case Layout.FACT_BURNING -> "Burning";
		case Layout.FACT_NEIGHBOURS -> "Working neighbours";
		case Layout.FACT_HEAT_OUTPUT -> "Heat given";
		case Layout.FACT_KILLS -> "Kills";
		case Layout.FACT_DAMAGE_DEALT -> "Damage done";
		default -> "Fact " + key;
		};
	}

	private static String value(EntityDetail.Fact f, SimClient sim, Protos p) {
		long v = f.value();
		int id = (int) v;

		if (f.key() == Layout.FACT_BELT_SPEED) {
			// Units of 1/256 tile a tick, both lanes four items to the tile.
			return String.format(Locale.ROOT, "%.0f items/s", v * 60 * 8 / 256.0);
		}

		switch (f.key()) {
		case Layout.FACT_HAND_LIMIT -> {
			return v == 0 ? "none" : Long.toString(v);
		}
		case Layout.FACT_LEAVE_LISTED -> {
			return v == 0 ? "no" : "yes";
		}
		case Layout.FACT_LANES -> {
			return v == 1 ? "left lane" : v == 2 ? "right lane" : v == 0 ? "no lane" : "both lanes";
		}
		case Layout.FACT_IN_SIDE, Layout.FACT_OUT_SIDE -> {
			return v == 0 ? "left" : v == 1 ? "right" : "neither";
		}
		default -> {
		}
		}

		return switch (f.unit()) {
		case Layout.UNIT_TEMPERATURE -> String.format(Locale.ROOT, "%,.0f \u00b0C", v / 100.0);
		case Layout.UNIT_FRACTION -> String.format(Locale.ROOT, "%.0f%%", v * 100 / 65536.0);
		case Layout.UNIT_MICROJOULE -> scaled(v / 1e6, "J");
		case Layout.UNIT_POWER -> scaled(v * 60 / 1e6, "W");
		case Layout.UNIT_TICKS -> String.format(Locale.ROOT, "%.2f s", v / 60.0);
		case Layout.UNIT_POSITION -> String.format(Locale.ROOT, "%.1f", v / 256.0);
		case Layout.UNIT_FLUID_AMOUNT, Layout.UNIT_DAMAGE -> String.format(Locale.ROOT, "%,.0f", v / 65536.0);
		case Layout.UNIT_ITEM -> id < 0 || id >= p.items.size() ? "none" : name(Names.Kind.ITEM, p.items.get(id).name());
		case Layout.UNIT_FLUID -> id < 0 || id >= p.fluids.size() ? "none" : name(Names.Kind.FLUID, p.fluids.get(id).name());
		case Layout.UNIT_RESOURCE -> id < 0 || id >= p.resources.size() ? "none" : name(Names.Kind.ENTITY, p.resources.get(id).name());
		case Layout.UNIT_TECH -> id < 0 || id >= p.techs.size() ? "none" : name(Names.Kind.TECHNOLOGY, p.techs.get(id).name());
		case Layout.UNIT_ENTITY -> {
			EntityDetail other = id < 0 ? null : sim.detail(id);
			Protos.EntityProto e = other == null ? null : p.entity(other.entity().proto());
			yield e == null ? sim.gone(id) || id < 0 ? "nothing" : "..." : name(Names.Kind.ENTITY, e.name());
		}
		case Layout.UNIT_NETWORK -> v < 0 ? "none" : "#" + v;
		default -> String.format(Locale.ROOT, "%,d", v);
		};
	}

	private static String name(Names.Kind kind, String prototype) {
		return Names.of(kind, prototype).getString();
	}

	/** Ticks as seconds, without needless zeros. */
	static String seconds(int ticks) {
		String s = String.format(Locale.ROOT, "%.2f", ticks / 60.0);
		return s.endsWith(".00") ? s.substring(0, s.length() - 3) : s;
	}

	static String scaled(double v, String unit) {
		String[] steps = {"", "k", "M", "G", "T"};
		int i = 0;

		while (Math.abs(v) >= 1000 && i < steps.length - 1) {
			v /= 1000;
			i++;
		}

		return String.format(Locale.ROOT, v >= 100 || i == 0 ? "%.0f %s%s" : "%.1f %s%s", v, steps[i], unit);
	}
}
