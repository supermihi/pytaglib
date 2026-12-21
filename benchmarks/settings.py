"""Paths and parameters shared by the benchmarks, the CLI, and the reports."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

WORK = HERE / ".work"
"""Everything the benchmarks generate (git-ignored, safe to delete)."""
SAMPLES = WORK / "samples"
"""Generated audio files, reused across runs."""
PYTEST_BENCHMARK_STORAGE = WORK / "pytest-benchmark"
"""Runs saved with ``--benchmark-save`` (pytest-benchmark's default: ./.benchmarks)."""

RESULTS = HERE / "RESULTS.md"
README = REPO / "README.md"

TAGLIB_HOME = REPO / "build" / "bundled-taglib"
"""Static TagLib installed by a bundled build of pytaglib (see CMakeLists.txt)."""

THREADS = [1, 2, 4]
"""Thread counts of the multi-threaded benchmarks."""
BATCH_SIZE = 64
"""Files processed per round of the multi-threaded benchmarks."""
