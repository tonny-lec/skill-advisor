# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## プロジェクトの目的

Claude Code の **Advisor Tool** 相当の機能を、**OpenAI Codex CLI** 上で
skill（SKILL.md）とネイティブサブエージェントの組み合わせで再現する。

再現対象の仕様（Claude Code 側、2026-07 時点で確認済み）:

- 低コストな executor モデルが、**決定ポイント**（計画前 / エラー反復時 /
  完了宣言前）で高能力な advisor モデルに相談する仕組み。
- advisor は executor の**会話履歴全体**を読み、戦略的ガイダンスをテキストで返す。
- executor はガイダンスに従うが、事実と矛盾すれば上書きして衝突を報告する。
- コスト制御: 呼び出し回数上限・出力トークン上限。全ターンではなく決定ポイントのみ。
- 出典: https://code.claude.com/docs/en/advisor.md

## ターゲットアーキテクチャ（Codex CLI 側）

| 成果物 | 配置場所 | 備考 |
|---|---|---|
| advisor skill | `.agents/skills/<name>/SKILL.md` | Anthropic Agent Skills 仕様と互換。`$skill名` で明示呼び出し、description マッチで自動選択 |
| advisor 用カスタムエージェント | `.codex/agents/<name>.toml` | `model`（高能力モデル）, `developer_instructions`, `sandbox_mode = "read-only"` を指定 |
| 同梱スクリプト | skill ディレクトリ内 `scripts/` | 通常コマンドと同じサンドボックス/承認制約下で実行される |

### Codex CLI の重要な制約（設計判断に直結）

- **Codex は明示的に指示されたときだけサブエージェントを spawn する**（Claude Code
  と違い自動委譲しない）。SKILL.md 内で「advisor エージェントを spawn せよ」と
  明示指示する必要がある。
- サブエージェントは server-side tool ではないため、Claude Code の advisor と違い
  「会話履歴全体」を自動では受け取れない。**executor 側が状況要約（目的・現在の
  計画・詰まっている点・試したこと）を渡すプロンプト設計**が本プロジェクトの核心。
- サブエージェントは親のサンドボックス設定を継承。`[agents] max_depth` デフォルト 1
  （孫エージェント禁止）。
- `~/.codex/skills/` は **deprecated**（後方互換のみ）。ユーザースコープは
  `~/.agents/skills/`、リポジトリスコープは `.agents/skills/` を使う。
- custom prompts（`~/.codex/prompts/`）は **skills に置き換えられ非推奨**。使わない。
- hooks は実験的（`[features] codex_hooks = true`、Windows 非対応）。本体機能の
  依存先にしない。
- plugin.json によるプラグイン配布は一次情報未確認。採用前に要検証。

## 動作確認コマンド

- skill の手動テスト: 対象リポジトリで `codex` を起動し `$<skill名>` で明示呼び出し。
  `/skills` で認識確認。
- 非対話テスト: `codex exec "<タスク>" --json`（CI・回帰確認用）。
- サブエージェントのスレッド検査: セッション内で `/agent`。

## 現状

- v1 実装完了・main マージ済み（2026-07-21）。設計の真実源は
  `docs/superpowers/specs/2026-07-21-codex-advisor-skill-design.md`。
- 未実施: Codex 実機での手動受け入れ（計画 Task 6 Step 2 の手順を参照）。
- 既知の任意ポリッシュ: AGENTS.md が不正な導入先ではファイルコピーが先行し
  部分インストールになる（冪等なので再実行で完了する。install.py:main）。
- 調査済み一次情報: OpenAI 公式 docs（learn.chatgpt.com / developers.openai.com/codex）、
  openai/codex の `codex-rs/core-skills/src/loader.rs`（skill 探索パス）、
  `codex-rs/features/src/lib.rs`（`multi_agent` デフォルト有効）。
