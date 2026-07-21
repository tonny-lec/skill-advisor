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


def _validate_markers(agents_md: Path, text: str) -> None:
    """BEGIN/END マーカーが単一かつ正しい順序であることを確認する。

    いずれかのマーカーが存在する場合のみ検証し、違反時は書き込み前に
    ValueError を送出する。
    """
    begin_count = text.count(BEGIN)
    end_count = text.count(END)
    if begin_count == 0 and end_count == 0:
        return
    if begin_count != 1 or end_count != 1:
        raise ValueError(
            f"{agents_md}: advisor マーカーの数が不正です "
            f"(begin={begin_count}, end={end_count})。手動で修復してください。"
        )
    if text.index(BEGIN) > text.index(END):
        raise ValueError(
            f"{agents_md}: advisor マーカーの順序が不正です "
            f"(<!-- advisor:end --> が <!-- advisor:begin --> より前にあります)。"
            "手動で修復してください。"
        )


def upsert_fragment(agents_md: Path, fragment: str, dry_run: bool = False) -> str:
    """AGENTS.md にマーカー付き断片を作成/挿入/更新する。冪等。"""
    fragment = fragment.strip() + "\n"
    if agents_md.exists():
        text = agents_md.read_text(encoding="utf-8")
        _validate_markers(agents_md, text)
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


import argparse
import shutil
import sys


def install_files(skills_dir: Path, agents_dir: Path, dry_run: bool = False) -> list[str]:
    """skill ディレクトリとエージェント TOML を宛先へコピーする。"""
    jobs = [
        (REPO_ROOT / ".agents" / "skills" / "advisor", skills_dir / "advisor", "dir"),
        (REPO_ROOT / ".codex" / "agents" / "advisor.toml", agents_dir / "advisor.toml", "file"),
    ]
    copied: list[str] = []
    for src, dst, kind in jobs:
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if kind == "dir":
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
        copied.append(str(dst))
    return copied


NEXT_STEPS = """
インストール完了。次を確認してください:

1. 対象プロジェクトが Codex で trusted になっていること
   （untrusted だと .codex/ の設定は黙って無視されます。codex 内で確認）
2. 動作確認: codex を起動 → /skills で advisor が見えること
   → 玩具タスクで `$advisor plan` を1回テスト発火 → /agent で spawn を確認
3. 発火状況は .advisor/log.tsv で観測できます
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="advisor skill installer")
    parser.add_argument("target", nargs="?", default=None, help="対象リポジトリ（省略時: カレント）")
    parser.add_argument("--user", action="store_true", help="ユーザースコープへ配置")
    parser.add_argument("--dry-run", action="store_true", help="変更のプレビューのみ")
    args = parser.parse_args(argv)

    if args.user and args.target is not None:
        print("error: 対象パスと --user は同時に指定できません", file=sys.stderr)
        return 2

    if args.user:
        home = Path.home()
        skills_dir = home / ".agents" / "skills"
        agents_dir = home / ".codex" / "agents"
        agents_md = home / ".codex" / "AGENTS.md"
    else:
        target = Path(args.target or ".").resolve()
        skills_dir = target / ".agents" / "skills"
        agents_dir = target / ".codex" / "agents"
        agents_md = target / "AGENTS.md"

    prefix = "[dry-run] " if args.dry_run else ""
    if not args.user and target == REPO_ROOT:
        print(f"{prefix}skip copy: target はこのリポジトリ自身（既にソースレイアウト）")
    else:
        for dst in install_files(skills_dir, agents_dir, dry_run=args.dry_run):
            print(f"{prefix}copy -> {dst}")
    try:
        action = upsert_fragment(agents_md, load_fragment(), dry_run=args.dry_run)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{prefix}AGENTS.md: {action} ({agents_md})")
    if not args.dry_run:
        print(NEXT_STEPS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
