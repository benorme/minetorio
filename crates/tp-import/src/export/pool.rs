//! Shares jobs between threads and takes their results in the jobs' order.

use super::ExportError;
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};
use std::sync::{Condvar, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

type Res<T> = Result<T, ExportError>;

struct State<R> {
    /// The next job nobody has begun.
    next: usize,
    /// Results the caller has taken.
    taken: usize,
    ready: Vec<Option<Res<R>>>,
    /// Nobody begins another job.
    over: bool,
}

struct Shared<R> {
    state: Mutex<State<R>>,
    /// For the workers: there is room for another result.
    room: Condvar,
    /// For the caller: a result has come.
    came: Condvar,
}

impl<R> Shared<R> {
    /// No code that can panic runs under this lock.
    fn lock(&self) -> MutexGuard<'_, State<R>> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
    fn end(&self) {
        self.lock().over = true;
        self.room.notify_all();
        self.came.notify_all();
    }
}

/// Ends the work when a worker panics or the caller leaves.
struct EndOnDrop<'s, R>(&'s Shared<R>, bool);
impl<R> Drop for EndOnDrop<'_, R> {
    fn drop(&mut self) {
        if self.1 || std::thread::panicking() {
            self.0.end();
        }
    }
}

/// Runs `work` on every job, on `threads` threads, and hands each result to
/// `take` on this thread. At most `ahead` results wait to be taken, so memory
/// stays bounded. The first failure in the order of the jobs is the one
/// returned, however many threads there are.
pub fn in_order<J: Sync, R: Send>(
    jobs: &[J],
    threads: usize,
    ahead: usize,
    stop: &AtomicU32,
    work: impl Fn(&J) -> Res<R> + Sync,
    mut take: impl FnMut(&J, R) -> Res<()>,
) -> Res<()> {
    let state = State { next: 0, taken: 0, ready: jobs.iter().map(|_| None).collect(), over: false };
    let shared = Shared { state: Mutex::new(state), room: Condvar::new(), came: Condvar::new() };
    let worker = || {
        let _guard = EndOnDrop(&shared, false);
        loop {
            let mut s = shared.lock();
            while !s.over && s.next < jobs.len() && s.next >= s.taken.saturating_add(ahead) {
                s = shared.room.wait(s).unwrap_or_else(PoisonError::into_inner);
            }
            if s.over || s.next == jobs.len() {
                return;
            }
            let i = s.next;
            s.next += 1;
            drop(s);
            let result = work(&jobs[i]);
            shared.lock().ready[i] = Some(result);
            shared.came.notify_all();
        }
    };
    std::thread::scope(|scope| {
        let _guard = EndOnDrop(&shared, true);
        let workers: Vec<_> = (0..threads.clamp(1, jobs.len().max(1))).map(|_| scope.spawn(worker)).collect();
        let mut outcome = Ok(());
        for (i, job) in jobs.iter().enumerate() {
            let mut s = shared.lock();
            let result = loop {
                if let Some(result) = s.ready[i].take() {
                    s.taken = i + 1;
                    break result;
                }
                // Over without a result: a worker panicked, which is passed on below.
                if s.over || stop.load(Relaxed) != 0 {
                    break Err(ExportError::Stopped);
                }
                let wait = shared.came.wait_timeout(s, Duration::from_millis(50));
                s = wait.unwrap_or_else(PoisonError::into_inner).0;
            };
            drop(s);
            shared.room.notify_all();
            outcome = result.and_then(|r| take(job, r));
            if outcome.is_err() {
                break;
            }
        }
        shared.end();
        for w in workers {
            // A panic goes on in the caller, with its own message.
            if let Err(panic) = w.join() {
                std::panic::resume_unwind(panic);
            }
        }
        outcome
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bad(line: u64) -> ExportError {
        ExportError::Bad { file: "x".into(), line, message: String::new() }
    }

    #[test]
    fn results_come_in_order_and_the_first_failure_counts() {
        let jobs: Vec<u64> = (0..200).collect();
        for threads in [1, 7] {
            let mut got = Vec::new();
            let run = in_order(&jobs, threads, 5, &AtomicU32::new(0), |j| Ok(j * 2), |j, r| {
                got.push((*j, r));
                Ok(())
            });
            assert!(run.is_ok());
            assert_eq!(got, jobs.iter().map(|j| (*j, j * 2)).collect::<Vec<_>>());
            let fails = |j: &u64| if *j >= 30 && j % 3 == 0 { Err(bad(*j)) } else { Ok(()) };
            let run = in_order(&jobs, threads, 50, &AtomicU32::new(0), fails, |_, ()| Ok(()));
            assert!(matches!(run, Err(ExportError::Bad { line: 30, .. })));
        }
        assert!(in_order(&[], 4, 5, &AtomicU32::new(0), |j: &u64| Ok(*j), |_, _| Ok(())).is_ok());
    }

    #[test]
    #[should_panic(expected = "job 3")]
    fn a_panic_reaches_the_caller() {
        let jobs: Vec<u64> = (0..20).collect();
        let _ = in_order(&jobs, 3, 5, &AtomicU32::new(0), |j| Ok(assert_ne!(*j, 3, "job 3")), |_, _| Ok(()));
    }
}
