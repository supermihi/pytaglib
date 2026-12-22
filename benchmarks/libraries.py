"""Adapters giving the compared tagging libraries a uniform interface.

Importing this module doesn't import any of the libraries; that happens when an
adapter is instantiated.
"""

import base64
import ctypes
import os
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

type Op = Callable[..., object]
type LibraryOp = Callable[[str, str, str], Op]
"""Type of the ``library_op`` fixture: (library, operation, format) -> operation."""

OPERATIONS = {
    "read": "read all textual tags and the duration",
    "read_picture": "read the embedded front cover's data",
    "write_title": "change the title tag and save the file",
}
"""Operation (method of :class:`Library`) -> description."""


class Library(ABC):
    """A tagging library under comparison.

    Every operation starts from a file path and ends with the file closed again.
    Where a library offers both a format-specific and a generic API, the generic one
    is used, because that is what pytaglib offers (and what a music library
    application would use).
    """

    name: ClassVar[str]
    url: ClassVar[str | None] = None
    notes: ClassVar[str] = ""
    formats: ClassVar[frozenset[str] | None] = None
    """Supported formats; None: all."""

    @abstractmethod
    def read(self, path: Path) -> object: ...

    def read_picture(self, path: Path) -> object:
        raise NotImplementedError

    def write_title(self, path: Path, title: str) -> None:
        raise NotImplementedError

    @classmethod
    def operations(cls) -> list[str]:
        """The operations this library implements."""
        return [op for op in OPERATIONS if getattr(cls, op) is not getattr(Library, op)]

    def operation(self, name: str, fmt: str) -> Op | None:
        """Return the given operation, or None if unsupported (for that format)."""
        if self.formats is not None and fmt not in self.formats:
            return None
        return getattr(self, name) if name in self.operations() else None


class Pytaglib(Library):
    name = "pytaglib"
    notes = "this project"

    def __init__(self) -> None:
        import taglib

        self.taglib = taglib

    def read(self, path: Path) -> object:
        with self.taglib.File(path) as f:
            return f.tags, f.length

    def read_picture(self, path: Path) -> object:
        with self.taglib.File(path) as f:
            return f.pictures[0].data

    def write_title(self, path: Path, title: str) -> None:
        with self.taglib.File(path) as f:
            f.tags["TITLE"] = [title]
            f.save()


class TaglibNative(Library):
    name = "taglib-native"
    url = "https://taglib.org"
    notes = (
        "C++ code (native/bench_native.cpp) doing what pytaglib does internally, "
        "called through ctypes: a lower bound for pytaglib, the difference being the "
        "cost of the Python wrapper"
    )

    def __init__(self, lib_path: Path) -> None:
        lib = ctypes.CDLL(str(lib_path))
        for fn in (lib.bench_read, lib.bench_read_picture):
            fn.argtypes = [ctypes.c_char_p]
            fn.restype = ctypes.c_int
        lib.bench_write_title.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.bench_write_title.restype = ctypes.c_int
        self.lib = lib

    @staticmethod
    def check(result: int) -> int:
        if result < 0:
            raise OSError("native TagLib benchmark function failed")
        return result

    def read(self, path: Path) -> object:
        return self.check(self.lib.bench_read(os.fsencode(path)))

    def read_picture(self, path: Path) -> object:
        return self.check(self.lib.bench_read_picture(os.fsencode(path)))

    def write_title(self, path: Path, title: str) -> None:
        self.check(self.lib.bench_write_title(os.fsencode(path), title.encode()))


class Mutagen(Library):
    name = "mutagen"
    url = "https://github.com/quodlibet/mutagen"
    notes = "uses the generic mutagen.File(..., easy=True) API for tags"

    def __init__(self) -> None:
        import mutagen
        import mutagen.flac

        self.mutagen = mutagen

    def read(self, path: Path) -> object:
        f = self.mutagen.File(path, easy=True)
        return dict(f.tags), f.info.length

    def read_picture(self, path: Path) -> object:
        flac = self.mutagen.flac
        f = self.mutagen.File(path)
        if isinstance(f, flac.FLAC):
            return f.pictures[0].data
        tags: Any = f.tags
        if "covr" in tags:  # MP4
            return bytes(tags["covr"][0])
        if "metadata_block_picture" in tags:  # Ogg (Vorbis comments)
            raw = base64.b64decode(tags["metadata_block_picture"][0])
            return flac.Picture(raw).data
        return tags.getall("APIC")[0].data  # ID3

    def write_title(self, path: Path, title: str) -> None:
        f = self.mutagen.File(path, easy=True)
        f["title"] = [title]
        f.save()


class TinyTag(Library):
    name = "tinytag"
    url = "https://github.com/tinytag/tinytag"
    notes = "the duration is sometimes estimated instead of computed"

    def __init__(self) -> None:
        from tinytag import TinyTag

        self.tinytag: Any = TinyTag

    def read(self, path: Path) -> object:
        t = self.tinytag.get(path)
        return t.as_dict(), t.duration

    def read_picture(self, path: Path) -> object:
        return self.tinytag.get(path, image=True).images.front_cover.data


class EyeD3(Library):
    name = "eyed3"
    url = "https://github.com/nicfit/eyeD3"
    notes = "has no generic tag dictionary, so all textual ID3 frames are collected"
    formats = frozenset({"mp3"})

    def __init__(self) -> None:
        import eyed3

        eyed3.log.setLevel("ERROR")
        self.eyed3 = eyed3

    def read(self, path: Path) -> object:
        f = self.eyed3.load(path)
        tags = {
            frame.id: frame.text
            for frame in f.tag.frameiter()
            if getattr(frame, "text", None) is not None
        }
        return tags, f.info.time_secs

    def read_picture(self, path: Path) -> object:
        return self.eyed3.load(path).tag.images[0].image_data

    def write_title(self, path: Path, title: str) -> None:
        f = self.eyed3.load(path)
        f.tag.title = title
        f.tag.save()


class PyAV(Library):
    name = "pyav"
    url = "https://github.com/PyAV-Org/PyAV"
    notes = (
        "FFmpeg's demuxers, in C; opening a file also probes the audio stream, which "
        "is included in the time"
    )

    def __init__(self) -> None:
        import av

        self.av: Any = av

    def read(self, path: Path) -> object:
        with self.av.open(path) as container:
            # depending on the format, FFmpeg puts tags on the container (e.g. ID3,
            # MP4) or on the audio stream (Ogg)
            tags = dict(container.metadata)
            tags.update(container.streams.audio[0].metadata)
            return tags, container.duration / self.av.time_base

    def read_picture(self, path: Path) -> object:
        attached_pic = self.av.stream.Disposition.attached_pic
        with self.av.open(path) as container:
            stream = next(
                s for s in container.streams.video if s.disposition & attached_pic
            )
            # the attached picture is the stream's only packet
            return bytes(next(container.demux(stream)))


LIBRARIES: dict[str, type[Library]] = {
    lib.name: lib for lib in (Pytaglib, TaglibNative, Mutagen, TinyTag, EyeD3, PyAV)
}
"""All compared libraries by name, in the order of the reports."""


def load(name: str, native_lib_path: Callable[[], Path]) -> Library:
    """Instantiate library *name*; *native_lib_path* builds the native baseline."""
    if name == TaglibNative.name:
        return TaglibNative(native_lib_path())
    return LIBRARIES[name]()
