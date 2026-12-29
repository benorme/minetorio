package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

/** A chunk's light can come after the chunk: it is noticed when it does, and then no longer asked for. */
class ArrivalTest {
	private static final class Game implements Arrival.Game {
		int there;
		int built;
		int lit;
		int asked;

		@Override
		public boolean there(int cell) {
			return (this.there >> cell & 1) != 0;
		}

		@Override
		public boolean built(int cell) {
			this.asked++;
			return (this.built >> cell & 1) != 0;
		}

		@Override
		public boolean lit(int cell) {
			this.asked++;
			return (this.lit >> cell & 1) != 0;
		}
	}

	@Test
	void lightThatComesLateIsNoticedAtOnce() {
		Arrival a = new Arrival(4);
		Game game = new Game();
		game.there = game.built = 0b1111;
		game.lit = 0b0111;
		assertTrue(a.ask(game));
		assertEquals(0b0111, a.fresh());
		assertTrue(a.allBuilt());
		assertFalse(a.complete());
		assertFalse(a.ask(game));
		assertEquals(0, a.fresh());
		game.lit = 0b1111;
		assertFalse(a.ask(game));
		assertEquals(0b1000, a.fresh());
		assertTrue(a.complete());
	}

	@Test
	void whatSpansCellsWaitsOnlyForThoseInView() {
		Arrival a = new Arrival(4);
		Game game = new Game();
		game.there = 0b1111;
		game.built = 0b0011;
		a.ask(game);
		assertFalse(a.spans(cell -> cell < 3));
		assertTrue(a.spans(cell -> cell < 2));
		// One turns round: the rest is not built yet, and what was shown stays.
		assertTrue(a.spans(cell -> true));
		game.built = 0b0111;
		a.ask(game);
		assertTrue(a.spans(cell -> true));
		game.there = 0b1110;
		a.ask(game);
		assertFalse(a.spans(cell -> true));
	}

	@Test
	void whatFliesNeedsOnlyTheChunk() {
		Arrival a = new Arrival(4);
		Game game = new Game();
		game.there = 0b0111;
		game.built = 0b0001;
		a.ask(game);
		assertTrue(a.there(1) && !a.built(1));
		assertFalse(a.there(3));
		game.there = 0b0101;
		a.ask(game);
		assertFalse(a.there(1));
	}

	@Test
	void whatIsHereIsNotAskedForAgain() {
		Arrival a = new Arrival(16);
		Game game = new Game();
		game.there = game.built = game.lit = 0xFFFF;
		a.ask(game);
		assertTrue(a.complete());
		game.asked = 0;
		assertFalse(a.ask(game));
		assertEquals(0, game.asked);
	}

	@Test
	void aChunkThatLeavesAndComesBackIsReadAgain() {
		Arrival a = new Arrival(4);
		Game game = new Game();
		game.there = game.built = game.lit = 0b1111;
		a.ask(game);
		a.fresh();
		game.there = 0b1110;
		assertTrue(a.ask(game));
		assertFalse(a.built(0));
		game.there = 0b1111;
		game.lit = 0b1110;
		assertTrue(a.ask(game));
		assertEquals(0, a.fresh());
		game.lit = 0b1111;
		a.ask(game);
		assertEquals(0b0001, a.fresh());
	}

	/** Beyond the edge of the view there is no chunk, so its light is not missed. */
	@Test
	void whatIsNotThereIsNotAskedAbout() {
		Arrival a = new Arrival(4);
		Game game = new Game();
		assertFalse(a.ask(game));
		assertEquals(0, game.asked);
		assertFalse(a.anyBuilt());
	}
}
