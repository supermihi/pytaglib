# Copyright 2026 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
"""Cross-platform Python audio metadata ("tagging") library based on TagLib."""

from taglib._taglib import (
    File,
    Picture,
    Variant,
    VariantMap,
    taglib_version,
    version,
)

__all__ = [
    "File",
    "Picture",
    "Variant",
    "VariantMap",
    "taglib_version",
    "version",
]
