package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.util.Set;

/**
 * What a force knows. A fresh copy each time it is asked for.
 *
 * @param byHand the recipes its players can make with their hands
 */
public record ForceDetail(int force, Part.Research research, Set<Integer> byHand) {
	static ForceDetail parse(int force, MemorySegment s) {
		Part.Research research = null;
		Set<Integer> byHand = Set.of();

		for (EntityDetail.Raw r : EntityDetail.parts(s, 0)) {
			if (r.tag() == Layout.PART_RESEARCH) {
				research = Part.RESEARCH.read().apply(new Bytes.In(r.bytes()));
			} else if (r.tag() == Layout.PART_RECIPES) {
				byHand = Set.copyOf(Part.RECIPES.read().apply(new Bytes.In(r.bytes())));
			}
		}

		return new ForceDetail(force, research, byHand);
	}
}
