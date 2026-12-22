"""Command-line interface of the benchmarks (``uv run --project benchmarks bench``)."""

import os
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click

import report
import samples
from libraries import LIBRARIES, OPERATIONS, Library, Pytaglib, TaglibNative
from settings import BATCH_SIZE, HERE, REPO, THREADS, WORK

HelpBlock = str | tuple[str, dict[str, str]]
"""A paragraph, or a titled list of terms and their definitions, in a help text."""

COMPARED_LIBRARIES = [Pytaglib.name, TaglibNative.name]
"""Libraries benchmarked by ``run --compare`` (the others don't depend on pytaglib)."""
COMPARE_SELECTION = "pytaglib or native"
"""``pytest -k`` expression selecting COMPARED_LIBRARIES."""
FREE_THREADED_SELECTION = Pytaglib.name
"""``pytest -k`` expression of the additional free-threaded run."""
GLIBC_TUNABLES = ":".join(
    [
        "glibc.malloc.mmap_threshold=33554432",  # 32 MiB, the maximum
        "glibc.malloc.trim_threshold=536870912",  # 512 MiB
    ]
)
"""Keep glibc's malloc from returning freed memory to the kernel.

By default, it depends on the heap layout, i.e. on what the process did before, whether
the large buffers for cover art are returned after every operation and page-faulted in
again by the next one. That randomly makes writing such files up to 3 times slower.
"""


def log(message: str) -> None:
    click.secho(f"\n==> {message}", bold=True)


def sh(cmd: Sequence[str | Path], **kwargs: Any) -> None:
    click.echo(f"$ {shlex.join(map(str, cmd))}")
    subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def default_python() -> str:
    # explicit build type: uv may pick a free-threaded build for a plain "3.14"
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    return version + ("t" if sysconfig.get_config_var("Py_GIL_DISABLED") else "+gil")


def free_threaded_python(python: str) -> str | None:
    """The free-threaded counterpart of *python* (e.g. "3.14+gil" -> "3.14t"), or None
    if *python* is free-threaded already or not a plain version."""
    if m := re.fullmatch(r"(\d+\.\d+)(\+gil)?", python):
        return m[1] + "t"
    return None


def git_revision(tree: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(tree), "describe", "--always", "--dirty", "--tags"],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or "unknown"


def remove_worktree(tree: Path) -> None:
    if tree.exists():
        sh(["git", "-C", REPO, "worktree", "remove", "--force", tree])
    sh(["git", "-C", REPO, "worktree", "prune"])


@dataclass(frozen=True)
class Candidate:
    """A pytaglib build to benchmark, installed into its own venv in WORK."""

    name: str
    python: str

    def path(self, kind: str) -> Path:
        return WORK / f"{kind}-{self.name}"

    @property
    def venv_python(self) -> Path:
        venv = self.path("venv")
        if sys.platform == "win32":
            return venv / "Scripts" / "python.exe"
        return venv / "bin" / "python"

    @property
    def results(self) -> Path:
        return WORK / f"results-{self.name}.json"

    def prepare(self, source: str | None) -> str:
        """Build (or use) a wheel and install it; returns the benchmarked revision.

        *source* is a path to a wheel, a git revision, or None for the working tree.
        """
        if source is not None and source.endswith(".whl"):
            wheel = Path(source).resolve()
            self.install(wheel)
            return wheel.name
        if source is None:
            tree = REPO
        else:
            tree = self.path("tree")
            remove_worktree(tree)
            log(f"checking out {source} into {tree}")
            sh(["git", "-C", REPO, "worktree", "add", "--detach", tree, source])
        wheel = self.build_wheel(tree)
        revision = git_revision(tree)
        self.install(wheel)
        if tree != REPO:
            remove_worktree(tree)
        return revision

    def build_wheel(self, tree: Path) -> Path:
        out_dir = self.path("wheel")
        env = dict(os.environ)
        env.setdefault("CMAKE_BUILD_PARALLEL_LEVEL", str(os.cpu_count() or 1))
        if out_dir.exists():
            shutil.rmtree(out_dir)
        log(f"building pytaglib wheel from {tree}")
        sh(
            # build the wheel directly, so the bundled TagLib is installed into *tree*
            [
                "uv", "build", "--wheel", "--python", self.python, "--out-dir", out_dir,
                "-C", "cmake.define.PYTAGLIB_BUNDLE_TAGLIB=ON", tree,
            ],
            env=env,
        )  # fmt: skip
        (wheel,) = out_dir.glob("*.whl")
        return wheel

    def install(self, wheel: Path) -> None:
        venv = self.path("venv")
        log(f"setting up {venv}")
        sh(["uv", "venv", "--clear", "--quiet", "--python", self.python, venv])
        sh(
            [
                "uv", "pip", "install", "--quiet", "--python", self.venv_python,
                "--group", "bench", "--reinstall-package", "pytaglib", wheel,
            ],
            cwd=HERE,  # the bench group of *this* checkout, also when comparing
        )  # fmt: skip

    def benchmark(self, revision: str, pytest_args: Sequence[str]) -> report.Results:
        env = dict(os.environ)
        env["PYTAGLIB_BENCH_REVISION"] = revision
        env.setdefault("GLIBC_TUNABLES", GLIBC_TUNABLES)  # ignored by other libcs
        log(f"running benchmarks ({self.name}: pytaglib {revision})")
        sh(
            [
                self.venv_python, "-m", "pytest", HERE, "-p", "no:cacheprovider",
                f"--basetemp={self.path('pytest')}",
                f"--benchmark-json={self.results}", *pytest_args,
            ],
            cwd=REPO,
            env=env,
        )  # fmt: skip
        return report.Results.load(self.results)


def library_notes(lib: type[Library]) -> str:
    notes = []
    if lib.formats is not None:
        notes.append(", ".join(sorted(f.upper() for f in lib.formats)) + " only")
    if missing := [op for op in OPERATIONS if op not in lib.operations()]:
        notes.append("no " + ", ".join(missing))
    if lib.notes:
        notes.append(lib.notes)
    return "; ".join(notes)


def overview() -> list[HelpBlock]:
    """Help text of the CLI, describing what is measured (from the code)."""
    formats = ", ".join(f.label for f in samples.FORMATS.values())
    return [
        "Benchmark pytaglib against other tagging libraries.",
        "Every benchmark starts from a file path and ends with the file closed "
        "again, so it includes opening and parsing the file (from the page "
        "cache). The pytest-benchmark output has one table per operation, format, "
        "and file variant, comparing the libraries. The libraries don't do exactly "
        "the same work (e.g. tinytag skips information it doesn't need, mutagen "
        "parses all ID3 frames on load); the benchmarks compare what each "
        "library's API costs for a given task.",
        ("Operations", OPERATIONS),
        f"Formats: {formats}. Each file is {samples.describe()}, in two variants:",
        ("Variants", {k: v.description for k, v in samples.VARIANTS.items()}),
        (
            "Libraries (see libraries.py for the timed code)",
            {name: library_notes(lib) for name, lib in LIBRARIES.items()},
        ),
        f"The multi-threaded benchmarks process a batch of {BATCH_SIZE} files with "
        f"{', '.join(map(str, THREADS))} threads, which shows whether a library "
        "releases the GIL (or runs well on free-threaded Python).",
        "A full run also benchmarks pytaglib (only) on the free-threaded counterpart "
        "of the Python version (e.g. 3.14t for 3.14), shown as "
        f"{report.REFERENCE_FT}.",
        f"Everything generated (sample files, venvs, wheels, results) goes to "
        f"{WORK.relative_to(REPO)}/, which can be deleted at any time.",
    ]


class OverviewGroup(click.Group):
    """A group whose help text consists of overview() blocks.

    Paragraphs and definition lists are wrapped by click to the terminal width.
    """

    def format_help_text(
        self, ctx: click.Context, formatter: click.HelpFormatter
    ) -> None:
        for block in overview():
            formatter.write_paragraph()
            with formatter.indentation():
                if isinstance(block, str):
                    formatter.write_text(block)
                else:
                    title, items = block
                    with formatter.section(title):
                        formatter.write_dl(list(items.items()))


@click.group(
    cls=OverviewGroup,
    context_settings={"help_option_names": ["-h", "--help"], "max_content_width": 88},
)
def cli() -> None:
    pass


@cli.command(epilog="Arguments after -- are passed to pytest (and disable the report).")
@click.option(
    "--compare",
    metavar="REV_OR_WHEEL",
    help="Also benchmark this git revision (or wheel), and print a before/after "
    "table (REV_OR_WHEEL is 'before', the working tree is 'after').",
)
@click.option(
    "--wheel",
    type=click.Path(exists=True, dir_okay=False),
    help="Benchmark this wheel instead of building the working tree.",
)
@click.option(
    "--python",
    default=default_python(),
    show_default=True,
    help="Python to benchmark with; give the build type (+gil or t).",
)
@click.option("--quick", is_flag=True, help="Shorter, less precise run.")
@click.option("--smoke", is_flag=True, help="Only check that all benchmarks work.")
@click.option("--no-report", is_flag=True, help="Don't update RESULTS.md and README.")
@click.option(
    "--no-free-threaded",
    is_flag=True,
    help="In a full run, don't also benchmark pytaglib on free-threaded Python.",
)
@click.argument("pytest_args", nargs=-1, type=click.UNPROCESSED)
def run(
    compare: str | None,
    wheel: str | None,
    python: str,
    quick: bool,
    smoke: bool,
    no_report: bool,
    no_free_threaded: bool,
    pytest_args: tuple[str, ...],
) -> None:
    """Build pytaglib, benchmark it, and publish the results.

    Builds a wheel of the working tree like the released ones (with a static TagLib,
    PYTAGLIB_BUNDLE_TAGLIB), installs it with the `bench` dependency group (see
    benchmarks/pyproject.toml) into a venv, and runs the benchmarks there. A full run
    takes about 6 minutes; it writes benchmarks/RESULTS.md and the summary in
    README.md. Other runs don't.

    A full run also builds pytaglib for the free-threaded counterpart of --python and
    benchmarks it (pytaglib only), unless --wheel is given or --python is
    free-threaded already.

    With --compare, the revision is built in a temporary git worktree and both are
    benchmarked with this checkout's benchmarks, for pytaglib and taglib-native. The
    latter is compiled against this checkout's TagLib in both runs, so it is a
    control: if its numbers change, the difference comes from the machine.

    Requires uv, CMake, a C++ compiler, ffmpeg (with libmp3lame and libvorbis), and
    git (for --compare).
    """
    args = list(pytest_args)
    if quick:
        args += ["--benchmark-max-time=0.1", "--benchmark-min-rounds=3"]
    if smoke:
        args += ["--benchmark-disable"]
    if compare and not any(a.startswith("-k") for a in args):
        args += ["-k", COMPARE_SELECTION]

    publish = not (compare or smoke or quick or no_report or pytest_args)

    WORK.mkdir(exist_ok=True)
    sources: dict[str, str | None] = {"base": compare} if compare else {}
    sources["head"] = wheel
    candidates = [Candidate(name, python) for name in sources]
    run_args = [args for _ in candidates]
    if publish and not no_free_threaded:
        if wheel:
            log("--wheel given: skipping the free-threaded run (needs another wheel)")
        elif ft_python := free_threaded_python(python):
            sources["ft"] = None
            candidates.append(Candidate("ft", ft_python))
            run_args.append([*args, "-k", FREE_THREADED_SELECTION])
    revisions = [c.prepare(sources[c.name]) for c in candidates]
    results = [
        c.benchmark(rev, a)
        for c, rev, a in zip(candidates, revisions, run_args, strict=True)
    ]

    if smoke:
        return
    if compare:
        before, after = results
        text = "\n\n".join(
            report.compare(before, after, lib) for lib in COMPARED_LIBRARIES
        )
        (WORK / "compare.md").write_text(text + "\n", encoding="utf-8")
        log(f"comparison (also in {WORK / 'compare.md'})")
        click.echo(text)
    elif not publish:
        log(f"results in {candidates[-1].results} (filtered or quick run: no report)")
    else:
        head, *ft = results
        if ft:
            head.add_free_threaded(ft[0])
        report.publish(head)
        log(f"updated {report.RESULTS} and the summary in {report.README}")


@cli.command("report")
@click.argument("json_file", type=click.Path(exists=True, path_type=Path))
@click.option("--no-readme", is_flag=True, help="Don't update the README summary.")
@click.option(
    "--free-threaded",
    metavar="JSON",
    type=click.Path(exists=True, path_type=Path),
    help="Results of a run on free-threaded Python, to add to the report.",
)
def report_command(
    json_file: Path, no_readme: bool, free_threaded: Path | None
) -> None:
    """Regenerate RESULTS.md and the README summary from JSON_FILE.

    JSON_FILE is written by pytest-benchmark, e.g. with
    `pytest benchmarks --benchmark-json=results.json`.
    """
    results = report.Results.load(json_file)
    if free_threaded:
        results.add_free_threaded(report.Results.load(free_threaded))
    report.RESULTS.write_text(report.results_md(results), encoding="utf-8")
    click.echo(f"wrote {report.RESULTS}")
    if not no_readme:
        report.update_readme(results)
        click.echo(f"updated summary in {report.README}")


@cli.command("diff")
@click.argument("before", type=click.Path(exists=True, path_type=Path))
@click.argument("after", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--library",
    type=click.Choice(list(LIBRARIES)),
    default=report.REFERENCE,
    show_default=True,
)
def diff_command(before: Path, after: Path, library: str) -> None:
    """Print a before/after table from two existing result files.

    BEFORE and AFTER are pytest-benchmark JSON files, e.g. `results-base.json` and
    `results-head.json` from benchmarks/.work. This only formats results that were
    already measured; to benchmark two revisions and compare them in one go, use
    `run --compare`.
    """
    results = (report.Results.load(before), report.Results.load(after))
    click.echo(report.compare(*results, library))


if __name__ == "__main__":
    cli()
