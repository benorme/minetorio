package dev.throughput.client.saves;

import org.jspecify.annotations.Nullable;

/** The copying of one save, as a screen sees it. Any thread may ask. */
public class CopyJob {
	/** In order; {@code share} is about how much of the whole time each takes, of 100. */
	public enum Step {
		COPY(1), READ(84), BUILD(3), WORLD(12);

		final int share;

		Step(int share) {
			this.share = share;
		}
	}

	public enum End {
		DONE, STOPPED, FAILED
	}

	/** Null if only the rules of machines are fetched. */
	public final @Nullable String save;
	private final long start = System.nanoTime();
	protected volatile Step step = Step.COPY;
	/** Of the step, 0 to 1. */
	protected volatile float part;
	protected volatile @Nullable End end;
	/** In plain words, if it failed. */
	protected volatile @Nullable String why;

	public CopyJob(@Nullable String save) {
		this.save = save;
	}

	/** Since it began. */
	public long seconds() {
		return (System.nanoTime() - this.start) / 1_000_000_000L;
	}

	public Step step() {
		return this.step;
	}

	public @Nullable End end() {
		return this.end;
	}

	public @Nullable String why() {
		return this.why;
	}

	/** Of all of it, 0 to 1. */
	public float done() {
		int before = 0;

		for (Step s : Step.values()) {
			before += s.ordinal() < this.step.ordinal() ? s.share : 0;
		}

		return this.end == End.DONE ? 1 : (before + this.step.share * Math.clamp(this.part, 0, 1)) / 100f;
	}

	public void cancel() {
	}
}
