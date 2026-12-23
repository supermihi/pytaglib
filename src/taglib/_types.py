# Copyright 2026 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
"""Pure Python types used by the compiled extension; re-exported by ``taglib``."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, TypeAlias, Union

Variant: TypeAlias = Union[None, bool, int, str, bytes, "VariantMap"]
VariantMap: TypeAlias = Mapping[str, Variant]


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
    width: int | None = None
    height: int | None = None

    def _to_variant_map(self) -> VariantMap:
        """Convert to dictionary format for TagLib."""
        d: dict[str, Variant] = {
            "data": self.data,
            "mimeType": self.mime_type,
            "description": self.description,
            "pictureType": self.picture_type,
        }
        if self.width is not None:
            d["width"] = self.width
        if self.height is not None:
            d["height"] = self.height
        return d

    @classmethod
    def _from_variant_map(cls, d: Mapping[str, Any]) -> Picture:
        """Create Picture from dictionary returned by TagLib."""
        return cls(
            data=d.get("data", b""),
            mime_type=d.get("mimeType", ""),
            description=d.get("description", ""),
            picture_type=d.get("pictureType", "Front Cover"),
            width=d.get("width"),
            height=d.get("height"),
        )
