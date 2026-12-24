import pytest

import taglib


def test_exit_closes_file(test_file):
    with test_file("r2.mp3") as f:
        assert not f.is_closed
    assert f.is_closed


def test_exit_saves_if_requested(test_data):
    file = test_data("r2.mp3")
    with taglib.File(file, save_on_exit=True) as f:
        f.tags["ARTIST"] = ["overridden"]
    with taglib.File(file) as f:
        assert f.tags["ARTIST"] == ["overridden"]


def test_exit_does_not_save_if_not_requested(test_data):
    file = test_data("r2.mp3")
    with taglib.File(file, save_on_exit=False) as f:
        f.tags["ARTIST"] = ["overridden"]
    with taglib.File(file) as f:
        assert "ARTIST" not in f.tags


def test_exit_closes_file_when_save_fails(test_data):
    class UnsaveableFile(taglib.File):
        def save(self):
            raise OSError("Could not save tags")

    file = UnsaveableFile(test_data("r2.mp3"), save_on_exit=True)
    with pytest.raises(OSError, match="Could not save tags"), file:
        assert not file.is_closed
    assert file.is_closed


def test_exit_preserves_save_error_when_file_already_closed(test_data):
    with (
        pytest.raises(ValueError, match="I/O operation on closed file"),
        taglib.File(test_data("r2.mp3"), save_on_exit=True) as file,
    ):
        file.close()
