package dev.throughput.test;

import java.util.Arrays;

/** Which tests a start of the game is for: {@code -Ponly=} names them, with commas between. */
final class Which {
	private Which() {
	}

	/** @param otherwise whether it runs when nothing is named */
	static boolean runs(Object test, boolean otherwise) {
		String only = System.getProperty("throughput.test.only");
		return only == null ? otherwise : Arrays.asList(only.split(",")).contains(test.getClass().getSimpleName());
	}
}
