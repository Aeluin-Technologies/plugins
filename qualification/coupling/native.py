"""Feed each accepted annual debt balance to the isolated Julia pension rule."""

import os
import select
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import IO

from galadril_plugins.economics.networks.demography import PopulationPath
from generate import BASE, verify_runtime
from link import Case, Ledger, Request, reply, run, verify_plan

from qualification.julia.runtime import install


def exchange(source: IO[bytes], sink: IO[bytes], request: Request) -> float:
    """One bounded frame in each direction with a single outstanding decision."""
    frame = (
        f"{request.year} {request.receipt} {request.required} "
        f"{request.response} {request.debt}\n"
    )
    sink.write(frame.encode("ascii"))
    sink.flush()
    block = bytearray()
    while len(block) < 192:
        if not select.select([source], [], [], 10)[0]:
            raise TimeoutError("Pension worker stalled")
        chunk = os.read(source.fileno(), 192 - len(block))
        if not chunk:
            raise ValueError("Pension worker stopped early")
        block.extend(chunk)
        if b"\n" in block:
            if block.count(b"\n") != 1 or not block.endswith(b"\n"):
                raise ValueError("Unsolicited pension data")
            return reply(request, block.decode("ascii"))
    raise ValueError("Oversized pension response")


def simulate(
    executable: Path, env: dict[str, str], case: Case
) -> tuple[Ledger, ...]:
    """Start a fresh trusted test process, then confirm EOF and physical exit."""
    verify_plan((BASE / "plan.json").read_bytes())
    with subprocess.Popen(
        [
            executable,
            "--startup-file=no",
            "--history-file=no",
            BASE / "pension.jl",
        ],
        text=False,
        env=env,
        cwd=env["HOME"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            sink = process.stdin
            source = process.stdout
            if sink is None or source is None:
                raise RuntimeError("Unavailable pension channel")
            path = run(case, lambda request: exchange(source, sink, request))
            sink.close()
            if process.wait(timeout=10) != 0 or source.read(1):
                raise ValueError("Unclean pension exit")
            return path
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def main(archive: Path) -> None:
    """Require complete replay of every arm before emitting aggregate results."""
    verify_plan((BASE / "plan.json").read_bytes())
    verify_runtime(archive)
    records: list[str] = []
    with tempfile.TemporaryDirectory() as work:
        binary, env = install(Path(work), archive)
        for population in PopulationPath:
            for rate in (0.03, 0.04):
                for response in (0.0, 0.05):
                    case = Case(population, rate, response)
                    path = simulate(binary, env, case)
                    if path != simulate(binary, env, case):
                        raise ValueError("Divergent co-simulation")
                    last = path[-1]
                    records.append(
                        ",".join(
                            (
                                population.value,
                                str(rate),
                                str(response),
                                str(last.debt),
                                str(last.transfer),
                                str(max(v.error for v in path)),
                                last.receipt,
                            )
                        )
                    )
    expected = (BASE / "results.csv").read_text().splitlines()[1:]
    if records != expected:
        raise ValueError("Archived trajectory receipts changed")
    for record in records:
        print("LEDGER", record)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
