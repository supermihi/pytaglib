# **pytaglib**

[![PyPI](https://img.shields.io/pypi/v/pytaglib.svg)](https://pypi.org/project/pytaglib/)

pytaglib is a [Python](https://www.python.org) audio tagging library. It is cross-platform and very simple to use yet fully featured:

- [supports more than a dozen file formats](https://taglib.org/) including mp3, flac, ogg, wma, and mp4,
- supports arbitrary, non-standard tag names,
- supports multiple values per tag,
- supports reading and writing embedded pictures (cover art).

pytaglib is a very thin wrapper around the fast and rock-solid [TagLib](https://taglib.org/) C++ library.

## News

_2026-02-03_ pytaglib-3.2.0 has been released.

- add support for embedded pictures and other binary data
- drop support for Python 3.9 (EOL)

For a full list of changes in this and previous releases, see the [Changelog](CHANGELOG.md).

## Install

Use your favorite Python package manager to install the `pytaglib` package. Example when using [pip](https://pip.pypa.io/en/stable/):

```sh
pip install pytaglib
```

In most cases, this should pick a provided binary wheel that bundles the native TagLib library suitable for your platform. If it doesn't, and the installation fails, see [below](#installation-notes).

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

For detailed API documentation, use the docstrings of the `taglib.File` class or view the [source code](src/taglib.pyx) directly.

## `pyprinttags`

This package also installs the `pyprinttags` script. It takes one or more files as command-line parameters and will display all known metadata of that files on the terminal.

## Installation Notes

Things are a bit more complicated than usual with Python because pytaglib requires the native (C++) TagLib library.

If there are no binary wheels for your platform, or you want to manually compile pytaglib, you will need to have Taglib installed with development headers, and also development tools for Python.

On Ubuntu, Mint and other Debian-Based distributions, install the `libtag-dev` and `python3-dev` packages. On Fedora and friends, these are called `taglib-devel` and `python3-devel`, respectively. On a Mac, use HomeBrew to install the `taglib` package. For Windows, see below.

As an alternative, run `python build_native_taglib.py` in this directory to automatically download and build the TagLib version used for the official wheels into the `lib/taglib-cpp` subdirectory (also works on Windows).

This requires Python and a suitable compiler to be installed; specific instructions are beyond the scope of this README.

### Linux: Distribution-Specific Packages

- Debian- and Ubuntu-based linux flavors have binary packages for the Python 3 version, called `python3-taglib`. Unfortunately, they are heavily outdated, so you should install the recent version via `pip` whenever possible.
- For Arch users, there is a [package](https://aur.archlinux.org/packages/python-pytaglib/) in the user repository (AUR).

### Manual Compilation: General

To create a binary wheel for your platform, use any PEP-517 compatible build frontend. Example using [build](https://github.com/pypa/build):

```sh
python -m build
```

or with uv:

```sh
uv build
```

which will place the wheel inside the `dist` directory.

### Compilation: Windows

Binary wheels are available for 64-bit Windows (x64 and ARM64), so compiling is only needed for development.

1. Install the [Build Tools for Visual Studio](https://visualstudio.microsoft.com/downloads/) (or the full Visual Studio IDE) with the _Desktop development with C++_ workload. Make sure the _C++ CMake tools for Windows_ component is selected (it is by default).
2. Open the _Developer Command Prompt for VS_ (or _Developer PowerShell for VS_), which puts CMake on the `PATH`, and navigate to the _pytaglib_ repository.
3. Run `python build_native_taglib.py` to download and build the TagLib version used for the official wheels.
4. Run `pip install .` (or use `uv`, see [Development](#development)).

## Development

To start hacking (contributions welcome!), clone the repository and set up a project environment with your favorite tool. I use [uv](https://docs.astral.sh/uv/), where you should need only two commands for most workflows:

```sh
# set up virtual environment, run cythonize, compile
uv sync --reinstall

# run tests
uv run pytest
```

Formatting and linting (ruff, cython-lint, rumdl) and the tests are configured as git hooks in `.pre-commit-config.yaml`. I recommend running them with [prek](https://github.com/j178/prek):

```sh
# install the git hook once; it then runs on every commit
uvx prek install
```

If your PR changes anything user-visible, add a line to the _Unreleased_ section at the top of the [Changelog](CHANGELOG.md).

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

2. After merging, create and push a tag `vX.Y.Z` on `main`. CI then builds the wheels and publishes them to PyPI.

3. Turn the tag into a GitHub release titled `vX.Y.Z (YYYY-MM-DD)`, with the release's changelog entries as notes.

## Contact

For bug reports or feature requests, please use the [issue tracker](https://github.com/supermihi/pytaglib/issues) on GitHub. For anything else, contact me by [email](mailto:michaelhelmling@posteo.de).
