"""Run a scenario under every combination of dependency failures."""
import functools
import inspect
from dataclasses import dataclass, field


@dataclass
class Report:
    runs: int = 0
    complete: bool = True
    failures: list = field(default_factory=list)  # (path, exception)

    @property
    def ok(self):
        # an unfinished search is not a pass
        return self.complete and not self.failures

    def __str__(self):
        lines = [f"{self.runs} scenarios, {len(self.failures)} failed"
                 + ("" if self.complete else " (stopped early)")]
        for path, exc in self.failures:
            lines.append(f"  {' -> '.join(path) or 'no calls'}: {exc!r}")
        return "\n".join(lines)


def explore(scenario, errors=(ConnectionError, TimeoutError), max_faults=2, max_runs=1000):
    """Call scenario(chaos) once for each possible failure pattern.

    Wrap every dependency with chaos(func). Each wrapped call either runs
    normally or raises one of `errors` without running. A run fails if the
    scenario raises. The scenario must be synchronous, single-threaded and
    deterministic. Use fake dependencies: they are called many times.
    """
    if inspect.iscoroutinefunction(scenario):
        raise TypeError("explore needs a synchronous scenario")
    errors = tuple(errors)
    report = Report()
    pending = [()]  # each plan is a tuple of choices: 0 = success, n = errors[n-1]
    while pending:
        if report.runs >= max_runs:
            report.complete = False
            break
        plan = pending.pop()
        choices, path = [], []

        def chaos(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                index = len(choices)
                choice = plan[index] if index < len(plan) else 0
                choices.append(choice)
                name = getattr(func, "__name__", "call")
                if choice:
                    error = errors[choice - 1]
                    path.append(f"{name}:{error.__name__}")
                    raise error(f"injected by chaos into {name}")
                path.append(f"{name}:ok")
                return func(*args, **kwargs)
            return wrapper

        report.runs += 1
        try:
            scenario(chaos)
        except Exception as exc:
            report.failures.append((path, exc))

        # branch on every call made after the planned prefix
        if sum(c != 0 for c in choices) < max_faults:
            for index in range(len(choices) - 1, len(plan) - 1, -1):
                for choice in range(len(errors), 0, -1):
                    pending.append(tuple(choices[:index]) + (choice,))
    return report
