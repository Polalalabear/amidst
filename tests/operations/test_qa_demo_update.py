"""Exercise isolation guards with synthetic arguments and ownership context."""
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import tempfile

import pytest


@pytest.fixture
def qa(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    module = importlib.import_module("qa_demo_update")
    monkeypatch.setattr(module, "REPO", tmp_path)
    return module


@pytest.mark.parametrize(
    ("forwarded", "message"),
    [
        ([], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port", "8785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port", "9180", "--port", "8785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port=8785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--po=8785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port", "+8785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port", "08785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port", "8_785"], "QA_REQUIRES_AN_EXPLICIT_NON_8785_PORT"),
        (["--port"], "expected one argument"),
        (["--port", "--config", "alternate.json"], "expected one argument"),
        (["--port", "not-an-int"], "invalid int value"),
        (["--port", "-1"], "QA_PORT_OUT_OF_RANGE"),
        (["--port", "65536"], "QA_PORT_OUT_OF_RANGE"),
        (["--port=9180", "--unknown"], "unrecognized arguments"),
    ],
)
def test_rejects_unsafe_or_invalid_port_before_touching_state(
    qa, tmp_path, monkeypatch, capsys, forwarded, message
):
    state = tmp_path / "local/evidence/qa"

    def unexpected(*args, **kwargs):
        pytest.fail("unsafe argv reached configuration, audit hook or gate")

    monkeypatch.setattr(qa, "configuration", unexpected)
    monkeypatch.setattr(qa.sys, "addaudithook", unexpected)
    monkeypatch.setattr(qa.runpy, "run_path", unexpected)

    with pytest.raises(SystemExit) as error:
        qa.main(["--state-parent", str(state), "serve", *forwarded])
    assert error.value.code == 2
    assert message in capsys.readouterr().err
    assert not state.parent.exists()


@pytest.mark.parametrize(
    ("gate", "forwarded", "script", "port", "config_name"),
    [
        ("serve", ["--port", "9180"], "serve_demo_integration.py", 9180, None),
        ("serve", ["--port=9180"], "serve_demo_integration.py", 9180, None),
        ("serve", ["--po=9180"], "serve_demo_integration.py", 9180, None),
        ("serve", ["--port=8785", "--po=9180"], "serve_demo_integration.py", 9180, None),
        ("serve", ["--port", "0"], "serve_demo_integration.py", 0, None),
        (
            "serve", ["--port=9180", "--config", "ignored.json", "--conf=chosen.json"],
            "serve_demo_integration.py", 9180, Path("chosen.json"),
        ),
        (
            "dependency", ["--config", "ignored.json", "--conf=chosen.json", "--smoke"],
            "check_demo_dependencies.py", None, Path("chosen.json"),
        ),
    ],
)
def test_gate_uses_one_effective_config_and_owned_root(
    qa, tmp_path, monkeypatch, gate, forwarded, script, port, config_name
):
    state = tmp_path / "local/evidence/qa"
    owned = tmp_path / "owned"
    original_state = owned / "existing-state"
    original_state.mkdir(parents=True)
    config = {"state_root": "existing-state"}
    config_reads = []
    hooks = []
    calls = []

    def configuration(path):
        config_reads.append(path)
        assert path == config_name
        return config, owned

    def run(args, context_config, root):
        calls.append(root)
        assert args.config == config_name
        assert getattr(args, "port", None) == port
        assert getattr(args, "smoke", False) == (gate == "dependency")
        assert context_config is config and root == owned
        assert state.is_dir()
        # Existing owned directories are never created or written by QA.
        os.mkdir(original_state)
        created = tempfile.mkdtemp(dir=original_state)
        assert Path(created).parent == state
        assert list(original_state.iterdir()) == []
        with pytest.raises(PermissionError, match="QA_SOURCE_PACKAGE_IS_READ_ONLY"):
            hooks[0]("open", (str(root / "example"), "wb", os.O_WRONLY))

    def run_path(path):
        assert Path(path) == tmp_path / "scripts" / script
        return {"run": run}

    monkeypatch.setattr(qa, "configuration", configuration)
    monkeypatch.setattr(qa.sys, "addaudithook", hooks.append)
    monkeypatch.setattr(qa.runpy, "run_path", run_path)
    monkeypatch.setattr(qa.os, "mkdir", os.mkdir)
    monkeypatch.setattr(qa.tempfile, "mkdtemp", tempfile.mkdtemp)
    qa.main(["--state-parent", str(state), gate, *forwarded])
    assert config_reads == [config_name]
    assert calls == [owned]
    assert len(hooks) == 1


def test_state_inside_effective_owned_root_is_refused(qa, tmp_path, monkeypatch, capsys):
    owned = tmp_path / "local/evidence/owned"
    owned.mkdir(parents=True)
    state = owned / "qa"
    monkeypatch.setattr(qa, "configuration", lambda path: ({"state_root": "existing"}, owned))

    with pytest.raises(SystemExit) as error:
        qa.main(["--state-parent", str(state), "serve", "--port=9180", "--config=chosen.json"])
    assert error.value.code == 2
    assert "QA_STATE_MUST_BE_OUTSIDE_OWNED_ROOT" in capsys.readouterr().err
    assert not state.exists()


def test_explicit_config_and_candidate_runner_share_one_context(qa, tmp_path, monkeypatch):
    """Use actual config parsing and runpy on a tiny isolated script."""
    config_module = importlib.import_module("demo_dependency_config")
    monkeypatch.setattr(config_module, "REPO", tmp_path)
    monkeypatch.delenv("AMIDST_DEMO_HOME", raising=False)
    owned = tmp_path / "alt-owned"
    (owned / "state").mkdir(parents=True)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    manifest = tmp_path / "manifest.json"
    raw = b"{}\n"
    manifest.write_bytes(raw)
    config_path = tmp_path / "chosen.json"
    config_path.write_text(json.dumps({
        "version": 1,
        "owned_root": str(owned),
        "state_root": "state",
        "dependency_manifest": "manifest.json",
        "dependency_manifest_sha256": sha256(raw).hexdigest(),
    }))
    state = tmp_path / "local/evidence/qa"
    marker = state / "receipt.json"
    scripts.joinpath("serve_demo_integration.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "if __name__ == '__main__':\n"
        "    raise AssertionError('unexpected direct CLI')\n"
        "def run(args, config, root):\n"
        f"    Path({str(marker)!r}).write_text(json.dumps([args.port, str(root), config['state_root']]))\n"
    )

    with monkeypatch.context() as ctx:
        ctx.setattr(qa.sys, "addaudithook", lambda hook: None)
        ctx.setattr(qa.os, "mkdir", os.mkdir)
        ctx.setattr(qa.tempfile, "mkdtemp", tempfile.mkdtemp)
        qa.main(["--state-parent", str(state), "serve", "--port=9199", f"--config={config_path}"])

    assert json.loads(marker.read_text()) == [9199, str(owned), "state"]
    assert config_module.serve_argument_parser().parse_args([]).port == 8785


def test_shared_serve_parser_keeps_research_opt_in(qa):
    parser = qa.serve_argument_parser()
    assert parser.parse_args([]).research_evidence is None
    args = parser.parse_args(["--research-evidence", "evidence", "--root-8cam", "source"])
    assert (args.research_evidence, args.root_8cam) == (Path("evidence"), Path("source"))


@pytest.mark.parametrize("extra", [[], ["--auto-root-8cam", "source"]])
def test_qa_rejects_research_without_explicit_source_before_io(qa, tmp_path, extra, capsys):
    with pytest.raises(SystemExit) as exc:
        qa.main(["--state-parent", str(tmp_path), "serve", "--port", "0",
                 "--research-evidence", "evidence", *extra])
    assert exc.value.code == 2
    assert "requires the explicit A4/B4 source" in capsys.readouterr().err
