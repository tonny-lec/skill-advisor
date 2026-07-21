import sys
from pathlib import Path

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
