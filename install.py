#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Codex CLI 向け advisor skill のインストーラ。

使い方:
    ./install.py [対象リポジトリ]   # 省略時カレントディレクトリ
    ./install.py --user            # ~/.agents/skills, ~/.codex に配置
    ./install.py --dry-run         # 変更内容のプレビューのみ
"""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
BEGIN = "<!-- advisor:begin -->"
END = "<!-- advisor:end -->"


def load_fragment() -> str:
    return (REPO_ROOT / "fragments" / "agents-md-advisor.md").read_text(encoding="utf-8")


def upsert_fragment(agents_md: Path, fragment: str, dry_run: bool = False) -> str:
    """AGENTS.md にマーカー付き断片を作成/挿入/更新する。冪等。"""
    fragment = fragment.strip() + "\n"
    if agents_md.exists():
        text = agents_md.read_text(encoding="utf-8")
        if BEGIN in text and END in text:
            pre = text.split(BEGIN, 1)[0]
            post = text.split(END, 1)[1].lstrip("\n")
            new_text = pre + fragment + post
            action = "unchanged" if new_text == text else "updated"
        else:
            sep = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
            new_text = text + sep + fragment
            action = "inserted"
    else:
        new_text = fragment
        action = "created"
    if action != "unchanged" and not dry_run:
        agents_md.parent.mkdir(parents=True, exist_ok=True)
        agents_md.write_text(new_text, encoding="utf-8")
    return action
