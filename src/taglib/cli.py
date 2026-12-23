# Copyright 2017 Michael Helmling, michaelhelmling@posteo.de
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
"""The ``pyprinttags`` command: print the metadata of audio files.

Besides being a small example of how to use pytaglib, this is a handy tool for
showing *all* metadata of a file, while most taggers only display the set of tags
they know about. Also available as ``python -m taglib``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from typing import TypedDict

import taglib

PROG = "pyprinttags"


class FileInfo(TypedDict):
    """All metadata of a file, using the attribute names of ``taglib.File`` as keys."""

    path: str
    tags: dict[str, list[str]]
    length: float
    bitrate: int
    sampleRate: int
    channels: int
    complex_properties: dict[str, list[taglib.VariantMap]]
    unsupported: list[str]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface; returns the process exit code."""
    args = _parser().parse_args(argv)
    try:
        success = _print_files(args.files, as_json=args.json)
        sys.stdout.flush()
    except BrokenPipeError:
        # The reader is gone (e.g. `pyprinttags ... | head`). Redirect stdout, as the
        # interpreter would otherwise fail again when flushing it at exit.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    return 0 if success else 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG, description="Print all metadata of one or more audio files."
    )
    parser.add_argument("files", nargs="+", metavar="FILE", help="audio file(s)")
    parser.add_argument(
        "--json", action="store_true", help="print one JSON object per file and line"
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version="%(prog)s (pytaglib {}, TagLib {}.{})".format(
            taglib.version, *taglib.taglib_version()
        ),
    )
    return parser


def _print_files(paths: Iterable[str], as_json: bool) -> bool:
    """Print all readable files; returns whether that were all of them."""
    success = True
    separator = ""
    for path in paths:
        try:
            with taglib.File(path) as file:
                info = _read_info(file)
        except OSError as e:
            print(f"{PROG}: {e}", file=sys.stderr)
            success = False
            continue
        if as_json:
            print(json.dumps(info, default=_summarize_bytes))
        else:
            print(end=separator)
            _print_text(info)
            separator = "\n"
    return success


def _read_info(file: taglib.File) -> FileInfo:
    """Collect all metadata of an open file."""
    return {
        "path": str(file.path),
        "tags": file.tags,
        "length": file.length,
        "bitrate": file.bitrate,
        "sampleRate": file.sampleRate,
        "channels": file.channels,
        "complex_properties": {
            key: file.complex_properties(key) for key in file.complex_property_keys
        },
        "unsupported": file.unsupported,
    }


def _summarize_bytes(value: object) -> dict[str, int]:
    """JSON fallback: represent binary data, e.g. of pictures, by its size."""
    if isinstance(value, bytes):
        return {"size": len(value)}
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


def _print_text(info: FileInfo) -> None:
    print(f"{info['path']}:")
    tags = [(key, value) for key, values in info["tags"].items() for value in values]
    if tags:
        _print_section("tags", tags)
    else:
        print("  tags: (none)")
    _print_section(
        "audio",
        [
            ("length", f"{info['length']:.3f} s"),
            ("bitrate", f"{info['bitrate']} kbit/s"),
            ("sample rate", f"{info['sampleRate']} Hz"),
            ("channels", str(info["channels"])),
        ],
    )
    non_text = [
        (f"{key}[{i}]", _format_variant(value))
        for key, values in info["complex_properties"].items()
        for i, value in enumerate(values)
    ]
    if non_text:
        _print_section("non-textual data", non_text)
    if info["unsupported"]:
        print("  unsupported:")
        for item in info["unsupported"]:
            print(f"    {item}")


def _print_section(title: str, rows: Sequence[tuple[str, str]]) -> None:
    print(f"  {title}:")
    width = max(len(key) for key, _ in rows)
    for key, value in rows:
        print(f"    {key.ljust(width)} = {value}")


def _format_variant(value: taglib.Variant) -> str:
    """Compactly render a non-textual value; binary data is summarized."""
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    if isinstance(value, Mapping):
        return ", ".join(f"{k}={_format_variant(v)}" for k, v in value.items())
    return str(value)
