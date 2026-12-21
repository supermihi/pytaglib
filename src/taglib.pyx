# -*- coding: utf-8 -*-
# distutils: language = c++
# cython: freethreading_compatible = True
# Copyright 2021 Michael Helmling, michaelhelmling@posteo.de
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
from collections.abc import Mapping, Sequence, Iterable
from dataclasses import dataclass
from typing import Optional, Union

import os
from importlib import metadata as _metadata
from pathlib import Path
cimport cython
cimport ctypes

include "_cdef_helpers.pxi"

try:
    # the version in pyproject.toml
    version = _metadata.version('pytaglib')
except _metadata.PackageNotFoundError:  # e.g. module built in-place, not installed
    version = 'unknown'

Variant = Union[None, bool, int, bytes, "VariantMap"]
VariantMap = Mapping[str, Variant]


@dataclass(slots=True)
class Picture:
    """Represents an embedded picture (cover art) in an audio file.

    Attributes:
        data: The raw image data (e.g., JPEG or PNG bytes).
        mime_type: MIME type of the image (e.g., "image/jpeg", "image/png").
        description: Optional description of the picture (default: "").
        picture_type: Type of picture (default: "Front Cover"). Common values:
            "Front Cover", "Back Cover", "Artist", "Band", etc.
        width: Image width in pixels (may be None, mainly available for FLAC).
        height: Image height in pixels (may be None, mainly available for FLAC).

    Example:
        Create a picture from a file::

            with open('cover.jpg', 'rb') as img:
                pic = taglib.Picture(
                    data=img.read(),
                    mime_type='image/jpeg',
                    description='Album artwork',
                    picture_type='Front Cover'
                )
    """
    data: bytes
    mime_type: str
    description: str = ""
    picture_type: str = "Front Cover"
    width: Optional[int] = None
    height: Optional[int] = None

    def _to_variant_map(self) -> VariantMap:
        """Convert to dictionary format for TagLib."""
        d = {
            'data': self.data,
            'mimeType': self.mime_type,
            'description': self.description,
            'pictureType': self.picture_type,
        }
        if self.width is not None:
            d['width'] = self.width
        if self.height is not None:
            d['height'] = self.height
        return d

    @classmethod
    def _from_variant_map(cls, d: VariantMap) -> 'Picture':
        """Create Picture from dictionary returned by TagLib."""
        return cls(
            data=d.get('data', b''),
            mime_type=d.get('mimeType', ''),
            description=d.get('description', ''),
            picture_type=d.get('pictureType', 'Front Cover'),
            width=d.get('width'),
            height=d.get('height'),
        )


cdef class File:
    """Class representing an audio file with metadata ("tags").

    To read tags from an audio file, create a File object, passing the file's path to
    the constructor (should be a unicode string).

    The tags are stored in the attribute ``tags`` as a dict mapping strings (tag names)
    to lists of strings (tag values).

    If the file contains some metadata that is not supported by pytaglib or not
    representable as strings (e.g. cover art, proprietary data written by some programs,
    ...), according identifiers will be placed into the ``unsupported`` attribute of the
    File object. Using the method ``removeUnsupportedProperties``, some or all of those
    can be removed.

    Additionally, the readonly attributes ``length``, ``bitrate``, ``sampleRate``, and
    ``channels`` are available with their obvious meanings.

    Changes to the ``tags`` attribute are stored using the ``save`` method.

    Attributes:
        tags: Dict mapping tag names to lists of tag values.
        path: Path to the audio file.
        unsupported: List of unsupported property identifiers.

    Example:
        ::

            f = taglib.File('/path/to/file.ogg')
            for tag, values in f.tags.items():
                print(f'{tag}->{", ".join(values)}')
            print(f'File length: {f.length}')
            f.save()
    """
    cdef ctypes.FileRef *cFile
    # Guards cFile: TagLib calls run without the GIL, so without the lock, e.g. close()
    # in one thread could delete the FileRef while another thread is saving it. Not
    # reentrant: methods take it once and then only use the _-prefixed cdef helpers.
    cdef cython.pymutex _lock
    cdef public dict[str | bytes, str | bytes] tags
    cdef readonly object path
    cdef readonly list unsupported
    cdef readonly object save_on_exit

    def __cinit__(self, path, save_on_exit: bool = False):
        # pass the original string on if possible: str(Path) is comparatively slow
        path_str = os.fspath(path)
        if isinstance(path_str, bytes):
            path_str = path_str.decode('utf-8')
        self.path = path if isinstance(path, Path) else Path(path_str)
        self.cFile = ctypes.make_fileref(path_str)  # releases the GIL while opening
        if (
            self.cFile is NULL
            or self.cFile.file() is NULL
            or not self.cFile.file().isValid()
        ):
            raise OSError(f'Could not read file {path}')

    def __init__(self, path: Path | str | bytes, save_on_exit: bool = False) -> None:
        self.tags = dict()
        self.unsupported = list()
        self.readProperties()
        self.save_on_exit = save_on_exit

    cdef void readProperties(self):
        """Convert the wrapped Taglib::File's Taglib::PropertyMap into a python dict.

        This method is not accessible from Python, and is called only once, immediately
        after object creation.
        """

        cdef:
            ctypes.PropertyMap cTags
            ctypes.String cString
            ctypes.StringList unsupported
        with self._lock:
            self._check_open()
            with nogil:
                cTags = self.cFile.properties()
        self.tags = propertyMapToDict(cTags)
        unsupported = cTags.unsupportedData()
        for cString in unsupported:
            self.unsupported.append(toStr(cString))

    def save(self) -> dict[str, str]:
        """Store the tags currently held in the ``tags`` attribute into the file.

        If some tags cannot be stored because the underlying metadata format does not
        support them, the unsuccessful tags are returned as a "sub-dictionary" of
        ``self.tags`` which will be empty if everything is ok.

        Returns:
            Dict of tags that could not be saved (empty if all saved successfully).

        Raises:
            OSError: If the save operation fails completely (file does not exist,
                insufficient rights, ...).
            ValueError: When attempting to save after the file was closed.
        """
        cdef:
            ctypes.PropertyMap cTagdict, cRemaining
            ctypes.String cKey
            cppbool success

        # The generated setter of self.tags uses a critical section (not self._lock), so
        # use one as well; otherwise, on free-threaded Python, another thread assigning
        # self.tags could free the dict while we are fetching it.
        with cython.critical_section(self):
            tags = self.tags
        # populate cTagdict from a copy, as other threads might modify the dict
        for key, values in tags.copy().items():
            cKey = toCStr(key.upper())
            if isinstance(values, (bytes, str)):
                # the user has accidentally used a single tag value instead of a
                # length-1 list
                values = [values]
            for value in values:
                cTagdict[cKey].append(toCStr(value))

        with self._lock:
            self._check_writable()
            with nogil:
                cRemaining = self.cFile.setProperties(cTagdict)
                success = self.cFile.save()
        if not success:
            raise OSError('Unable to save tags: Unknown OS error')
        return propertyMapToDict(cRemaining)

    def removeUnsupportedProperties(self, properties):
        """This is a direct binding for the corresponding TagLib method."""
        cdef ctypes.StringList cProps
        for value in properties:
            cProps.append(toCStr(value))
        with self._lock:
            self._check_open()
            with nogil:
                self.cFile.removeUnsupportedProperties(cProps)

    @property
    def complex_property_keys(self) -> Iterable[str]:
        """Get the keys of complex properties (e.g., "PICTURE" for cover art).

        Complex properties are metadata that cannot be represented as simple strings,
        such as embedded cover art images.

        Returns:
            Keys of available complex properties.
        """
        cdef:
            ctypes.StringList keys
            ctypes.String key
        with self._lock:
            self._check_open()
            with nogil:
                keys = self.cFile.complexPropertyKeys()
        return [toStr(key) for key in keys]

    def complex_properties(self, key: str) -> Sequence[VariantMap]:
        """Get complex properties for a given key (e.g., "PICTURE").

        Args:
            key: The complex property key to retrieve.

        Returns:
            Sequence of variant maps containing the complex property data.

        Raises:
            ValueError: If the file is closed.
        """
        cdef:
            ctypes.String cKey = toCStr(key)
            ctypes.List[ctypes.VariantMap] props
        with self._lock:
            self._check_open()
            with nogil:
                props = self.cFile.complexProperties(cKey)
        return variant_map_to_list(props)

    def set_complex_properties(self, key: str, value: Iterable[VariantMap]) -> bool:
        """Set complex properties for a given key (e.g., "PICTURE").

        Pass an empty list to remove all complex properties for the key.

        Args:
            key: The complex property key to set.
            value: Iterable of variant maps containing the complex property data.

        Returns:
            True if the operation was successful.

        Raises:
            ValueError: If the file is closed.
            OSError: If the file is read-only.
        """
        cdef:
            ctypes.String cKey = toCStr(key)
            ctypes.List[ctypes.VariantMap] cProps = list_to_variant_map_list(
                list(value)
            )
            cppbool success
        with self._lock:
            self._check_writable()
            with nogil:
                success = self.cFile.setComplexProperties(cKey, cProps)
        return success

    @property
    def pictures(self) -> list[Picture]:
        """Get embedded pictures (cover art) from the file.

        This is a convenience method for the complex_properties interface that only
        works for pictures.

        Returns:
            List of Picture objects, empty if no pictures embedded.
        """
        return [
            Picture._from_variant_map(d) for d in self.complex_properties('PICTURE')
        ]

    @pictures.setter
    def pictures(self, value: Iterable[Picture]) -> None:
        """Set embedded pictures (cover art) in the file.

        Set to an empty list to remove all pictures.

        This is a convenience method for the complex_properties interface that only
        works for pictures.

        Args:
            value: List of Picture objects.
        """
        self.set_complex_properties('PICTURE', [p._to_variant_map() for p in value])

    def close(self):
        """Close the file by deleting the underlying Taglib::File object.

        Calling any method on the file after calling close will raise an exception.

        Raises:
            ValueError: If the file is already closed.
        """
        with self._lock:
            if self.cFile is NULL:
                raise ValueError("File already closed")
            del self.cFile
            self.cFile = NULL

    def __dealloc__(self):
        # no lock needed: no other thread can hold a reference anymore
        if self.cFile:
            del self.cFile

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self.cFile is NULL

    @property
    def length(self) -> float:
        with self._lock:
            self._check_open()
            return self.cFile.audioProperties().lengthInMilliseconds() / 1_000.0

    @property
    def bitrate(self) -> int:
        with self._lock:
            self._check_open()
            return self.cFile.audioProperties().bitrate()

    @property
    def sampleRate(self) -> int:
        with self._lock:
            self._check_open()
            return self.cFile.audioProperties().sampleRate()

    @property
    def channels(self) -> int:
        with self._lock:
            self._check_open()
            return self.cFile.audioProperties().channels()

    @property
    def readOnly(self) -> bool:
        with self._lock:
            self._check_open()
            return self.cFile.file().readOnly()

    cdef void _check_open(self) except *:
        """Expects the caller to hold self._lock"""
        if self.cFile is NULL:
            raise ValueError('I/O operation on closed file.')

    cdef void _check_writable(self) except *:
        """Expects the caller to hold self._lock"""
        self._check_open()
        if self.cFile.file().readOnly():
            raise OSError('File is read-only.')

    def __enter__(self) -> File:
        return self

    def __exit__(self, exc_type, exc_value, exc_traceback) -> None:
        if self.save_on_exit:
            self.save()
        self.close()

    def __repr__(self) -> str:
        return f"File('{self.path}')"


def taglib_version() -> tuple[int, int]:
    """Get Taglib major and minor version as a 2-tuple.

    Note:
        This is the version used for compiling the Cython module. Under certain
        circumstances (e.g. dynamic linking, or re-using the cythonized code after
        upgrading Taglib) the actually running Taglib version might be different.

    Returns:
        Tuple of (major_version, minor_version).
    """
    return ctypes.TAGLIB_MAJOR_VERSION, ctypes.TAGLIB_MINOR_VERSION
