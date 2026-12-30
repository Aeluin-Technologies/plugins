"""Offline, single-node Ray qualification of the native BeforeIT profile."""

import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Protocol

import ray
from galadril_plugins.economics.abm import Simulation, read_path
from ray.job_config import JobConfig
from reference import execute


def _worker(
    job: Simulation, runtime: Path, files: tuple[Path, ...]
) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as directory:
        payload = execute(
            Path(directory), "scenario", runtime, list(files), job.arguments()
        )
    return os.getpid(), payload


class _Ray(Protocol):
    """Only the local lifecycle and cancellation calls used by this test."""

    def init(
        self,
        *,
        address: str,
        num_cpus: int,
        num_gpus: int,
        include_dashboard: bool,
        object_store_memory: int,
        _node_ip_address: str,
        job_config: JobConfig,
        logging_level: int,
    ) -> object: ...
    def cancel(
        self, ref: ray.ObjectRef[tuple[int, str]], /, *, force: bool
    ) -> None: ...
    def shutdown(self) -> None: ...


class _Task(Protocol):
    """Typed subset of Ray's dynamically configured task interface."""

    def options(self, *, num_cpus: int, max_retries: int) -> "_Task": ...
    def remote(
        self, job: Simulation, runtime: Path, files: tuple[Path, ...], /
    ) -> ray.ObjectRef[tuple[int, str]]: ...


_GRID = (0, 1250, 2500)
_SEEDS = (1729, 1730)


def search(investment: dict[int, list[float]]) -> tuple[int, dict[int, float]]:
    """Minimize the paired response MSE against a synthetic 10% contraction."""
    if set(investment) != set(_GRID) or any(
        len(values) != len(_SEEDS) or not all(0 < x < math.inf for x in values)
        for values in investment.values()
    ):
        raise ValueError("incomplete or invalid investment cohort")
    losses = {
        bp: sum(
            (value / base - 0.9) ** 2
            for value, base in zip(values, investment[0], strict=True)
        )
        / len(_SEEDS)
        for bp, values in investment.items()
    }
    return min(_GRID, key=losses.__getitem__), losses


def _launch(cluster: _Ray, task: _Task) -> None:
    """Compare separately seeded workers with the serial BuildBuddy reference."""
    if ray.is_initialized() or "RAY_ADDRESS" in os.environ:
        raise ValueError("isolated local Ray required")
    runtime = Path(sys.argv[1]).absolute()
    files = tuple(Path(name).absolute() for name in sys.argv[2:])
    os.environ["RAY_USAGE_STATS_ENABLED"] = "0"
    os.environ["PYTHONPATH"] = os.pathsep.join(
        str(Path(p).absolute()) for p in sys.path if p
    )
    jobs = tuple(
        Simulation("FR", 10000, seed, 4, bp) for bp in _GRID for seed in _SEEDS
    )
    try:
        _ = cluster.init(
            address="local",
            num_cpus=2,
            num_gpus=0,
            include_dashboard=False,
            object_store_memory=100 * 1024**2,
            _node_ip_address="127.0.0.1",
            job_config=JobConfig(),
            logging_level=30,
        )
        worker = task.options(num_cpus=1, max_retries=0)
        refs = [worker.remote(job, runtime, files) for job in jobs]
        try:
            results = ray.get(refs, timeout=600)
        except BaseException:
            for ref in refs:
                cluster.cancel(ref, force=False)
            raise
        if len({pid for pid, _ in results[: len(_SEEDS)]}) != len(_SEEDS):
            raise ValueError("missing independent workers")
        indices: list[float] = []
        investment: dict[int, list[float]] = {bp: [] for bp in _GRID}
        for job, (_, payload) in zip(jobs, results, strict=True):
            path = read_path(job, payload)
            investment[job.response_bps].append(path[1].desired_investment)
            if job.response_bps == 0:
                indices.append(
                    round(100 * path[-1].real_gdp / path[0].real_gdp, 8)
                )
            elif not path[1].changed_firms:
                raise ValueError("inactive intervention")
        if indices != [99.64011511, 100.04301520]:
            raise ValueError("failed replay or seed separation")
        best, losses = search(investment)
        if not losses[best] < losses[0]:
            raise ValueError("no response improved on the baseline")
        print("BeforeIT Ray GDP indices", _SEEDS, indices)
        print(
            "BeforeIT Ray investment",
            investment,
            "losses",
            losses,
            "selected",
            best,
        )
    finally:
        cluster.shutdown()


if __name__ == "__main__":
    _launch(ray, ray.remote(_worker))
