# Copyright 2026 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
from importlib.metadata import version

import taglib


def test_version_matches_package_metadata():
    assert taglib.version == version("pytaglib")
