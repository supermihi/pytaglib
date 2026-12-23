# Copyright 2026 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
"""Fast, simple Python library for reading and writing audio metadata (tags).

Supports MP3, FLAC, Ogg, MP4 and many more formats.
"""

from taglib._taglib import File, taglib_version, version
from taglib._types import Picture, Variant, VariantMap

__all__ = [
    "File",
    "Picture",
    "Variant",
    "VariantMap",
    "taglib_version",
    "version",
]
