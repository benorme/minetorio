package dev.throughput.client.saves;

import java.io.IOException;

/** Something went wrong that a player can be told of: the message is a whole sentence in plain words. */
public final class Trouble extends IOException {
	public Trouble(String message) {
		super(message);
	}
}
