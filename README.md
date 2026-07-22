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
- **model 指定は必須**: カスタムエージェント TOML の `model` を省略すると
  サブエージェントが起動しない事象を実機で確認済み（2026-07-22）。
  `advisor.toml` は `gpt-5.6-terra` を既定で固定している。別モデルに変える場合も
  `model` 行を削除しないこと。
- **モデルティア**: advisor には executor と同等以上のモデルティアを使うこと。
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
