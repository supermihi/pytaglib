# Benchmarks

Performance benchmarks for common tagging operations, comparing pytaglib with other Python tagging libraries and with TagLib's native C++ API, written with [pytest-benchmark](https://pytest-benchmark.readthedocs.io/). The [results](RESULTS.md) are summarized in the main [README](../README.md#performance).

## Running

`bench.py` is a command-line interface that builds a pytaglib wheel like the released ones, installs it into a dedicated virtual environment with the libraries to compare with, and runs the benchmarks there. Its help describes what is measured and all options:

```sh
# inside benchmarks/
uv run bench --help
uv run bench run --help

uv run bench run                  # full run, updates the published results
uv run bench run --compare main   # build and benchmark main and the working tree, print a before/after table for a PR
uv run bench run --python 3.14t   # free-threaded Python
uv run bench run -- -k "read and mp3"  # pytest arguments after --
uv run bench diff before.json after.json  # table from two existing result files
```

Everything the benchmarks generate (sample audio files, virtual environments, wheels, and results) goes to `benchmarks/.work`, which can be deleted at any time.

## Performance-relevant PRs

If a PR may affect performance (changes to `src/`, the TagLib version or its build, …):

1. In `benchmarks/`, run `uv run bench run --compare main` on an otherwise idle machine, and put the resulting table (also written to `benchmarks/.work/compare.md`) into the PR description.
2. Run `uv run bench run`, and commit the updated `benchmarks/RESULTS.md` and `README.md`.

Results are only comparable on the same machine, which is why the comparison always builds and benchmarks both revisions.

## Developing the benchmarks

When working on the benchmarks themselves, run them directly with pytest, using the development build:

```sh
# inside benchmarks/
uv run --group dev pytest . -k "read and mp3"
uv run --group dev pytest . --benchmark-disable  # without timing
```

The native baseline is then compiled against `build/bundled-taglib` (if present) or the system TagLib.
