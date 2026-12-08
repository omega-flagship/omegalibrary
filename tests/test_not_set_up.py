"""With no library configured (OMEGALIBRARY_DATA unset, not a folder, or a shelf with no source), Library says plainly
that it isn't set up, reports itself not ready, and never raises. Synthetic only: an empty temp folder, invented ids."""

import asyncio
import importlib.util
import json

import pytest

import pdfs
from conftest import HOST_SRC, ROOT
from test_access_and_corrections import Ctx


def load(monkeypatch, data):
    if data is None:
        monkeypatch.delenv("OMEGALIBRARY_DATA", raising=False)
    else:
        monkeypatch.setenv("OMEGALIBRARY_DATA", str(data))
    monkeypatch.setenv("OMEGALIBRARY_SWARMS", "s_home")
    spec = importlib.util.spec_from_file_location("olib_program_not_set_up", ROOT / "app" / "program.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cases(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    return [None, tmp_path / "missing", empty]


@pytest.mark.parametrize("which", [0, 1, 2], ids=["unset", "not-a-folder", "empty-shelf"])
def test_not_set_up_is_a_plain_notice_and_not_ready(monkeypatch, tmp_path, which):
    prog = load(monkeypatch, cases(tmp_path)[which])
    ctx = Ctx("s_any", actor={"kind": "person", "id": "user:u_invented"})
    g = prog.view(ctx)
    assert [i["label"] for i in g["items"]] == ["Library isn't set up on this hive yet"]
    assert g["items"][0]["kind"] == "notice"
    text = json.dumps(g)
    assert "Traceback" not in text and "RuntimeError" not in text and ".py" not in text
    assert prog.view(ctx, "q:anything") == g                      # every focus answers the same notice
    assert prog.status() == {"ready": False, "message": "Library isn't set up on this hive yet"}
    assert prog.describe()["status"]["ready"] is False
    assert prog.home_swarms() == []                               # no swarm is advertised as its home
    assert prog.read(ctx, "shelf", {}) == {"status": "not_set_up", "message": "Library isn't set up on this hive yet"}
    out = asyncio.run(prog.act(ctx, "library_search", [], {"query": "x"}))
    assert out == {"status": "refused", "message": "Library isn't set up on this hive yet"}
    if (HOST_SRC / "hive" / "core" / "programs.py").is_file():
        import sys
        sys.path.insert(0, str(HOST_SRC))
        from hive.core.programs import Programs, validate_graph
        desc = Programs._check_description(prog.describe())         # the host still loads it
        validate_graph("omegalibrary", desc, json.loads(text), "unfold", AssertionError)


def test_a_built_shelf_is_ready_and_shows_its_sources(lib, monkeypatch):
    lib.source("doc", [lib.file("doc.pdf", pdfs.text_pdf(["an invented page"]))], title="Invented doc")
    lib.build()
    prog = load(monkeypatch, lib.data)
    assert prog.status() == {"ready": True} and prog.describe()["status"] == {"ready": True}
    assert prog.home_swarms() == ["s_home"]
    assert [i["label"] for i in prog.view(Ctx("s_any"))["items"]] == ["Invented doc"]
