"""Multi-threaded tagging benchmarks.

Each round processes a batch of files with a thread pool of a given size. Comparing
the results for different thread counts shows how well a library scales across
threads, i.e., whether it releases the GIL during I/O and parsing (or whether it runs
on a free-threaded Python build).

The native TagLib baseline is called via ctypes, which releases the GIL during the
call, so it shows the scaling that is achievable in principle.
"""

import itertools
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from libraries import LIBRARIES, LibraryOp, Op
from samples import FORMATS, SampleFile
from settings import BATCH_SIZE, THREADS


@pytest.fixture(params=THREADS, ids=lambda n: f"{n}threads")
def threads(request: pytest.FixtureRequest) -> int:
    if request.param > (os.cpu_count() or 1):
        pytest.skip(f"only {os.cpu_count()} CPUs available")
    return request.param


def _run_batch(
    benchmark: BenchmarkFixture,
    threads: int,
    operation: Op,
    make_args: Callable[[], Sequence[tuple[object, ...]]],
) -> None:
    """Benchmark applying *operation* to the argument tuples returned by *make_args*."""

    def work(chunk: Sequence[tuple[object, ...]]) -> None:
        for args in chunk:
            operation(*args)

    with ThreadPoolExecutor(max_workers=threads) as pool:

        def batch() -> None:
            args = make_args()
            # one task per thread: per-task overhead of the executor (which needs the
            # GIL) would otherwise limit the scaling of short operations
            chunks = [args[i::threads] for i in range(threads)]
            # list() waits for completion and propagates exceptions
            list(pool.map(work, chunks))

        benchmark(batch)


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_threaded_read(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    threads: int,
    library: str,
    fmt: str,
) -> None:
    """Read tags and duration of a batch of files."""
    read = library_op(library, "read", fmt)
    benchmark.group = f"threaded-read-{fmt}-{library}"
    path = sample_file(fmt, "plain")
    # reading the same file concurrently is fine; it is in the page cache anyway
    _run_batch(benchmark, threads, read, lambda: [(path,)] * BATCH_SIZE)


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_threaded_read_picture(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    threads: int,
    library: str,
    fmt: str,
) -> None:
    """Read the front cover of a batch of files."""
    read_picture = library_op(library, "read_picture", fmt)
    benchmark.group = f"threaded-read_picture-{fmt}-{library}"
    path = sample_file(fmt, "cover")
    _run_batch(benchmark, threads, read_picture, lambda: [(path,)] * BATCH_SIZE)


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_threaded_write(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    tmp_path: Path,
    threads: int,
    library: str,
    fmt: str,
) -> None:
    """Change the title of a batch of (distinct) files."""
    write_title = library_op(library, "write_title", fmt)
    benchmark.group = f"threaded-write-{fmt}-{library}"
    source = sample_file(fmt, "plain")
    paths = [tmp_path / f"{i}-{source.name}" for i in range(BATCH_SIZE)]
    for path in paths:
        source.copy(path)
    # alternate between titles of equal length (see test_tagging.test_write)
    titles = itertools.cycle(["Benchmark Song A", "Benchmark Song B"])

    def make_args() -> list[tuple[Path, str]]:
        title = next(titles)
        return [(path, title) for path in paths]

    try:
        _run_batch(benchmark, threads, write_title, make_args)
    finally:
        # the copies are large; don't keep them around in pytest's tmp dirs
        for path in paths:
            path.unlink()
