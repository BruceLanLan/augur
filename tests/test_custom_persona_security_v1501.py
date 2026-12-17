# -*- coding: utf-8 -*-
"""v15.0.1 audit fixes: custom personas and notification secrets.

- custom personas are written to ``<data dir>/personas/custom`` (not the
  package dir), the registry reads that location first, responses carry no
  absolute path, ``hot_loaded`` is false when the file does not load;
- persona name / weight keys are plain text; built-in ids are refused
  (dashboard and MCP);
- MCP ``augur_create_persona`` registers for every registry in the process;
- notifications.yaml (bot tokens) is written to the data dir with mode 0600.
"""

import os
import stat

import pytest

VALID = ("name: Safe Persona\nscoring_weights: {a: 1.0}\n"
         "factors:\n  a: {base: 5, rules: []}\n")


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    import augur.registry as reg
    monkeypatch.setattr(reg, "_RUNTIME_PERSONAS", {})
    monkeypatch.setattr(reg, "_global_registry", None)
    return tmp_path


@pytest.fixture
def client(data_dir):
    from fastapi.testclient import TestClient
    from dashboard.app import app
    import dashboard.deps as deps
    deps._registry = None
    deps._coordinator = None
    return TestClient(app)


# ---- validation ----

@pytest.mark.parametrize("yaml_text", [
    'name: "<img src=x onerror=alert(1)>"\nscoring_weights: {a: 1.0}\n',
    "name: ok\nscoring_weights: {'<b>x</b>': 1.0}\n",
    'name: "a\\x01b"\nscoring_weights: {a: 1.0}\n',
    "name: ok\nscoring_weights: {}\n",
    "- not\n- a mapping\n",
])
def test_validate_custom_persona_rejects_markup_and_junk(yaml_text):
    from augur.persona_loader import validate_custom_persona
    with pytest.raises(ValueError):
        validate_custom_persona(yaml_text, "mine")


def test_validate_custom_persona_refuses_builtin_and_mismatched_ids():
    from augur.persona_loader import validate_custom_persona
    with pytest.raises(ValueError, match="built-in"):
        validate_custom_persona("agent_id: buffett\n" + VALID)
    with pytest.raises(ValueError, match="built-in"):
        validate_custom_persona(VALID, "buffett")
    with pytest.raises(ValueError, match="does not match"):
        validate_custom_persona("agent_id: other\n" + VALID, "mine")
    spec = validate_custom_persona(VALID, "mine")
    assert spec["agent_id"] == "mine"
    # Chinese weight keys (and existing YAML files using them) still load
    spec = validate_custom_persona("name: 中文\nscoring_weights: {护城河: 0.6, 估值: 0.4}\n", "cn")
    assert set(spec["scoring_weights"]) == {"护城河", "估值"}
    # an apostrophe in a name is fine (escaped at render time)
    assert validate_custom_persona('name: "O\'Neil"\nscoring_weights: {a: 1.0}\n',
                                   "oneil")["name"] == "O'Neil"


# ---- dashboard ----

def test_dashboard_create_writes_to_data_dir_and_registry_reads_it(client, data_dir):
    resp = client.post("/api/custom-persona", json={"agent_id": "mine", "yaml_content": VALID})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["hot_loaded"] is True
    assert body["path"] == "personas/custom/mine.yaml"
    assert str(data_dir) not in resp.text and "/" != body["path"][0]
    assert (data_dir / "personas" / "custom" / "mine.yaml").exists()
    # a fresh registry (CLI / MCP) sees it
    from augur.registry import AgentRegistry
    assert AgentRegistry().get("mine") is not None
    listed = client.get("/api/custom-personas").json()["personas"]
    assert [p["agent_id"] for p in listed] == ["mine"]
    assert all(str(data_dir) not in str(p) for p in listed)
    # update + delete find it in the data dir
    upd = client.put("/api/custom-persona/mine",
                     json={"agent_id": "mine", "yaml_content": VALID.replace("Safe", "Safer")})
    assert upd.status_code == 200 and upd.json()["hot_loaded"] is True
    assert client.delete("/api/custom-persona/mine").status_code == 200
    assert not (data_dir / "personas" / "custom" / "mine.yaml").exists()


@pytest.mark.parametrize("agent_id,yaml_text", [
    ("buffett", VALID),                                       # built-in id
    ("mine", 'name: "<script>x</script>"\nscoring_weights: {a: 1.0}\n'),
    ("mine", "agent_id: evil\n" + VALID),                    # id mismatch
    ("mine", "name: Test Agent\n"),                          # not a persona
])
def test_dashboard_create_rejects(client, data_dir, agent_id, yaml_text):
    resp = client.post("/api/custom-persona", json={"agent_id": agent_id, "yaml_content": yaml_text})
    assert resp.status_code == 400
    assert not (data_dir / "personas" / "custom").exists() or \
        not list((data_dir / "personas" / "custom").iterdir())


def test_leading_document_marker_and_delete_removes_legacy_copy(client, data_dir, tmp_path,
                                                                 monkeypatch):
    import augur.registry as reg
    resp = client.post("/api/custom-persona",
                       json={"agent_id": "doc", "yaml_content": "---\n" + VALID})
    assert resp.status_code == 200 and resp.json()["hot_loaded"] is True
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "doc.yaml").write_text("agent_id: doc\n" + VALID, encoding="utf-8")
    new = reg.custom_persona_write_dir()
    monkeypatch.setattr(reg, "custom_persona_dirs", lambda: [new, legacy])
    assert client.delete("/api/custom-persona/doc").status_code == 200
    assert not (new / "doc.yaml").exists() and not (legacy / "doc.yaml").exists()


def test_legacy_dir_still_loads_and_data_dir_wins(data_dir, tmp_path, monkeypatch):
    import augur.registry as reg
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "mine.yaml").write_text("agent_id: mine\nname: Legacy\nscoring_weights: {a: 1.0}\n",
                                      encoding="utf-8")
    (legacy / "old.yaml").write_text("agent_id: old\nname: Old\nscoring_weights: {a: 1.0}\n",
                                     encoding="utf-8")
    new = reg.custom_persona_write_dir()
    new.mkdir(parents=True)
    (new / "mine.yaml").write_text("agent_id: mine\nname: New\nscoring_weights: {a: 1.0}\n",
                                   encoding="utf-8")
    monkeypatch.setattr(reg, "custom_persona_dirs", lambda: [new, legacy])
    r = reg.AgentRegistry()
    assert r.get("mine").name == "New"
    assert r.get("old").name == "Old"


# ---- MCP ----

def test_mcp_create_persona_shared_and_builtin_refused(data_dir):
    pytest.importorskip("mcp")

    def create(yaml_content):
        return _call_tool("augur_create_persona", {"yaml_content": yaml_content})
    out = create(yaml_content="agent_id: buffett\n" + VALID)
    assert out.startswith("Error") and "built-in" in out
    from augur.registry import AgentRegistry
    assert type(AgentRegistry().get("buffett")).__name__ == "BuffettAgent"
    out = create(yaml_content="agent_id: mcp_mine\n" + VALID)
    assert "Created" in out, out
    # fresh registries (what the other tools build) see it
    assert AgentRegistry().get("mcp_mine") is not None
    from augur.registry import known_persona_ids
    assert "mcp_mine" in known_persona_ids()
    out = create(yaml_content='agent_id: x1\nname: "<b>"\nscoring_weights: {a: 1.0}\n')
    assert out.startswith("Error")


def _call_tool(name, args):
    import asyncio
    from augur.mcp_server import create_server
    out = asyncio.run(create_server().call_tool(name, args))
    if isinstance(out, tuple):  # newer FastMCP: (content, structured)
        out = out[0]
    out = getattr(out, "content", out)
    return "\n".join(getattr(c, "text", str(c)) for c in out)


# ---- notifications ----

def test_notifications_config_saved_in_data_dir_0600(client, data_dir):
    resp = client.post("/api/notifications/config",
                       json={"telegram_token": "123:secret", "telegram_chat_id": "1"})
    assert resp.status_code == 200
    f = data_dir / "notifications.yaml"
    assert f.exists()
    if os.name == "posix":
        assert stat.S_IMODE(f.stat().st_mode) == 0o600
    import yaml
    assert yaml.safe_load(f.read_text(encoding="utf-8"))["telegram_token"] == "123:secret"
    # v15.1: the GET reports only that a token is set
    got = client.get("/api/notifications/config").json()["config"]
    assert got["telegram_token"] == {"set": True}
    if os.name == "posix":
        cfg = data_dir / "config.yaml"
        assert cfg.exists() and stat.S_IMODE(cfg.stat().st_mode) == 0o600


def test_nan_weight_rejected():
    from augur.persona_loader import validate_custom_persona
    with pytest.raises(ValueError, match="out of range"):
        validate_custom_persona("agent_id: x2\nname: X\nscoring_weights: {pe: .nan, roe: 0.5}\n")


def test_deleting_a_shadowing_yaml_keeps_the_builtin(client, data_dir):
    import dashboard.deps as deps
    import augur.registry as reg
    shadow = reg.custom_persona_write_dir()
    shadow.mkdir(parents=True, exist_ok=True)
    (shadow / "buffett.yaml").write_text("agent_id: buffett\n" + VALID, encoding="utf-8")
    registry = deps.get_registry()
    assert registry.get("buffett") is not None
    assert client.delete("/api/custom-persona/buffett").status_code == 200
    assert not (shadow / "buffett.yaml").exists()
    assert deps.get_registry().get("buffett") is not None


def test_agent_id_with_trailing_newline_rejected(client):
    from augur.persona_loader import AGENT_ID_RE
    assert AGENT_ID_RE.match("abc") and not AGENT_ID_RE.match("abc\n")
    resp = client.post("/api/custom-persona", json={"agent_id": "evil\n", "yaml_content": VALID})
    assert resp.status_code in (400, 422)
