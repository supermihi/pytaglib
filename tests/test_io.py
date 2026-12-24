# Copyright 2019 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#

import errno
import os
import stat
import sys
from pathlib import Path

import pytest

import taglib


@pytest.mark.parametrize(
    "path",
    [
        "/this/file/almost/certainly/does/not/exist.flac",
        "/spæciäl/chàracterß.mp3",
        "/nonexistent.ogg",
    ],
)
def test_not_existing_file_raises(path):
    with pytest.raises(FileNotFoundError) as exc_info:
        taglib.File(path)
    assert exc_info.value.errno == errno.ENOENT
    assert exc_info.value.filename == path


@pytest.mark.parametrize("name", ["dir", "dir.mp3", "dir.flac", "dir.ogg", "dir.m4a"])
@pytest.mark.parametrize("path_type", [str, Path])
def test_directory_raises(tmp_path, name, path_type):
    path = tmp_path / name
    path.mkdir()
    # same as open()
    expected = PermissionError if sys.platform == "win32" else IsADirectoryError
    with pytest.raises(expected):
        taglib.File(path_type(path))


@pytest.mark.skipif(sys.platform == "win32", reason="no Unix permissions on Windows")
def test_missing_permission_raises(test_data):
    if os.getuid() == 0:
        pytest.skip("root may read all files")
    path = test_data("no-tags.flac")
    path.chmod(0)
    with pytest.raises(PermissionError):
        taglib.File(path)


@pytest.mark.skipif(sys.platform == "win32", reason="no resource module on Windows")
def test_too_many_open_files_raises(test_data):
    import resource

    path = test_data("no-tags.flac")
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (0, hard))
    try:
        with pytest.raises(OSError) as exc_info:
            taglib.File(path)
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))
    assert exc_info.value.errno == errno.EMFILE


@pytest.mark.skipif(sys.platform != "linux", reason="needs /proc")
def test_read_error_raises():
    """The file can be opened, but reading at address 0 fails."""
    with pytest.raises(OSError) as exc_info:
        taglib.File("/proc/self/mem")
    assert exc_info.value.errno == errno.EIO


# no .mp3, as TagLib considers any file with that extension valid
@pytest.mark.parametrize("name", ["file", "file.flac", "file.ogg", "file.m4a"])
@pytest.mark.parametrize("content", [b"", b"this is not an audio file"])
def test_invalid_content_raises(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(OSError, match="unsupported format or invalid") as exc_info:
        taglib.File(path)
    assert exc_info.value.errno is None


@pytest.mark.skipif(
    sys.platform == "win32", reason="os.getuid() is not available on Windows"
)
def test_os_error_on_save_read_only_file(test_data):
    """Ensure OSError is raised when save() is called on read-only files."""
    if os.getuid() == 0:
        pytest.skip("taglib allows writing read-only files as root")
    f = test_data("rare_frames.mp3")
    os.chmod(f, stat.S_IREAD)
    tf = taglib.File(f)
    assert tf.readOnly
    with pytest.raises(OSError):
        tf.save()
    os.chmod(f, stat.S_IREAD & stat.S_IWRITE)
    tf.close()


@pytest.mark.skipif(
    sys.platform == "win32", reason="os.getuid() is not available on Windows"
)
def test_file_with_non_ascii_name_throws_on_readonly_save(test_data):
    """Motivated by https://github.com/supermihi/pytaglib/issues/21."""
    if os.getuid() == 0:
        pytest.skip("taglib allows writing read-only files as root")
    file = test_data("readönly.mp3")
    os.chmod(file, stat.S_IREAD)
    tfile = taglib.File(str(file).encode("utf8"))
    tfile.tags["COMMENT"] = [""]
    with pytest.raises(OSError):
        tfile.save()
    tfile.close()


@pytest.mark.parametrize(
    "path_map",
    [lambda f: str(f).encode("utf8"), str, lambda f: f],
    ids=["bytes", "unicode string", "Path"],
)
def test_can_read_bytes_filename_non_ascii(test_data, path_map):
    f = test_data("testöü.flac")
    tf = taglib.File(path_map(f))
    assert isinstance(tf.path, Path)
    tf.close()


def test_str_subclass_path(test_data):
    class StrSubclass(str):
        pass

    path = test_data("r2.mp3")
    with taglib.File(StrSubclass(path)) as f:
        assert f.path == Path(path)
