# Benchmarks

Performance benchmarks for common tagging operations, comparing pytaglib with other Python tagging libraries and with TagLib's native C++ API, written with [pytest-benchmark](https://pytest-benchmark.readthedocs.io/). The [results](RESULTS.md) are summarized in the main [README](../README.md#performance).

## Running

`bench.py` is a command-line interface that builds a pytaglib wheel like the released ones, installs it into a dedicated virtual environment with the libraries to compare with, and runs the benchmarks there. Its help describes what is measured and all options:

```sh
# inside benchmarks/
uv run bench --help
uv run bench run --help

uv run bench run                  # benchmark all libraries, update the published results
uv run bench run --python 3.14t   # the same on free-threaded Python
uv run bench run -- -k "read and mp3"  # pytest arguments after --; doesn't update the published results
uv run bench compare main         # benchmark only pytaglib, on main and the working tree; print a before/after table
uv run bench diff before.json after.json  # the same table from two existing result files
```

`bench run` also benchmarks pytaglib (only) on the free-threaded counterpart of the Python version (e.g. 3.14t for 3.14), with a wheel built for it; its results appear as library `pytaglib (free-threaded)`. `--no-free-threaded` skips that run.

On a free-threaded build, importing an extension module that doesn't declare free-threading support re-enables the GIL **for the whole process**, which affects all libraries. The pytest header shows whether the GIL is enabled (and warns in that case). `PYTHON_GIL=0` forces it off, at your own risk.

`bench run` and `bench compare` set `GLIBC_TUNABLES` so that glibc's `malloc` keeps freed memory instead of returning it to the kernel (Linux with glibc only; a value you set yourself takes precedence). With the default settings, it depends on the heap layout whether the large buffers for cover art are returned and page-faulted in again for every file, which randomly makes writing files with cover art up to 3 times slower. The setting makes results reproducible, but absolute times can be lower than in an application using the defaults.

Everything the benchmarks generate (sample audio files, virtual environments, wheels, and results) goes to `benchmarks/.work`, which can be deleted at any time.

## Performance-relevant PRs

If a PR may affect performance (changes to `src/`, the TagLib version or its build, …):

1. In `benchmarks/`, run `uv run bench compare main` on an otherwise idle machine, and put the resulting table (also written to `benchmarks/.work/compare.md`) into the PR description.
2. Run `uv run bench run`, and commit the updated `benchmarks/RESULTS.md` and `README.md`.

Results are only comparable on the same machine, which is why the comparison always builds and benchmarks both revisions.

## Developing the benchmarks

When working on the benchmarks themselves, run them directly with pytest, using the development build:

```sh
# inside benchmarks/
uv run --group dev pytest . -k "read and mp3"
uv run --group dev pytest . --benchmark-disable  # without timing
```

This doesn't set `GLIBC_TUNABLES` (see above), so don't rely on the timings for files with cover art.

The native baseline is then compiled against `build/bundled-taglib` (if present) or the system TagLib.
