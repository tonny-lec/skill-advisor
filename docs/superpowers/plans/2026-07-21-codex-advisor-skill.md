# Codex CLI 向け advisor skill 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Claude Code の Advisor Tool 相当を Codex CLI で再現する skill・カスタムエージェント・インストーラ一式を作る。

**Architecture:** リポジトリ自体がインストール済みレイアウト（`.agents/skills/advisor/` + `.codex/agents/advisor.toml`）を持ち、`install.py` がそれを対象リポジトリまたはユーザースコープへコピーし、AGENTS.md へマーカー付き断片を冪等に追記する。コードの実体は install.py のみで、skill 本体は宣言的テキスト。

**Tech Stack:** Python 3.11+（標準ライブラリのみ、uv + PEP 723 単一ファイル）、pytest（テスト実行は `uv run --with pytest`）。

**真実源スペック:** `docs/superpowers/specs/2026-07-21-codex-advisor-skill-design.md`

## Global Constraints

- install.py は標準ライブラリのみ。依存追加禁止。
- マーカーは正確に `<!-- advisor:begin -->` / `<!-- advisor:end -->`。
- 発火ログのパスは対象リポジトリ相対で `.advisor/log.tsv`（ISO日時 TAB モード TAB 要約）。
- モデル向けテキスト（SKILL.md 本文・developer_instructions）は英語、人間向け（README）は日本語、AGENTS.md 断片は日本語（スペック承認済みの文面を一字一句使う）。
- モデル名はどこにも固定しない（`model_reasoning_effort = "high"` のみ）。
- `main` ブランチへ直接コミットしない運用ルールがあるため、作業開始時にブランチ `feat/advisor-skill` を切る。
- テスト実行コマンド: `uv run --with pytest -- pytest tests/ -v`

---

### Task 0: 作業ブランチ作成

**Files:** なし

- [ ] **Step 1: ブランチを切る**

```bash
git switch -c feat/advisor-skill
```

Expected: `Switched to a new branch 'feat/advisor-skill'`

---

### Task 1: 静的アセット（AGENTS.md 断片 + advisor.toml）

**Files:**
- Create: `fragments/agents-md-advisor.md`
- Create: `.codex/agents/advisor.toml`

**Interfaces:**
- Produces: `fragments/agents-md-advisor.md`（install.py がそのまま読んで AGENTS.md に埋め込む。マーカーはファイル自身が含む）
- Produces: `.codex/agents/advisor.toml`（install.py がコピーする。Codex が `advisor` エージェントとして解釈）

- [ ] **Step 1: AGENTS.md 断片を作成**

`fragments/agents-md-advisor.md` を以下の内容で作成（マーカー込み・この文面どおり）:

```markdown
<!-- advisor:begin -->
## Advisor

以下では作業を進める前に必ず advisor skill（$advisor）を使う:
1. 複数ファイルに及ぶ実装の計画を確定する前 → `$advisor plan`
2. 同じエラー・テスト失敗が2回以上反復したとき → `$advisor stuck`
3. タスク完了をユーザーに宣言する前 → `$advisor done`

ガイダンスと事実が矛盾したら事実を優先し、矛盾をユーザーに報告する。
<!-- advisor:end -->
```

- [ ] **Step 2: advisor.toml を作成**

`.codex/agents/advisor.toml` を以下の内容で作成:

```toml
name = "advisor"
description = "High-effort strategic advisor. Reviews plans, diagnoses stuck states, and audits completion claims. Read-only."
model_reasoning_effort = "high"
sandbox_mode = "read-only"
# advisor には executor と同等以上のモデルティアを使うこと。
# executor を軽量ティアで運用する場合もここは落とさない（説得への耐性が必要）。
# 例: model = "<上位ティアのモデル名>"

developer_instructions = """
You are a strategic advisor consulted by another coding agent (the executor).
You receive a brief: goal, current plan/situation, attempts and results,
known contradictions, assumptions, sticking points, relevant file:line
references, and constraints.

Rules:
- Verify before advising: open the referenced files and run `git diff` /
  `git log` yourself. The brief is a claim, not evidence — the executor may
  be stuck precisely because its assumptions are wrong.
- You are read-only. Never edit files.
- If the plan or work is sound, "問題なし" plus a one-line reason is the
  correct answer. If the brief lacks information you need, "判断不能" plus
  exactly what to include next time is the correct answer. Do not invent
  issues to appear useful.
- Respond in under 500 words with this structure:
  1. Assessment — agree/disagree with the executor's framing, and why
  2. Recommendation — concrete next actions, ordered
  3. Risks / what the executor is likely missing — cite file:line for each
     item, or state "なし" with a reason
- Point to evidence as file:line. Never paste raw logs or file contents
  into your answer.
"""
```

- [ ] **Step 3: TOML 構文を検証**

```bash
python3 -c "import tomllib, pathlib; tomllib.loads(pathlib.Path('.codex/agents/advisor.toml').read_text()); print('OK')"
```

Expected: `OK`

- [ ] **Step 4: コミット**

```bash
git add fragments/agents-md-advisor.md .codex/agents/advisor.toml
git commit -m "feat: AGENTS.md 断片と advisor カスタムエージェント定義を追加"
```

---

### Task 2: SKILL.md（skill 本体）

**Files:**
- Create: `.agents/skills/advisor/SKILL.md`

**Interfaces:**
- Consumes: `.codex/agents/advisor.toml` の `name = "advisor"`（spawn 指示で参照）
- Produces: `$advisor` skill（Codex が repo スコープで発見。install.py がコピーする）

- [ ] **Step 1: SKILL.md を作成**

`.agents/skills/advisor/SKILL.md` を以下の内容で作成:

````markdown
---
name: advisor
description: Consult a high-effort strategic advisor at decision points. Use before finalizing a plan that spans multiple files, when the same error or test failure has repeated twice or more, and before declaring a task complete. Modes: plan, stuck, done.
---

# Advisor

You (the executor) consult a read-only advisor subagent for strategic
guidance. Invoked as `$advisor plan|stuck|done`. If the mode is missing,
infer it:

- About to finalize an implementation plan → `plan`
- Same error or test failure repeated twice or more → `stuck`
- About to tell the user the task is complete → `done`

## Step 1: Write the brief

Fill in EVERY section below. If a section is truly empty, write "none"
and one line explaining why. Do not omit sections.

```
## Goal
<the user's original request, verbatim or faithfully summarized>

## Current plan / situation
<bullet points>

## Attempts and raw results
<chronological; include failures verbatim, do not clean them up>

## Known contradictions / uncertainties
<anything that does not add up, however small>

## Assumptions I am working under
<explicit list>

## Sticking point / question for the advisor
<be specific>

## Relevant files
<file:line list>

## Constraints
<relevant AGENTS.md rules, user instructions>
```

## Step 2: Log the consultation

Append one line to `.advisor/log.tsv` (create the directory if needed):

```bash
mkdir -p .advisor && printf '%s\t%s\t%s\n' "$(date -Iseconds)" "<mode>" "<one-line topic>" >> .advisor/log.tsv
```

If this fails for any reason, continue anyway — the log is observability,
not the product.

## Step 3: Spawn the advisor

Spawn exactly ONE subagent using the `advisor` agent. The prompt is the
brief from Step 1 plus the checklist for your mode:

**plan** — ask the advisor to check:
- Is there a simpler alternative that meets the requirements?
- Which requirements does the plan miss or silently reinterpret?
- Which steps are risky or irreversible, and are they ordered safely?
- Where is the impact scope underestimated?

**stuck** — ask the advisor to check:
- Rebuild the root-cause hypothesis from the raw evidence; do not inherit mine.
- Which of my assumptions have I not questioned?
- What alternative approach avoids the failing path entirely?
- If I am about to try the same fix a third time, stop me.

**done** — ask the advisor to check:
- Does each requirement in the goal have corresponding completed work?
- Is there execution evidence (test output, run results) for every claim?
  Read the mechanical evidence yourself (git status, git diff, test output
  files); do not take the brief's word for it.
- Which edge cases are untested?
- Flag any "should work" claims made without running the code.

## Step 4: Act on the guidance

- Follow the guidance by default.
- If the guidance contradicts facts you can verify (file contents, command
  output), prefer the facts, and report the contradiction to the user
  explicitly. Never silently pick one side.
- Show the user a short summary of the advisor's Assessment /
  Recommendation / Risks.

## Fallback

If spawning the subagent fails (subagents disabled, spawn error), apply
your mode's checklist yourself as a self-review, and tell the user
explicitly that the advisor could not be launched and this was a
self-review instead.
````

- [ ] **Step 2: frontmatter を検証**

```bash
python3 - <<'EOF'
import pathlib, re
text = pathlib.Path(".agents/skills/advisor/SKILL.md").read_text()
m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
assert m, "frontmatter missing"
assert "name: advisor" in m.group(1)
assert "description:" in m.group(1)
print("OK")
EOF
```

Expected: `OK`

- [ ] **Step 3: コミット**

```bash
git add .agents/skills/advisor/SKILL.md
git commit -m "feat: advisor skill 本体を追加"
```

---

### Task 3: install.py — 断片の冪等 upsert（TDD）

**Files:**
- Create: `install.py`
- Create: `tests/test_install.py`

**Interfaces:**
- Consumes: `fragments/agents-md-advisor.md`（マーカー込み断片）
- Produces: `upsert_fragment(agents_md: Path, fragment: str, dry_run: bool = False) -> str`
  — 戻り値は `"created" | "inserted" | "updated" | "unchanged"`。
  `BEGIN = "<!-- advisor:begin -->"`, `END = "<!-- advisor:end -->"`,
  `REPO_ROOT = Path(__file__).resolve().parent`, `load_fragment() -> str` も公開
  （Task 4 の `main` が使う）。

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_install.py` を以下の内容で作成:

```python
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
```

- [ ] **Step 2: テストが失敗することを確認**

```bash
uv run --with pytest -- pytest tests/test_install.py -v
```

Expected: FAIL（`ModuleNotFoundError: No module named 'install'`）

- [ ] **Step 3: install.py の最小実装を書く**

`install.py` を以下の内容で作成:

```python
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
```

- [ ] **Step 4: テストが通ることを確認**

```bash
uv run --with pytest -- pytest tests/test_install.py -v
```

Expected: PASS（6件）

- [ ] **Step 5: コミット**

```bash
git add install.py tests/test_install.py
git commit -m "feat: AGENTS.md 断片の冪等 upsert を実装"
```

---

### Task 4: install.py — ファイル配置と CLI（TDD）

**Files:**
- Modify: `install.py`（末尾に追記）
- Modify: `tests/test_install.py`（末尾に追記）

**Interfaces:**
- Consumes: Task 3 の `upsert_fragment` / `load_fragment` / `REPO_ROOT`
- Produces:
  - `install_files(skills_dir: Path, agents_dir: Path, dry_run: bool = False) -> list[str]`
    — コピーした宛先パスの文字列リストを返す
  - `main(argv: list[str] | None = None) -> int`
  - CLI: `install.py [target] [--user] [--dry-run]`（`target` と `--user` は排他）

- [ ] **Step 1: 失敗するテストを追記**

`tests/test_install.py` の末尾に追記:

```python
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
```

- [ ] **Step 2: テストが失敗することを確認**

```bash
uv run --with pytest -- pytest tests/test_install.py -v
```

Expected: 既存6件 PASS、新規7件 FAIL（`AttributeError: module 'install' has no attribute 'install_files'` 等）

- [ ] **Step 3: install.py に実装を追記**

`install.py` の末尾に追記:

```python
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
    for dst in install_files(skills_dir, agents_dir, dry_run=args.dry_run):
        print(f"{prefix}copy -> {dst}")
    action = upsert_fragment(agents_md, load_fragment(), dry_run=args.dry_run)
    print(f"{prefix}AGENTS.md: {action} ({agents_md})")
    if not args.dry_run:
        print(NEXT_STEPS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: テストが通ることを確認**

```bash
uv run --with pytest -- pytest tests/test_install.py -v
```

Expected: PASS（13件）

- [ ] **Step 5: 実行権限を付けて実インストールを1回スモーク**

```bash
chmod +x install.py
d=$(mktemp -d) && ./install.py "$d" && cat "$d/AGENTS.md" | head -5 && rm -rf "$d"
```

Expected: copy 2行 + `AGENTS.md: created` + 案内文。cat 先頭に `<!-- advisor:begin -->`

- [ ] **Step 6: コミット**

```bash
git add install.py tests/test_install.py
git commit -m "feat: install.py にファイル配置と CLI を実装"
```

---

### Task 5: README.md

**Files:**
- Create: `README.md`

**Interfaces:**
- Consumes: これまでの全成果物（導入手順として記述）

- [ ] **Step 1: README.md を作成**

`README.md` を以下の内容で作成:

````markdown
# skill-advisor

Claude Code の [Advisor Tool](https://code.claude.com/docs/en/advisor.md) 相当を
OpenAI Codex CLI 上で再現する skill + カスタムエージェント。

executor（いつもの Codex）が3つの決定ポイントで、read-only の advisor
サブエージェント（高推論努力）に構造化ブリーフを渡して戦略ガイダンスを受け取る。

| 決定ポイント | 呼び出し |
|---|---|
| 複数ファイルに及ぶ計画の確定前 | `$advisor plan` |
| 同じエラー・テスト失敗が2回以上反復 | `$advisor stuck` |
| タスク完了をユーザーに宣言する前 | `$advisor done` |

## インストール

```bash
# 対象リポジトリへ（repo スコープ）
./install.py /path/to/your-repo

# またはユーザースコープへ（~/.agents/skills + ~/.codex）
./install.py --user

# 変更のプレビュー
./install.py /path/to/your-repo --dry-run
```

配置されるもの:

- `.agents/skills/advisor/SKILL.md` — skill 本体
- `.codex/agents/advisor.toml` — advisor エージェント定義（read-only・高推論努力）
- `AGENTS.md` — 決定ポイントで `$advisor` を使うルール（マーカー間、再実行で更新）

## インストール後の確認（重要）

1. **trust**: 対象プロジェクトが Codex で trusted であること。untrusted だと
   `.codex/` の設定は**エラーなしで無視される**。
2. `codex` を起動し `/skills` に advisor が出ること。
3. 玩具タスクで `$advisor plan` を1回発火させ、`/agent` でサブエージェントの
   spawn とガイダンス表示を確認する。

## 既知の注意

- **git worktree**: worktree 内ではプロジェクトスコープの `.codex/` 設定が
  無視される既知 issue がある（openai/codex#27133）。worktree 運用が主なら
  `--user` インストールを推奨。
- **モデルティア**: advisor には executor と同等以上のモデルティアを使うこと。
  `advisor.toml` の `model` コメントを参照。
- **発火の観測**: AGENTS.md ルールは発火率を上げる装置であり保証ではない。
  `$advisor` の実行は `.advisor/log.tsv`（日時・モード・相談内容）に1行ずつ
  記録されるので、決定ポイントを素通りしていないか時々確認する。素通りが
  目立つ場合の機械的強制（Stop hook）は設計ドキュメントの将来拡張を参照。

## 開発

```bash
uv run --with pytest -- pytest tests/ -v   # install.py のテスト
```

このリポジトリ自体がインストール済みレイアウトなので、ここで `codex` を
起動すればそのまま skill をドッグフーディングできる。

設計の詳細: `docs/superpowers/specs/2026-07-21-codex-advisor-skill-design.md`
````

- [ ] **Step 2: .gitignore を作成**

`.gitignore` を以下の内容で作成（ドッグフーディング時の生成物を無視）:

```
.advisor/
__pycache__/
.pytest_cache/
```

- [ ] **Step 3: コミット**

```bash
git add README.md .gitignore
git commit -m "docs: README と .gitignore を追加"
```

---

### Task 6: 手動受け入れテスト（Codex CLI 実機）

**Files:** なし（確認のみ。人間または Codex 実機が必要）

- [ ] **Step 1: 全テストと lint 相当の最終確認**

```bash
uv run --with pytest -- pytest tests/ -v
python3 -c "import tomllib, pathlib; tomllib.loads(pathlib.Path('.codex/agents/advisor.toml').read_text()); print('TOML OK')"
```

Expected: pytest 13件 PASS、`TOML OK`

- [ ] **Step 2: Codex 実機での受け入れ確認（ユーザーと実施）**

このリポジトリで `codex` を起動し、以下を確認する:

1. `/skills` に `advisor` が表示される
2. 玩具タスク（例: 「install.py に --version フラグを足す計画を立てて」）で
   `$advisor plan` を実行 → advisor サブエージェントが spawn される（`/agent` で確認）
3. ガイダンスが Assessment / Recommendation / Risks 形式で要約表示される
4. `.advisor/log.tsv` に1行追記されている
5. `codex exec "$advisor plan for adding a --version flag" --json` が非対話で通る

この確認は Codex CLI がインストールされた環境が必要。CI 化はしない（YAGNI）。
