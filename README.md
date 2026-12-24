# **pytaglib**

[![PyPI](https://img.shields.io/pypi/v/pytaglib.svg)](https://pypi.org/project/pytaglib/)

pytaglib is a [fast](#performance) Python audio tagging library. It is simple to use, yet full-featured:

- [supports about 20 file formats](https://taglib.org/) including mp3, flac, ogg, wma, and mp4,
- supports arbitrary, non-standard tag names,
- supports multiple values per tag,
- supports reading and writing embedded pictures (cover art).

pytaglib is a very thin wrapper around the mature, widely used [TagLib](https://taglib.org/) C++ library. It supports CPython (including free-threaded) and PyPy on Linux, macOS, and Windows.

## News

_2026-12-24_ pytaglib-4.0.1 has been released.

- fix: close the file when saving at the end of a `with` block fails

_2026-12-23_ pytaglib-4.0.0 has been released.

- much faster on Linux and macOS, and ready for multi-threading and free-threaded Python
- wheels for Python 3.15, PyPy 3.12, ARM64 Linux and Windows, and Intel Macs
- TagLib 2.3.2 in all wheels, with support for Matroska and WebM files and security fixes
- type hints
- improved `pyprinttags` command with JSON output (**breaking:** the text output has changed)

For a full list of changes in this and previous releases, see the [Changelog](CHANGELOG.md).

## Install

Use your favorite Python package manager to install the `pytaglib` package. Example when using [pip](https://pip.pypa.io/en/stable/):

```sh
pip install pytaglib
```

For common platforms (Linux, macOS and Windows, each on x86_64 and ARM), PyPI provides self-contained binary wheels that bundle the native TagLib library. On other platforms, pip falls back to building pytaglib from source, which requires some prerequisites; see [Building from Source](#building-from-source).

### Distribution Packages

Some Linux distributions package pytaglib as well:

- Debian- and Ubuntu-based Linux flavors have binary packages for the Python 3 version, called `python3-taglib`. Unfortunately, they are heavily outdated, so you should install the recent version via `pip` whenever possible.
- Arch Linux has an [AUR package](https://aur.archlinux.org/packages/python-pytaglib/) for pytaglib.

## Usage

```python
>>> import taglib
>>> with taglib.File("/path/to/my/file.mp3", save_on_exit=True) as song:
>>>     song.tags
{'ARTIST': ['piman', 'jzig'], 'ALBUM': ['Quod Libet Test Data'], 'TITLE': ['Silence'], 'GENRE': ['Silence'], 'TRACKNUMBER': ['02/10'], 'DATE': ['2004']}

>>>     song.length
239
>>>     song.tags["ALBUM"] = ["White Album"] # always use lists, even for single values
>>>     del song.tags["DATE"]
>>>     song.tags["GENRE"] = ["Vocal", "Classical"]
>>>     song.tags["PERFORMER:HARPSICHORD"] = ["Ton Koopman"]
>>> # with save_on_exit=True, file will be saved at the end of the 'with' block
```

### Pictures (Cover Art)

pytaglib supports reading and writing embedded pictures (cover art) for formats that support it (MP3, FLAC, etc.):

```python
>>> import taglib
>>> f = taglib.File("song.mp3")

>>> # Read existing pictures
>>> for pic in f.pictures:
...     print(f"{pic.picture_type}: {pic.mime_type}, {len(pic.data)} bytes")
Front Cover: image/jpeg, 50000 bytes

>>> # Add a new picture
>>> with open("cover.jpg", "rb") as img:
...     f.pictures = [taglib.Picture(
...         data=img.read(),
...         mime_type="image/jpeg",
...         picture_type="Front Cover"
...     )]
>>> f.save()

>>> # Remove all pictures
>>> f.pictures = []
>>> f.save()
```

For detailed API documentation, use the docstrings of the `taglib.File` class or view the [source code](src/taglib/_taglib.pyx) directly.

## `pyprinttags`

pytaglib installs the `pyprinttags` command (also available as `python -m taglib`). It prints all metadata of one or more specified audio files:

```console
$ pyprinttags song.mp3
song.mp3:
  tags:
    ARTIST = Artist
    TITLE  = Title
  audio:
    length      = 222.198 s
    bitrate     = 233 kbit/s
    sample rate = 44100 Hz
    channels    = 2
  non-textual data:
    PICTURE[0] = data=<50000 bytes>, description=, mimeType=image/jpeg, pictureType=Front Cover
```

For scripts, use `--json`:

```console
$ pyprinttags --json *.mp3 | jq -r '.tags.TITLE[0]'
Title
```

## Performance

The table compares typical operations with other Python tagging libraries, and with using TagLib from C++ directly (`taglib-native`), using a wheel built like the released ones. See [benchmarks](benchmarks/README.md) for details and [all results](benchmarks/RESULTS.md).

<!-- benchmark-summary-start -->

|                                                 |            read | read (with cover) |     read cover |          write | read, 4 threads [^threads] |
| ----------------------------------------------- | --------------: | ----------------: | -------------: | -------------: | -------------------------: |
| pytaglib                                        |    99.7 µs (1×) |       148 µs (1×) |    175 µs (1×) |    208 µs (1×) |                 49 µs (1×) |
| pytaglib (free-threaded)                        | 96.8 µs (0.97×) |       148 µs (1×) | 173 µs (0.99×) |    207 µs (1×) |            27.2 µs (0.55×) |
| [taglib-native](https://taglib.org)             | 79.1 µs (0.79×) |    127 µs (0.86×) | 131 µs (0.75×) | 165 µs (0.79×) |            22.3 µs (0.46×) |
| [mutagen](https://github.com/quodlibet/mutagen) |   663 µs (6.6×) |    1.16 ms (7.8×) |   1.05 ms (6×) |    836 µs (4×) |              1.98 ms (41×) |
| [tinytag](https://github.com/tinytag/tinytag)   |   139 µs (1.4×) |       153 µs (1×) |  192 µs (1.1×) |              – |              425 µs (8.7×) |
| [eyed3](https://github.com/nicfit/eyeD3)        |   766 µs (7.7×) |    1.09 ms (7.4×) | 1.07 ms (6.1×) | 1.74 ms (8.4×) |              2.21 ms (45×) |
| [pyav](https://github.com/PyAV-Org/PyAV)        |   781 µs (7.8×) |    15.6 ms (106×) |  15.8 ms (90×) |              – |              221 µs (4.5×) |

AMD Ryzen 5 3400G, CPython 3.14.10, TagLib 2.3. Median time for an MP3 file; factors in parentheses are relative to pytaglib (lower is better). Other formats can differ a lot (for example, Ogg Vorbis files with cover art); see the [full results](benchmarks/RESULTS.md).

pytaglib (free-threaded): the same on free-threaded CPython 3.14.11, pytaglib v4.0.0.

[^threads]: Total time of reading 64 MP3 files with 4 threads, divided by 64. Threads help if this is less than the time in the _read_ column.

<!-- benchmark-summary-end -->

## Building from Source

You can build from a clone of this repository or from the source distribution (sdist) on PyPI, which pip does when no binary wheel matches.

Pytaglib wraps the native (C++) [TagLib](https://taglib.org) library, so building requires Python development files, a C++ compiler, [CMake](https://cmake.org) and TagLib itself. TagLib can come from two places:

- **System TagLib** (default; Linux and macOS): the build uses an installed TagLib, version 2.0 or newer, including its development headers and CMake package config, and links it dynamically. If TagLib is installed in a non-standard location, set the `CMAKE_PREFIX_PATH` environment variable to its installation prefix.
- **Bundled TagLib** (all platforms; required on Windows): the build downloads TagLib, compiles it, and links it statically, so the result does not depend on an installed TagLib. This is how the official wheels are built. Enable it by passing the option `-C cmake.define.PYTAGLIB_BUNDLE_TAGLIB=ON` to any of the build commands below.

### Prerequisites

On **Linux and macOS**, install a C++ compiler and, for the system TagLib, these packages:

- Ubuntu, Mint and other Debian-based distributions: `libtag-dev` and `python3-dev`
- Fedora and friends: `taglib-devel` and `python3-devel`
- macOS: `brew install taglib`

On **Windows**:

1. Install the [Build Tools for Visual Studio](https://visualstudio.microsoft.com/downloads/) (or the full Visual Studio IDE) with the _Desktop development with C++_ workload. Make sure the _C++ CMake tools for Windows_ component is selected (it is by default).
2. Run all build commands from the _Developer Command Prompt for VS_ (or _Developer PowerShell for VS_), which puts the compiler and CMake on the `PATH`.

### Building

There are two ways to build, depending on what you need the result for:

- **Build and install in one step**: pip compiles pytaglib and installs it into the current Python environment; no wheel file is kept. Run from the repository root:

  ```sh
  pip install .                                           # system TagLib
  pip install . -C cmake.define.PYTAGLIB_BUNDLE_TAGLIB=ON # bundled TagLib
  ```

  To build from the PyPI sdist instead of a repository clone, replace `.` with `pytaglib --no-binary pytaglib`. With [uv](https://docs.astral.sh/uv/), `uv pip install` takes the same arguments.

  In a uv-managed project, `uv add pytaglib` builds from the sdist automatically if no wheel matches. To select the bundled TagLib there, add this to the project's `pyproject.toml`, so that it applies to every later `uv sync` as well:

  ```toml
  [tool.uv.config-settings-package]
  pytaglib = { "cmake.define.PYTAGLIB_BUNDLE_TAGLIB" = "ON" }
  ```

- **Build a wheel file**: a PEP-517 build frontend such as [build](https://github.com/pypa/build) or [uv](https://docs.astral.sh/uv/) compiles pytaglib into a wheel in the `dist` directory, without installing it. You can then install that wheel with pip, e.g. on other machines with the same platform and Python version. (Wheels for publishing, which must work across Linux distributions and Python versions, are built with [cibuildwheel](https://cibuildwheel.pypa.io) instead, configured in `pyproject.toml`.) Run from the repository root:

  ```sh
  python -m build  # or: uv build
  python -m build -C cmake.define.PYTAGLIB_BUNDLE_TAGLIB=ON  # or: uv build -C …
  ```

  When creating a package for a Linux distribution, use `python -m build --wheel --no-isolation`. By default, the build frontend downloads the build dependencies (scikit-build-core, Cython, cython-cmake) from PyPI into a temporary, isolated environment; `--no-isolation` makes it use the versions installed on the system instead, as distribution build environments usually require.

## Development

To start hacking (contributions welcome!), clone the repository and set up a project environment with your favorite tool. I use [uv](https://docs.astral.sh/uv/), where you should need only two commands for most workflows:

```sh
# set up virtual environment, build the extension (scikit-build-core: CMake + Cython)
uv sync --reinstall

# run tests
uv run pytest
```

Formatting and linting (ruff, cython-lint, rumdl), type checks (mypy) and the tests are configured as git hooks in `.pre-commit-config.yaml`. I recommend running them locally with [prek](https://github.com/j178/prek):

```sh
# install the git hook once; it then runs on every commit
uvx prek install
```

If your PR changes anything user-visible, add a line to the _Unreleased_ section at the top of the [Changelog](CHANGELOG.md).

In any PR that may affect performance, [re-run benchmarks and commit their results](benchmarks/README.md#performance-relevant-prs).

### Continuous Integration

On PRs, CI only builds and tests a selection of wheels. It covers each operating system, x86_64 and ARM64, glibc and musl, the oldest and newest CPython, free-threaded CPython and PyPy at least once, but not all combinations. All wheels are built for release tags, or on demand for any branch in this repository:

```sh
gh workflow run default.yml --ref <branch>
```

Do this for PRs that change the build, such as updates of TagLib or cibuildwheel.

### Use of AI Coding Tools

I use AI coding assistants when working on pytaglib. Every change is nonetheless understood and reviewed by me, line by line, before it is merged; nothing lands in this repository unreviewed.

### Versioning and Releases

pytaglib follows [Semantic Versioning](https://semver.org/). Support for Python versions that have reached end of life may be dropped in minor releases.

Updates of the TagLib version bundled in the binary wheels bump the same version component as in TagLib itself, i.e. a new TagLib patch/minor/major version leads to a new pytaglib patch/minor/major version.

Releases are made manually:

1. Open a dedicated release PR from a branch `chore/vX.Y.Z` that
   - updates the version in `pyproject.toml`,
   - renames the _Unreleased_ section of the [Changelog](CHANGELOG.md) to `pytaglib X.Y.Z (YYYY-MM-DD)` and adds a new, empty _Unreleased_ section above it,
   - updates the _News_ section above.

2. After merging, [build all wheels](#continuous-integration) on `main`, and fix any problems in another PR.

3. Create and push a tag `vX.Y.Z` on `main`. CI then builds the wheels again and publishes them to PyPI.

4. Turn the tag into a GitHub release titled `vX.Y.Z (YYYY-MM-DD)`, with the release's changelog entries as notes.

## Contact

For bug reports or feature requests, please use the [issue tracker](https://github.com/supermihi/pytaglib/issues) on GitHub. For anything else, contact me by [email](mailto:michaelhelmling@posteo.de).
