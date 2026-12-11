"""The build cache (vrtools.arcade.precompute): the narrow key of the course cache (source_closure) and the kept steps of a
PS2 course (cached_step). No ROM and no build."""
from __future__ import annotations

from pathlib import Path

import pytest

import vrtools
from vrtools.arcade import precompute


def _tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return root


def test_the_closure_follows_absolute_relative_and_function_imports(tmp_path):
    root = _tree(tmp_path / "pkg", {
        "__init__.py": "",
        "a.py": "from . import b\ndef f():\n    from .sub import c\n",
        "b.py": "import pkg.sub.e as e\nimport os\n",
        "sub/__init__.py": "",
        "sub/c.py": "from ..d import thing\n",
        "sub/e.py": "",
        "d.py": "thing = 1\n",
        "not_imported.py": "import pkg.a\n",
    })
    got = {str(f.relative_to(root)) for f in precompute.source_closure(root, ["pkg.a"])}
    assert got == {"__init__.py", "a.py", "b.py", "sub/__init__.py", "sub/c.py", "sub/e.py", "d.py"}


def test_the_course_key_reads_the_conversion_and_not_the_rest_of_the_builder():
    root = Path(vrtools.__file__).resolve().parent
    got = {str(f.relative_to(root)) for f in precompute.source_closure(root, precompute.CONVERSION_MODULES)}
    for needed in ("__init__.py", "arcade/__init__.py", "arcade/precompute.py", "arcade/tencourse.py", "arcade/romset.py",
                   "convert/geometry.py", "convert/collision.py", "convert/backdrop.py"):
        assert needed in got
    for other in ("cli.py", "arcade/pack.py"):
        assert other not in got
    assert precompute.code_id() != precompute.code_id(None)


from dataclasses import dataclass


@dataclass(frozen=True)
class _Set:                                                    # stands in for a RomSet: the fields rom_digest reads
    program: bytes
    sound_program: bytes | None = None


PS2 = ("vrtools.arcade.ps2entry",)


def _counted(value):
    calls = []

    def make():
        calls.append(1)
        return value
    return calls, make


def test_a_step_without_the_cache_folder_runs_each_time(monkeypatch):
    monkeypatch.delenv("VR_BUILD_CACHE", raising=False)
    calls, make = _counted({"cells": [1, 2]})
    for _ in range(2):
        assert precompute.cached_step("t", PS2, _Set(b"rom"), ("course", 1), make) == {"cells": [1, 2]}
    assert len(calls) == 2


def test_a_kept_step_needs_the_same_set_and_the_same_inputs(monkeypatch, tmp_path):
    monkeypatch.setenv("VR_BUILD_CACHE", str(tmp_path))
    calls, make = _counted(({3: ["quad"]}, [], {"far": None}))
    step = lambda rs, inputs: precompute.cached_step("t", PS2, rs, inputs, make)
    first = step(_Set(b"rom"), ("course", 1))
    assert step(_Set(b"rom"), ("course", 1)) == first and len(calls) == 1          # kept
    step(_Set(b"rom", b"sound"), ("course", 1))                                     # another set
    step(_Set(b"rom"), ("course", 2))                                               # other inputs
    step(_Set(b"rom"), ("course", 1))                                               # kept
    assert len(calls) == 3


def test_a_kept_none_is_kept_and_unpicklable_inputs_are_not(monkeypatch, tmp_path):
    monkeypatch.setenv("VR_BUILD_CACHE", str(tmp_path))
    calls, make = _counted(None)
    for _ in range(2):
        assert precompute.cached_step("t", PS2, _Set(b"rom"), ("course",), make) is None
    assert len(calls) == 1
    calls, make = _counted(5)
    for _ in range(2):
        assert precompute.cached_step("u", PS2, _Set(b"rom"), (lambda: 0,), make) == 5
    assert len(calls) == 2 and not list(tmp_path.glob("u-*"))


def test_a_value_that_cannot_be_pickled_is_given_but_not_kept(monkeypatch, tmp_path):
    monkeypatch.setenv("VR_BUILD_CACHE", str(tmp_path))
    calls, make = _counted(lambda x: x)
    for _ in range(2):
        assert precompute.cached_step("v", PS2, _Set(b"rom"), ("course",), make)(3) == 3
    assert len(calls) == 2 and not list(tmp_path.iterdir())
