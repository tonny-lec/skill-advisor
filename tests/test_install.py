import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import install


FRAG = "<!-- advisor:begin -->\n## Advisor\n\nrule body v1\n<!-- advisor:end -->\n"
FRAG_V2 = "<!-- advisor:begin -->\n## Advisor\n\nrule body v2\n<!-- advisor:end -->\n"


def test_upsert_creates_missing_agents_md(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    action = install.upsert_fragment(agents_md, FRAG)
    assert action == "created"
    assert agents_md.read_text(encoding="utf-8") == FRAG


def test_upsert_appends_to_existing_agents_md(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text("# My project\n\nexisting rules\n", encoding="utf-8")
    action = install.upsert_fragment(agents_md, FRAG)
    assert action == "inserted"
    text = agents_md.read_text(encoding="utf-8")
    assert text.startswith("# My project\n")
    assert FRAG.strip() in text


def test_upsert_is_idempotent(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text("# My project\n", encoding="utf-8")
    install.upsert_fragment(agents_md, FRAG)
    before = agents_md.read_text(encoding="utf-8")
    action = install.upsert_fragment(agents_md, FRAG)
    assert action == "unchanged"
    assert agents_md.read_text(encoding="utf-8") == before


def test_upsert_replaces_between_markers_on_update(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text("# My project\n", encoding="utf-8")
    install.upsert_fragment(agents_md, FRAG)
    action = install.upsert_fragment(agents_md, FRAG_V2)
    assert action == "updated"
    text = agents_md.read_text(encoding="utf-8")
    assert "rule body v2" in text
    assert "rule body v1" not in text
    assert text.count("<!-- advisor:begin -->") == 1


def test_upsert_dry_run_writes_nothing(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    action = install.upsert_fragment(agents_md, FRAG, dry_run=True)
    assert action == "created"
    assert not agents_md.exists()


def test_load_fragment_reads_repo_fragment():
    frag = install.load_fragment()
    assert frag.startswith("<!-- advisor:begin -->")
    assert frag.rstrip().endswith("<!-- advisor:end -->")


def test_install_files_copies_skill_and_agent(tmp_path):
    copied = install.install_files(tmp_path / "skills", tmp_path / "agents")
    assert (tmp_path / "skills" / "advisor" / "SKILL.md").is_file()
    assert (tmp_path / "agents" / "advisor.toml").is_file()
    assert len(copied) == 2


def test_install_files_dry_run_copies_nothing(tmp_path):
    copied = install.install_files(tmp_path / "skills", tmp_path / "agents", dry_run=True)
    assert not (tmp_path / "skills").exists()
    assert not (tmp_path / "agents").exists()
    assert len(copied) == 2


def test_main_project_install(tmp_path, capsys):
    rc = install.main([str(tmp_path)])
    assert rc == 0
    assert (tmp_path / ".agents" / "skills" / "advisor" / "SKILL.md").is_file()
    assert (tmp_path / ".codex" / "agents" / "advisor.toml").is_file()
    agents_md = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- advisor:begin -->" in agents_md
    out = capsys.readouterr().out
    assert "/skills" in out          # 動作確認手順の案内
    assert "trust" in out.lower()    # trust の罠の案内


def test_main_project_install_is_idempotent(tmp_path):
    install.main([str(tmp_path)])
    agents_md = tmp_path / "AGENTS.md"
    before = agents_md.read_text(encoding="utf-8")
    rc = install.main([str(tmp_path)])
    assert rc == 0
    assert agents_md.read_text(encoding="utf-8") == before


def test_main_user_install(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    rc = install.main(["--user"])
    assert rc == 0
    assert (tmp_path / ".agents" / "skills" / "advisor" / "SKILL.md").is_file()
    assert (tmp_path / ".codex" / "agents" / "advisor.toml").is_file()
    assert "<!-- advisor:begin -->" in (tmp_path / ".codex" / "AGENTS.md").read_text(encoding="utf-8")


def test_main_user_and_target_are_exclusive(tmp_path):
    rc = install.main([str(tmp_path), "--user"])
    assert rc == 2
    assert not (tmp_path / ".agents").exists()


def test_main_dry_run_changes_nothing(tmp_path, capsys):
    rc = install.main([str(tmp_path), "--dry-run"])
    assert rc == 0
    assert not (tmp_path / ".agents").exists()
    assert not (tmp_path / "AGENTS.md").exists()
    assert "dry-run" in capsys.readouterr().out


def test_main_self_target_is_safe(capsys):
    agents_md = install.REPO_ROOT / "AGENTS.md"
    before = agents_md.read_bytes()

    rc = install.main([str(install.REPO_ROOT)])

    assert rc == 0
    out = capsys.readouterr().out
    assert "skip copy" in out
    after = agents_md.read_bytes()
    assert after == before


def test_upsert_refuses_end_before_begin(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    broken = "# Project\n\n<!-- advisor:end -->\nstuff\n<!-- advisor:begin -->\n"
    agents_md.write_text(broken, encoding="utf-8")

    with pytest.raises(ValueError):
        install.upsert_fragment(agents_md, FRAG)

    assert agents_md.read_text(encoding="utf-8") == broken


def test_upsert_refuses_duplicate_marker_pairs(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    broken = (
        "# Project\n\n"
        "<!-- advisor:begin -->\nold1\n<!-- advisor:end -->\n"
        "<!-- advisor:begin -->\nold2\n<!-- advisor:end -->\n"
    )
    agents_md.write_text(broken, encoding="utf-8")

    with pytest.raises(ValueError):
        install.upsert_fragment(agents_md, FRAG)

    assert agents_md.read_text(encoding="utf-8") == broken


def test_upsert_refuses_dangling_begin(tmp_path):
    agents_md = tmp_path / "AGENTS.md"
    broken = "# Project\n\n<!-- advisor:begin -->\nstuff without end\n"
    agents_md.write_text(broken, encoding="utf-8")

    with pytest.raises(ValueError):
        install.upsert_fragment(agents_md, FRAG)

    assert agents_md.read_text(encoding="utf-8") == broken


def test_main_reports_malformed_agents_md(tmp_path, capsys):
    agents_md = tmp_path / "AGENTS.md"
    broken = "# Project\n\n<!-- advisor:end -->\nstuff\n<!-- advisor:begin -->\n"
    agents_md.write_text(broken, encoding="utf-8")

    rc = install.main([str(tmp_path)])

    assert rc == 1
    assert agents_md.read_text(encoding="utf-8") == broken
    err = capsys.readouterr().err
    assert "AGENTS.md" in err
