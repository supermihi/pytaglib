# Copyright 2026 Michael Helmling
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 3 as
# published by the Free Software Foundation
#
import json
import subprocess
import sys

import pytest

import taglib
from taglib.cli import main


@pytest.fixture
def file_with_picture(test_data, tiny_png):
    path = test_data("no-tags.flac")
    with taglib.File(path) as f:
        f.pictures = [taglib.Picture(data=tiny_png, mime_type="image/png")]
        f.save()
    return path


def test_prints_tags_and_audio_properties(test_data, capsys):
    path = test_data("rare_frames.mp3")
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"{path}:\n  tags:\n")
    # keys are aligned; multi-valued tags print one line per value
    assert "    COMMENT                         = A COMMENT\n" in out
    assert "    USERTEXTDESCRIPTION1            = userTextData1\n" in out
    assert "    USERTEXTDESCRIPTION1            = userTextData2\n" in out
    assert "  audio:\n    length      = 222.198 s\n" in out
    assert "    sample rate = 44100 Hz\n" in out
    assert "  unsupported:\n    UFID/supermihi@web.de\n" in out
    assert "non-textual data:" not in out


def test_file_without_tags(test_data, capsys):
    assert main([str(test_data("no-tags.flac"))]) == 0
    assert "  tags: (none)\n" in capsys.readouterr().out


def test_non_textual_data(file_with_picture, tiny_png, capsys):
    assert main([str(file_with_picture)]) == 0
    out = capsys.readouterr().out
    assert "  non-textual data:\n    PICTURE[0] = " in out
    assert f"data=<{len(tiny_png)} bytes>" in out
    assert "mimeType=image/png" in out


def test_json(test_data, file_with_picture, tiny_png, capsys):
    path = test_data("rare_frames.mp3")
    assert main(["--json", str(path), str(file_with_picture)]) == 0
    # one object per line
    first, second = map(json.loads, capsys.readouterr().out.splitlines())
    assert first["path"] == str(path)
    assert first["tags"]["USERTEXTDESCRIPTION1"] == ["userTextData1", "userTextData2"]
    assert first["length"] == pytest.approx(222.198)
    assert (first["bitrate"], first["sampleRate"], first["channels"]) == (233, 44100, 2)
    assert first["complex_properties"] == {}
    assert first["unsupported"] == ["UFID/supermihi@web.de"]
    assert second["tags"] == {}
    (picture,) = second["complex_properties"]["PICTURE"]
    assert picture["mimeType"] == "image/png"
    assert picture["data"] == {"size": len(tiny_png)}


@pytest.mark.parametrize("options", [[], ["--json"]])
def test_unreadable_file_continues_and_fails(options, test_data, tmp_path, capsys):
    good = test_data("r2.mp3")
    missing = tmp_path / "missing.mp3"
    assert main([*options, str(missing), str(good)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("pyprinttags: ")
    assert captured.err.endswith(f": {str(missing)!r}\n")
    # no blank line for the skipped file
    assert captured.out.startswith("{" if options else f"{good}:\n")


@pytest.mark.skipif(sys.platform == "win32", reason="no EPIPE on Windows")
def test_closed_pipe_is_quiet(test_data):
    """E.g. ``pyprinttags *.mp3 | head``."""
    path = str(test_data("rare_frames.mp3"))
    # enough output to exceed the buffers of stdout and the pipe
    process = subprocess.Popen(
        [sys.executable, "-m", "taglib", *[path] * 500],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    process.stdout.readline()
    process.stdout.close()
    assert process.stderr.read() == b""
    process.stderr.close()
    assert process.wait() == 1


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert f"pytaglib {taglib.version}" in capsys.readouterr().out


def test_python_m_taglib(test_data):
    path = test_data("r2.mp3")
    result = subprocess.run(
        [sys.executable, "-m", "taglib", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.startswith(f"{path}:\n")
