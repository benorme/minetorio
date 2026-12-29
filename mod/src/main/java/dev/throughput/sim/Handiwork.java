package dev.throughput.sim;

import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.IntFunction;
import org.jspecify.annotations.Nullable;

/**
 * What one player makes with their hands, by the factory's own recipes and out of what they carry. Parts they lack are
 * made first. A job takes all it needs when it is begun and holds it until it has become the thing asked for, so that
 * everything is always in one place. Knows nothing of Minecraft; server thread.
 */
public final class Handiwork {
	/** Whoever does it. Items are of the usual quality. */
	public interface Hands {
		void take(int item, int count);

		void give(int item, int count);

		/** One turn of a recipe is done. */
		void made(int recipe);
	}

	/** The recipes there are, what items are called, and which of the recipes can be made by hand by now. */
	public record Book(List<Protos.RecipeProto> recipes, IntFunction<String> item, Set<Integer> known) {
		public static Book of(Protos p, Set<Integer> known) {
			return new Book(p.recipes, i -> p.items.get(i).name(), known);
		}
	}

	/** {@code times} turns of a recipe. */
	public record Step(int recipe, int times) {
	}

	/** What it takes from the player, by item, and what to do with it in order. The last step is what was asked for. */
	public record Plan(Map<Integer, Integer> takes, List<Step> steps) {
		public long ticks(Book b) {
			return this.steps.stream().mapToLong(s -> (long) b.recipes.get(s.recipe).ticks() * s.times).sum();
		}
	}

	/** As shown to the player: how many turns of what was asked for are left, and how far all of it is, in 1/65536. */
	public record Shown(int recipe, int left, int done) {
	}

	private static final class Job {
		final Plan plan;
		final Map<Integer, Integer> held;
		final long all;
		int step;
		int turns;
		long done;

		Job(Plan plan, long all) {
			this.plan = plan;
			this.held = new HashMap<>(plan.takes);
			this.all = Math.max(1, all);
		}

		Step last() {
			return this.plan.steps.getLast();
		}
	}

	/** More than this at once is a slip of the finger. */
	public static final int MOST = 1000;
	private static final int MOST_JOBS = 24;

	private final List<Job> jobs = new ArrayList<>();
	/** Ticks of the factory spent on the turn under way. */
	private int spent;

	// ---- plans ----

	/** One plan in the making. */
	private static final class Planner {
		final Book book;
		final Map<Integer, Integer> stock;
		final Map<Integer, Integer> spare = new HashMap<>();
		final Map<Integer, Integer> takes = new HashMap<>();
		final List<Step> steps = new ArrayList<>();
		final Set<Integer> busy = new HashSet<>();

		Planner(Book book, Map<Integer, Integer> stock) {
			this.book = book;
			this.stock = new HashMap<>(stock);
		}

		private static int draw(Map<Integer, Integer> from, int item, int most) {
			int n = Math.min(most, from.getOrDefault(item, 0));

			if (n > 0) {
				from.merge(item, -n, Integer::sum);
			}

			return n;
		}

		boolean need(int item, int n) {
			n -= draw(this.spare, item, n);
			int had = draw(this.stock, item, n);

			if (had > 0) {
				this.takes.merge(item, had, Integer::sum);
				n -= had;
			}

			if (n == 0) {
				return true;
			}

			int recipe = maker(item);

			if (recipe < 0) {
				return false;
			}

			int each = made(recipe, item);

			if (!make(recipe, (n + each - 1) / each)) {
				return false;
			}

			return draw(this.spare, item, n) == n;
		}

		boolean make(int recipe, int times) {
			this.busy.add(recipe);

			for (Protos.RecipePart in : this.book.recipes.get(recipe).in()) {
				if (!need(in.id(), Math.multiplyExact((int) in.min(), times))) {
					return false;
				}
			}

			this.busy.remove(recipe);
			this.steps.add(new Step(recipe, times));

			for (Protos.RecipePart out : this.book.recipes.get(recipe).out()) {
				this.spare.merge(out.id(), Math.multiplyExact((int) out.min(), times), Integer::sum);
			}

			return true;
		}

		int made(int recipe, int item) {
			return this.book.recipes.get(recipe).out().stream().filter(o -> o.id() == item).mapToInt(o -> (int) o.min()).sum();
		}

		/** The recipe for a part: one of its own name if there is one. */
		int maker(int item) {
			String name = this.book.item.apply(item);
			return this.book.known.stream().filter(r -> !this.busy.contains(r) && made(r, item) > 0)
					.min((a, b) -> Boolean.compare(!this.book.recipes.get(a).name().equals(name), !this.book.recipes.get(b).name().equals(name)) * 2 + Integer.signum(a - b))
					.orElse(-1);
		}
	}

	/** How to make {@code times} turns of a recipe out of a stock by item, or null if it does not suffice. */
	public static @Nullable Plan plan(Book book, int recipe, int times, Map<Integer, Integer> stock) {
		if (times <= 0 || !book.known.contains(recipe)) {
			return null;
		}

		Planner p = new Planner(book, stock);

		try {
			return p.make(recipe, times) ? new Plan(p.takes, p.steps) : null;
		} catch (ArithmeticException e) {
			// So much that it cannot even be counted.
			return null;
		}
	}

	/** The most turns that a stock suffices for, up to a limit. */
	public static int most(Book book, int recipe, Map<Integer, Integer> stock, int limit) {
		int low = 0;
		int high = limit + 1;

		while (high - low > 1) {
			int mid = low + high >>> 1;

			if (plan(book, recipe, mid, stock) != null) {
				low = mid;
			} else {
				high = mid;
			}
		}

		return low;
	}

	// ---- work ----

	/** Begins as many of the {@code times} turns as there is enough for, after what is under way. Returns how many. */
	int begin(Book book, int recipe, int times, Map<Integer, Integer> stock, Hands hands) {
		int n = this.jobs.size() >= MOST_JOBS ? 0 : most(book, recipe, stock, Math.min(times, MOST));

		if (n > 0) {
			Plan plan = plan(book, recipe, n, stock);
			plan.takes.forEach(hands::take);
			this.jobs.add(new Job(plan, plan.ticks(book)));
		}

		return n;
	}

	/** Goes on for so many ticks of the factory. True if a turn was done. */
	boolean work(List<Protos.RecipeProto> recipes, int ticks, Hands hands) {
		boolean any = false;
		this.spent += this.jobs.isEmpty() ? 0 : ticks;

		while (!this.jobs.isEmpty()) {
			Job job = this.jobs.getFirst();
			Step s = job.plan.steps.get(job.step);
			Protos.RecipeProto r = recipes.get(s.recipe);

			if (this.spent < r.ticks()) {
				return any;
			}

			any = true;
			this.spent -= r.ticks();
			job.done += r.ticks();
			r.in().forEach(i -> job.held.merge(i.id(), (int) -i.min(), Integer::sum));
			hands.made(s.recipe);

			for (Protos.RecipePart out : r.out()) {
				if (s == job.last()) {
					hands.give(out.id(), (int) out.min());
				} else {
					job.held.merge(out.id(), (int) out.min(), Integer::sum);
				}
			}

			if (++job.turns == s.times) {
				job.turns = 0;

				if (++job.step == job.plan.steps.size()) {
					// Parts come in twos and fours; what is over is theirs.
					held(this.jobs.removeFirst()).forEach(hands::give);
				}
			}
		}

		this.spent = 0;
		return any;
	}

	/** Gives back what a job still holds, whatever it has become by now. */
	void end(int job, Hands hands) {
		if (job >= 0 && job < this.jobs.size()) {
			this.spent = job == 0 ? 0 : this.spent;
			held(this.jobs.remove(job)).forEach(hands::give);
		}
	}

	/** Makes so many turns less of a job. What it holds is planned anew for the rest, and what is over goes back. */
	void less(Book book, int job, int turns, Hands hands) {
		if (job < 0 || job >= this.jobs.size() || turns <= 0) {
			return;
		}

		Job old = this.jobs.get(job);
		int left = left(old) - turns;

		if (left <= 0) {
			end(job, hands);
			return;
		}

		Map<Integer, Integer> over = held(old);
		Plan plan = plan(book, old.last().recipe, left, over);

		if (plan == null) {
			return;
		}

		// The turn under way goes on if it is still needed.
		if (job == 0 && plan.steps.getFirst().recipe != old.plan.steps.get(old.step).recipe) {
			this.spent = 0;
		}

		Job now = new Job(plan, old.done + plan.ticks(book));
		now.done = old.done;
		this.jobs.set(job, now);
		plan.takes.forEach((item, n) -> over.merge(item, -n, Integer::sum));
		over.forEach((item, n) -> {
			if (n > 0) {
				hands.give(item, n);
			}
		});
	}

	private static int left(Job j) {
		return j.last().times - (j.step == j.plan.steps.size() - 1 ? j.turns : 0);
	}

	private static Map<Integer, Integer> held(Job job) {
		Map<Integer, Integer> out = new HashMap<>(job.held);
		out.values().removeIf(n -> n <= 0);
		return out;
	}

	/** All that is held, by item. */
	Map<Integer, Integer> held() {
		Map<Integer, Integer> out = new HashMap<>();
		this.jobs.forEach(j -> held(j).forEach((item, n) -> out.merge(item, n, Integer::sum)));
		return out;
	}

	boolean idle() {
		return this.jobs.isEmpty();
	}

	List<Shown> shown() {
		List<Shown> out = new ArrayList<>();

		for (Job j : this.jobs) {
			boolean first = out.isEmpty();
			out.add(new Shown(j.last().recipe, left(j), (int) Math.min(65535, (j.done + (first ? this.spent : 0)) * 65536 / j.all)));
		}

		return out;
	}
}
