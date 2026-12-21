"""Tagging benchmarks comparing pytaglib with other libraries.

Benchmarks are grouped by operation, format and file variant, so that each table of
the pytest-benchmark output directly compares the libraries for one use case.
"""

import itertools
from pathlib import Path
from typing import cast

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from libraries import LIBRARIES, LibraryOp
from samples import FORMATS, VARIANTS, SampleFile


@pytest.mark.parametrize("variant", list(VARIANTS))
@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_read(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    library: str,
    fmt: str,
    variant: str,
) -> None:
    """Open a file, read all tags and the duration."""
    read = library_op(library, "read", fmt)
    benchmark.group = f"read-{fmt}-{variant}"
    path = sample_file(fmt, variant)
    benchmark(read, path)


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_read_picture(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    library: str,
    fmt: str,
) -> None:
    """Open a file and read the embedded front cover."""
    read_picture = library_op(library, "read_picture", fmt)
    benchmark.group = f"read_picture-{fmt}"
    path = sample_file(fmt, "cover")
    data = read_picture(path)
    # the native baseline returns the size, the others the data
    size = data if isinstance(data, int) else len(cast(bytes, data))
    assert size > 1000
    benchmark(read_picture, path)


@pytest.mark.parametrize("variant", list(VARIANTS))
@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("library", list(LIBRARIES))
def test_write(
    benchmark: BenchmarkFixture,
    library_op: LibraryOp,
    sample_file: SampleFile,
    tmp_path: Path,
    library: str,
    fmt: str,
    variant: str,
) -> None:
    """Open a file, change the title and save it."""
    write_title = library_op(library, "write_title", fmt)
    benchmark.group = f"write-{fmt}-{variant}"
    source = sample_file(fmt, variant)
    path = tmp_path / source.name
    source.copy(path)
    # alternate between two titles of equal length, so that every iteration really
    # changes the file but its layout (tag size, padding) stays the same
    titles = itertools.cycle(["Benchmark Song A", "Benchmark Song B"])
    benchmark(lambda: write_title(path, next(titles)))
