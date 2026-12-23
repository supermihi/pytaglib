"""Concurrent use of pytaglib from several threads.

pytaglib releases the GIL while TagLib reads or writes a file, and each File guards its
TagLib object with a lock. These tests check that concurrent use of one File neither
crashes nor corrupts it (also on free-threaded Python).
"""

import sysconfig
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

import taglib

N_THREADS = 8

# What these tests can catch depends on thread scheduling; without the GIL, threads
# overlap far more, so running them elsewhere adds little.
free_threaded_only = pytest.mark.skipif(
    not sysconfig.get_config_var("Py_GIL_DISABLED"),
    reason="stress test for free-threaded Python",
)


def run_concurrently(target, n=N_THREADS):
    barrier = threading.Barrier(n)

    def run(i):
        barrier.wait()  # start all threads at once, to maximize overlap
        return target(i)

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(run, range(n)))


@free_threaded_only
def test_separate_files(test_data):
    names = ("r2.mp3", "testöü.flac", "has-tags.m4a")

    def separate_copy(i):
        path = test_data(names[i % len(names)])
        return path.rename(path.with_stem(f"{path.stem}-{i}"))

    # one copy per thread: on Windows, TagLib cannot open a file that is already open
    paths = [separate_copy(i) for i in range(N_THREADS)]

    def work(i):
        for _ in range(20):
            with taglib.File(paths[i]) as f:
                tags = f.tags
                _ = f.length
                _ = f.pictures
        return tags

    results = run_concurrently(work)
    for path, tags in zip(paths, results, strict=True):
        with taglib.File(path) as f:
            assert tags == f.tags


@free_threaded_only
def test_shared_file(test_data):
    path = test_data("r2.mp3")
    f = taglib.File(path)

    def work(i):
        for j in range(20):
            if i % 2:
                f.tags["TITLE"] = [f"title {i} {j}"]
                f.save()
            else:
                _ = f.complex_properties("PICTURE")
                _ = f.length

    run_concurrently(work)
    f.close()
    with taglib.File(path) as f:
        assert f.tags["TITLE"][0].startswith("title ")


def test_modify_tags_while_saving(test_data):
    """save() writes the tags as they were when it was called."""
    path = test_data("r2.mp3")

    class ModifyingKey(str):
        def upper(self):
            # save() calls this while it processes the tags: a deterministic stand-in
            # for another thread modifying and replacing them at that moment
            f.tags["ADDED"] = ["value"]
            f.tags = {"REPLACED": ["value"]}
            return super().upper()

    with taglib.File(path) as f:
        f.tags = {ModifyingKey("TITLE"): ["a title"], "ARTIST": ["an artist"]}
        f.save()
        assert f.tags == {"REPLACED": ["value"]}
    with taglib.File(path) as f:
        assert f.tags == {"TITLE": ["a title"], "ARTIST": ["an artist"]}


@free_threaded_only
def test_close_while_in_use(test_data):
    path = test_data("r2.mp3")
    f = taglib.File(path)

    def work(i):
        if i == 0:
            f.close()
            return
        for _ in range(50):
            try:
                f.save()
                _ = f.pictures
            except ValueError:  # closed by thread 0
                return

    run_concurrently(work)
    assert f.is_closed
    with pytest.raises(ValueError):
        f.save()
