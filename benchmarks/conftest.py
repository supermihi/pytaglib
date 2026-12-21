"""Fixtures for the tagging benchmarks: test file generation and library loading."""

import importlib.metadata
import os
import shlex
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import Any

import pytest

import libraries
import samples
import settings
import taglib


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    # pytest-benchmark always creates its storage directory, by default ./.benchmarks
    if config.getoption("benchmark_storage") == "file://./.benchmarks":
        storage = settings.PYTEST_BENCHMARK_STORAGE
        config.option.benchmark_storage = f"file://{storage}"


@pytest.fixture(scope="session")
def sample_file() -> samples.SampleFile:
    """Return the (cached, read-only) path of the benchmark file for format/variant."""

    def get(fmt: str, variant: str) -> Path:
        directory = settings.SAMPLES
        path = directory / f"v{samples.DATA_VERSION}-{variant}.{fmt}"
        if not path.exists():
            directory.mkdir(parents=True, exist_ok=True)
            for old in directory.glob("v*-*"):  # files of a previous DATA_VERSION
                if not old.name.startswith(f"v{samples.DATA_VERSION}-"):
                    old.unlink()
            try:
                samples.generate(fmt, samples.VARIANTS[variant], path)
            except samples.GenerationError as e:
                pytest.skip(str(e))
        return path

    return get


def _build_native(out_dir: Path) -> Path:
    """Compile the native benchmark (takes about a second, so it isn't cached).

    Uses the TagLib of a bundled pytaglib build, if any, otherwise the system's.
    """
    home = settings.TAGLIB_HOME
    target = out_dir / "libbench_native.so"
    cmd = [
        os.environ.get("CXX", "c++"), "-O2", "-std=c++17", "-shared", "-fPIC",
        f"-I{home / 'include'}", f"-L{home / 'lib'}",
        str(settings.HERE / "native" / "bench_native.cpp"), "-o", str(target),
        "-ltag", "-lz",
    ]  # fmt: skip
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{shlex.join(cmd)} failed:\n{result.stderr}")
    return target


@pytest.fixture(scope="session")
def library_op(tmp_path_factory: pytest.TempPathFactory) -> libraries.LibraryOp:
    """Return operation *name* of *library* for *fmt*; skip the test if unsupported."""
    cache: dict[str, libraries.Library | Exception] = {}

    def get(library: str, name: str, fmt: str) -> libraries.Op:
        if library not in cache:
            try:
                cache[library] = libraries.load(
                    library, lambda: _build_native(tmp_path_factory.mktemp("native"))
                )
            except (ImportError, RuntimeError, OSError) as e:
                cache[library] = e
        lib = cache[library]
        if isinstance(lib, Exception):
            pytest.skip(f"{library} unavailable: {lib}")
        op = lib.operation(name, fmt)
        if op is None:
            pytest.skip(f"{library} does not support {name} for {fmt}")
        return op

    return get


def _taglib_version() -> str:
    return ".".join(map(str, taglib.taglib_version()))


def pytest_benchmark_update_machine_info(
    config: pytest.Config, machine_info: dict[str, Any]
) -> None:
    machine_info["taglib_version"] = _taglib_version()
    # False on free-threaded builds, unless an extension module without free-threading
    # support re-enabled it
    machine_info["gil_enabled"] = sys._is_gil_enabled()
    versions = {}
    for dist in ("pytaglib", "mutagen", "tinytag", "eyed3", "av"):
        try:
            versions[dist] = importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:
            pass
    machine_info["library_versions"] = versions
    # set by bench.py: git revision (or wheel file) of the benchmarked pytaglib
    machine_info["pytaglib_revision"] = os.environ.get("PYTAGLIB_BENCH_REVISION")


def pytest_report_header(config: pytest.Config) -> list[str]:
    gil = sys._is_gil_enabled()
    lines = [f"TagLib {_taglib_version()}, GIL enabled: {gil}"]
    if gil and sysconfig.get_config_var("Py_GIL_DISABLED"):
        lines.append(
            "WARNING: free-threaded Python, but the GIL was re-enabled by importing an "
            "extension module without free-threading support (PYTHON_GIL=0 overrides)"
        )
    return lines
