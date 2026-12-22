"""Markdown reports from pytest-benchmark JSON files.

All numbers are based on the median, which is robust against scheduling outliers.
Results of pytaglib on free-threaded Python (a separate run) can be added to those of
a normal run; they appear as library "pytaglib (free-threaded)".
"""

import json
import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from statistics import geometric_mean
from typing import Any

from libraries import LIBRARIES
from samples import FORMATS
from settings import BATCH_SIZE, README, RESULTS, THREADS

REFERENCE = "pytaglib"
REFERENCE_FT = "pytaglib (free-threaded)"
SUMMARY_THREADS = 4
SUMMARY_FORMAT = "mp3"

SUMMARY_START = "<!-- benchmark-summary-start -->"
SUMMARY_END = "<!-- benchmark-summary-end -->"

SINGLE_THREADED: dict[tuple[str, str | None], str] = {
    ("test_read", "plain"): "Read tags and duration",
    ("test_read", "cover"): "Read tags and duration (file with cover art)",
    ("test_read_picture", None): "Read cover art",
    ("test_write", "plain"): "Write title",
    ("test_write", "cover"): "Write title (file with cover art)",
}
"""(test, variant) -> title"""
MULTI_THREADED: dict[str, str] = {
    "test_threaded_read": "Read tags and duration",
    "test_threaded_read_picture": "Read cover art",
    "test_threaded_write": "Write title",
}


type Key = tuple[str, str, str, str | None, int | None]
"""(test, library, fmt, variant, threads)"""


class Results:
    """The results of one benchmark run."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.machine: dict[str, Any] = data["machine_info"]
        self.datetime: str = data["datetime"]
        self.median: dict[Key, float] = {}
        """Median in seconds."""
        self.free_threaded: Results | None = None
        for bench in data["benchmarks"]:
            test = bench["name"].split("[")[0]
            p = bench["params"]
            key = (test, p["library"], p["fmt"], p.get("variant"), p.get("threads"))
            self.median[key] = bench["stats"]["median"]

    @classmethod
    def load(cls, path: Path) -> Results:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def get(
        self,
        test: str,
        library: str,
        fmt: str,
        variant: str | None = None,
        threads: int | None = None,
    ) -> float | None:
        return self.median.get((test, library, fmt, variant, threads))

    def add_free_threaded(self, ft: Results) -> None:
        """Add the reference library's results of a run on free-threaded Python, as
        library REFERENCE_FT."""
        self.free_threaded = ft
        for (test, lib, *rest), median in ft.median.items():
            if lib == REFERENCE:
                self.median[(test, REFERENCE_FT, *rest)] = median

    def libraries(self) -> list[str]:
        present = {key[1] for key in self.median}
        order = list(LIBRARIES)
        order.insert(order.index(REFERENCE) + 1, REFERENCE_FT)
        return [lib for lib in order if lib in present]


def fmt_time(seconds: float) -> str:
    if seconds >= 1:
        return f"{seconds:.2f} s"
    if seconds >= 1e-3:
        return f"{seconds * 1e3:.3g} ms"
    return f"{seconds * 1e6:.3g} µs"


def fmt_factor(factor: float) -> str:
    return f"{factor:.2g}×" if factor < 10 else f"{factor:.0f}×"


def relative_cell(
    r: Results,
    test: str,
    library: str,
    fmt: str,
    variant: str | None,
    threads: int | None = None,
) -> str:
    """Time per file and factor relative to the reference library, e.g.
    "339 µs (1.1×)"."""
    t = r.get(test, library, fmt, variant, threads)
    ref = r.get(test, REFERENCE, fmt, variant, threads)
    if not t or not ref:
        return "–"
    # the multi-threaded benchmarks measure a whole batch
    per_file = t / BATCH_SIZE if threads else t
    return f"{fmt_time(per_file)} ({fmt_factor(t / ref)})"


def table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    """Render a Markdown table with aligned columns (first column left-aligned)."""
    all_rows = [list(header), *map(list, rows)]
    widths = [max(len(row[i]) for row in all_rows) for i in range(len(header))]

    def line(cells: Sequence[str]) -> str:
        padded = [
            c.ljust(w) if i == 0 else c.rjust(w)
            for i, (c, w) in enumerate(zip(cells, widths, strict=True))
        ]
        return "| " + " | ".join(padded) + " |"

    sep = ["-" * widths[0]] + ["-" * (w - 1) + ":" for w in widths[1:]]
    sep_line = "| " + " | ".join(sep) + " |"
    return "\n".join([line(all_rows[0]), sep_line, *map(line, all_rows[1:])])


def pretty_revision(rev: str | None) -> str:
    """Turn ``git describe`` output into e.g. "v3.2.0 + 40 commits (587a5da)"."""
    if not rev:
        return "?"
    rev, dirty, _ = rev.partition("-dirty")
    if m := re.fullmatch(r"(.+)-(\d+)-g([0-9a-f]+)", rev):
        tag, n, sha = m.groups()
        text = f"{tag} + {n} commit{'s' if n != '1' else ''} ({sha})"
    else:
        text = rev  # exactly a tag, or a bare commit hash
    return text + (", with uncommitted changes" if dirty else "")


def machine_line(r: Results) -> str:
    m = r.machine
    gil = "" if m.get("gil_enabled", True) else " (free-threaded, GIL disabled)"
    return (
        f"{m['cpu'].get('brand_raw', m.get('processor', '?'))}, "
        f"{m['python_implementation']} {m['python_version']}{gil}, "
        f"TagLib {m.get('taglib_version', '?')}"
    )


def speedup(r: Results, test: str, library: str, threads: int) -> float | None:
    ratios = []
    for f in FORMATS:
        single = r.get(test, library, f, None, 1)
        multi = r.get(test, library, f, None, threads)
        if single and multi:
            ratios.append(single / multi)
    return geometric_mean(ratios) if ratios else None


def linked(library: str) -> str:
    url = LIBRARIES[library].url if library in LIBRARIES else None
    return f"[{library}]({url})" if url else library


def summary(r: Results) -> str:
    n = SUMMARY_THREADS
    columns: list[tuple[str, tuple[str, str | None, int | None]]] = [
        ("read", ("test_read", "plain", None)),
        ("read (with cover)", ("test_read", "cover", None)),
        ("read cover", ("test_read_picture", None, None)),
        ("write", ("test_write", "plain", None)),
        (f"read, {n} threads [^threads]", ("test_threaded_read", None, n)),
    ]
    header = ["", *(c[0] for c in columns)]
    rows = []
    for lib in r.libraries():
        row = [linked(lib)]
        for _, (test, variant, threads) in columns:
            row.append(relative_cell(r, test, lib, SUMMARY_FORMAT, variant, threads))
        rows.append(row)
    notes = [
        f"{machine_line(r)}. Median time for an MP3 file; factors in parentheses are "
        f"relative to {REFERENCE} (lower is better). Other formats can differ a lot "
        "(for example, Ogg Vorbis files with cover art); see the "
        "[full results](benchmarks/RESULTS.md).",
        f"[^threads]: Total time of reading {BATCH_SIZE} MP3 files with {n} threads, "
        f"divided by {BATCH_SIZE}. Threads help if this is less than the time in the "
        "_read_ column.",
    ]
    if r.free_threaded:
        notes.insert(1, free_threaded_note(r.free_threaded))
    return table(header, rows) + "\n\n" + "\n\n".join(notes)


def free_threaded_note(ft: Results) -> str:
    m = ft.machine
    gil = " (but the GIL was enabled!)" if m.get("gil_enabled", True) else ""
    rev = pretty_revision(m.get("pytaglib_revision"))
    return (
        f"{REFERENCE_FT}: the same on free-threaded {m['python_implementation']} "
        f"{m['python_version']}{gil}, pytaglib {rev}."
    )


def update_readme(r: Results) -> None:
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(SUMMARY_START) + ".*?" + re.escape(SUMMARY_END), re.DOTALL
    )
    if not pattern.search(text):
        raise SystemExit(f"markers {SUMMARY_START} / {SUMMARY_END} not in {README}")
    block = f"{SUMMARY_START}\n\n{summary(r)}\n\n{SUMMARY_END}"
    README.write_text(pattern.sub(lambda _: block, text), encoding="utf-8")


def single_threaded_table(r: Results, test: str, variant: str | None) -> str:
    rows = []
    for lib in r.libraries():
        row = [lib, *(relative_cell(r, test, lib, f, variant) for f in FORMATS)]
        if any(c != "–" for c in row[1:]):
            rows.append(row)
    return table(["", *(f.upper() for f in FORMATS)], rows)


def multi_threaded_tables(r: Results, test: str) -> tuple[str, str]:
    speedups: list[list[str]] = []
    absolute: list[list[str]] = []
    for lib in r.libraries():
        if not any(r.get(test, lib, f, None, 1) for f in FORMATS):
            continue
        factors = [speedup(r, test, lib, n) for n in THREADS]
        speedups.append([lib, *(fmt_factor(s) if s else "–" for s in factors)])
        for f in FORMATS:
            times = [r.get(test, lib, f, None, n) for n in THREADS]
            if any(times):
                cells = [fmt_time(t) if t else "–" for t in times]
                # e.g. "pytaglib (MP3)", "pytaglib (free-threaded, MP3)"
                label = (
                    f"{lib[:-1]}, {f.upper()})"
                    if lib.endswith(")")
                    else f"{lib} ({f.upper()})"
                )
                absolute.append([label, *cells])
    header = ["", *(f"{n} thread{'s' if n > 1 else ''}" for n in THREADS)]
    return table(header, speedups), table(header, absolute)


def details(summary_line: str, body: str) -> str:
    return f"<details>\n<summary>{summary_line}</summary>\n\n{body}\n\n</details>"


def results_md(r: Results) -> str:
    m = r.machine
    versions = ", ".join(f"{k} {v}" for k, v in m.get("library_versions", {}).items())
    parts = [
        "# Benchmark Results",
        "<!-- generated by benchmarks/report.py, do not edit -->",
        f"- Machine: {machine_line(r)}\n"
        f"- pytaglib: {pretty_revision(m.get('pytaglib_revision'))}\n"
        f"- Libraries: {versions}\n"
        f"- Date: {r.datetime[:10]}"
        + (f"\n- {free_threaded_note(r.free_threaded)}" if r.free_threaded else ""),
        "`uv run bench --help` describes what is measured. Times are "
        f"medians; factors in parentheses are relative to {REFERENCE} for the same "
        "format (lower is better).",
        "## Single-Threaded",
    ]
    for (test, variant), title in SINGLE_THREADED.items():
        if any(k[0] == test for k in r.median):
            parts.append(details(title, single_threaded_table(r, test, variant)))
    parts.append("## Multi-Threaded")
    parts.append(
        f"Speedup of processing a batch of {BATCH_SIZE} files with *n* threads "
        "compared to one thread (geometric mean over formats; higher is better). "
        "Expand for the absolute time per batch."
    )
    for test, title in MULTI_THREADED.items():
        if any(k[0] == test for k in r.median):
            speedups, absolute = multi_threaded_tables(r, test)
            parts.append(f"### {title}\n\n{speedups}")
            parts.append(details("Time per batch", absolute))
    return "\n\n".join(parts) + "\n"


def compare(before: Results, after: Results, library: str) -> str:
    """Markdown table: median times of *library* in two runs, per operation/format."""
    cases: list[tuple[str, str, str | None, int | None]] = [
        (title, test, variant, None)
        for (test, variant), title in SINGLE_THREADED.items()
    ]
    cases += [
        (f"{title} ({BATCH_SIZE} files, {n} threads)", test, None, n)
        for test, title in MULTI_THREADED.items()
        for n in THREADS
        if n > 1  # a single thread is covered by the single-threaded benchmarks
    ]
    rows = []
    for title, test, variant, threads in cases:
        row = [title]
        for f in FORMATS:
            b = before.get(test, library, f, variant, threads)
            a = after.get(test, library, f, variant, threads)
            if a and b:
                row.append(f"{fmt_time(b)} → {fmt_time(a)} ({fmt_factor(b / a)})")
            else:
                row.append("–")
        if any(c != "–" for c in row[1:]):
            rows.append(row)
    revs = [
        pretty_revision(run.machine.get("pytaglib_revision")) for run in (before, after)
    ]
    machines = {machine_line(before), machine_line(after)}
    note = (
        f"Median time of {library}, {revs[0]} → {revs[1]} (speedup; higher is "
        f"better). {' / '.join(sorted(machines))}."
    )
    return table(["", *(f.upper() for f in FORMATS)], rows) + "\n\n" + note


def publish(r: Results) -> None:
    """Write RESULTS.md and update the summary in the README."""
    RESULTS.write_text(results_md(r), encoding="utf-8")
    update_readme(r)
