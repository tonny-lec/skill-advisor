# Codex CLI 向け advisor skill 設計

日付: 2026-07-21
状態: レビュー待ち

## 目的

Claude Code の Advisor Tool（executor モデルが決定ポイントで高能力な advisor モデルに
相談するサーバー側 tool）を、OpenAI Codex CLI 上で skill + ネイティブサブエージェント
で再現する。

再現する性質:

- 3つの決定ポイントで起動する: 計画確定前 / エラー反復時 / 完了宣言前
- advisor は executor の状況を踏まえた戦略ガイダンスをテキストで返す
- executor は原則ガイダンスに従うが、事実と矛盾すれば事実を優先し矛盾を報告する
- コスト制御: 決定ポイントのみの起動と出力量の上限

再現しない性質（非目標）:

- 会話履歴全体の自動受け渡し（Codex に機構がない。構造化ブリーフで代替する）
- 生成途中テキストの参照、encrypted result、pause_turn 等の API 仕様
- 完全自動の発火保証（AGENTS.md ルールは確率を上げる装置であり保証ではない。
  発火ログで実態を観測し、将来の強制強化の判断材料にする）

## 確定した設計判断

| 論点 | 決定 |
|---|---|
| スコープ | 3決定ポイントすべて（フル再現） |
| 構成 | 単一 skill `$advisor`（モード引数 plan/stuck/done）+ 単一カスタムエージェント |
| トリガー | AGENTS.md へのルール追記（マーカー付き断片） |
| 情報受渡 | executor が構造化ブリーフを作成、advisor は read-only で自ら裏取り |
| モデル | `model = "gpt-5.6-terra"` を明示 + `model_reasoning_effort = "high"`（2026-07-22 変更。当初はモデル非固定だったが、spawn の安定性確保とレビュー役のティア保証のため固定に切り替え） |
| 配布 | install.py（uv + PEP 723 単一ファイル）同梱 |

## リポジトリ構成

リポジトリ自体をインストール済みレイアウトと同一にし、このリポジトリで `codex` を
起動するだけでドッグフーディングできるようにする。

```
skill-advisor/
├── CLAUDE.md
├── README.md                      # 導入手順・使い方・注意事項
├── install.py                     # インストーラ（uv + PEP 723、標準ライブラリのみ）
├── tests/
│   └── test_install.py            # install.py の pytest
├── .agents/
│   └── skills/
│       └── advisor/
│           └── SKILL.md           # skill 本体（repo スコープで自動発見される）
├── .codex/
│   └── agents/
│       └── advisor.toml           # advisor カスタムエージェント定義
├── fragments/
│   └── agents-md-advisor.md       # 導入先 AGENTS.md に追記する断片
└── docs/superpowers/specs/        # 本ドキュメント
```

## コンポーネント設計

### 1. SKILL.md（`.agents/skills/advisor/SKILL.md`）

frontmatter:

- `name: advisor`
- `description`: 3つの決定ポイントを英語で明記（before finalizing a multi-file plan /
  after the same error repeats twice / before declaring completion）。暗黙マッチは補助、
  主トリガーは AGENTS.md ルール。

executor への手順:

1. モードを確定する（`$advisor plan|stuck|done`。省略時は文脈から判定）
2. ブリーフを作成する。**全欄必須**（自由記述にすると衝突・仮定・失敗は書かれない）:
   - 目的（ユーザーの元の依頼）
   - 現在の計画または状況（箇条書き）
   - 試したことと結果の生の記録（時系列。失敗も省略せず書く）
   - 認識している矛盾・不確かな点
   - 置いた仮定
   - 詰まっている点・相談事項
   - 関連ファイル（file:line）
   - 守るべき制約（AGENTS.md の関連ルール）
3. **advisor エージェントを1体 spawn する**（"spawn one subagent using the advisor
   agent" と明示。Codex は頼まないと spawn しない）。prompt = ブリーフ + モード別
   レビュー観点
4. 発火ログを1行追記する: `.advisor/log.tsv` に
   `日時 <TAB> モード <TAB> 相談事項の要約` （AGENTS.md ルールの実発火率を観測する
   ため。ディレクトリがなければ作成、失敗しても本処理は続行）
5. ガイダンス受領後: 原則従う。ファイル内容・実行結果と矛盾する場合は事実を優先し、
   矛盾の内容をユーザーに報告する
6. ガイダンスの要点（Assessment / Recommendation / Risks）をユーザーに表示する

モード別レビュー観点（spawn prompt に埋め込む）:

- `plan`: より単純な代替案 / 要件の漏れ / リスクと不可逆操作 / 影響範囲の過小評価
- `stuck`: 根本原因仮説の立て直し / executor が疑っていない前提を疑う / 別アプローチ /
  同じ修正の3回目を止める
- `done`: 要件の網羅 / 実行証拠（テスト出力）の有無 / エッジケース / 「動くはず」の検出。
  **advisor は機械的証拠（git status、テスト出力等）を自分で読んで確認する**
  （ブリーフの「テスト通った」を信じない）

フォールバック: spawn に失敗した場合（サブエージェント無効環境等）、executor 自身が
モード別観点をセルフレビューとして適用し、「advisor は起動できなかった」と明示的に
ユーザーへ報告する。静かに劣化しない。

### 2. advisor.toml（`.codex/agents/advisor.toml`）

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

設計意図:

- read-only は TOML の `sandbox_mode` で機械的に強制する（プロンプト頼みにしない）
- 「問題なし」「判断不能」を正答として明記する（逃げ道がないと空指摘や捏造に縮退する）
- 洞察の質は effort ではなくモード別チェック観点（prompt 側）で作る。effort 引き上げ
  単体には「書かれていないことに気づく力」を期待しない
- 生ログ転記禁止 + file:line 指定で、executor 側コンテキストを汚さない

### 3. AGENTS.md 断片（`fragments/agents-md-advisor.md`）

マーカー `<!-- advisor:begin -->` 〜 `<!-- advisor:end -->` で囲み、冪等な追記・更新を
可能にする。本文はトークン経済のため最小限に保つ:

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

### 4. install.py

- `./install.py [対象パス]`: `.agents/skills/advisor/`・`.codex/agents/advisor.toml` を
  コピーし、対象の `AGENTS.md` にマーカー間断片を挿入または更新
- `./install.py --user`: `~/.agents/skills/` と `~/.codex/agents/` へ配置、
  `~/.codex/AGENTS.md` に断片を追記
- `--dry-run`: 変更内容のプレビュー
- 冪等性: 2回実行しても重複しない。断片が更新されていればマーカー間を差し替える
- インストール完了時に案内を表示する:
  - プロジェクトが Codex で trusted か確認すること（untrusted だと `.codex/` は
    **黙って無視される**）
  - 動作確認手順: `codex` 起動 → `/skills` で認識確認 → `$advisor plan` をテスト発火

### 5. README.md

導入手順・3モードの使い方に加え、既知の注意を記載:

- git worktree 内ではプロジェクトスコープの `.codex/` 設定が無視される既知 issue が
  ある（openai/codex#27133）。worktree 運用が主なら `--user` インストールを推奨
- advisor のモデルティアは executor 以上にする
- `.advisor/log.tsv` の見方（ルールが守られているかの観測点）

## データフロー

```
[AGENTS.md ルール or ユーザーの $advisor 入力]
  → executor: モード確定 → ブリーフ作成（全欄必須）
  → executor: 発火ログ1行追記（.advisor/log.tsv）
  → executor: advisor エージェントを spawn（prompt = ブリーフ + モード別観点）
  → advisor: file:line と git diff/log を自分で裏取り（read-only）
             done モードでは機械的証拠も自分で確認
  → advisor: Assessment / Recommendation / Risks（500語以内、file:line 引用）
  → executor: 原則従う。事実と矛盾すれば事実優先 + 矛盾をユーザーに報告
  → executor: ガイダンス要点をユーザーに表示
```

## エラー処理

| 状況 | 挙動 |
|---|---|
| サブエージェント spawn 失敗 | executor がモード別観点でセルフレビューし、advisor 不在を明示報告 |
| ガイダンスが事実と矛盾 | 事実を優先し、矛盾をユーザーに報告（黙って選ばない） |
| 発火ログ書き込み失敗 | 無視して本処理を続行（ログは観測用であり本質でない） |
| AGENTS.md が存在しない導入先 | install.py が新規作成 |

## テスト

1. **install.py**: pytest（TDD で作成）。一時ディレクトリに対して、配置結果 /
   2回実行の冪等性 / 断片更新時の差し替え / `--user`・`--dry-run` を検証
2. **skill 受け入れ（手動）**: このリポジトリで `codex` を起動し、`/skills` で認識、
   玩具タスクで `$advisor plan` → `/agent` で spawn 確認 → ガイダンス表示と
   発火ログ追記を確認
3. **回帰スモーク**: `codex exec --json` での非対話実行が通ることを確認

## 取り入れた知見（user-chat/knowledge/tech より）

- ブリーフの強制記入欄・advisor の逃げ道・簡潔指示の省略
  （gpt-56-prompting-essence, gpt-56-model-profile: 衝突・仮定・失敗は書けと
  言わないと書かれない。逃げ道1行で捏造が消える。gpt-5.6 は素で簡潔）
- effort ではなくチェックリストで洞察を作る（gpt56-subagent-tier-effort-balance:
  暗黙の穴の検出は effort を上げても改善しない）
- done モードの機械的証拠確認・生ログ転記禁止（agent-failure-detection-layers:
  自己申告は候補生成であり判定に使えない。サブエージェントの価値は蒸留結果だけ返すこと）
- 発火ログによる遵守率の観測（gpt-codex-quirk-findings: AGENTS.md 遵守は衝突時 2/3、
  守られなかった証拠が次の強制強化の判断材料になる）
- trust の罠・worktree 既知バグの案内（codex-standalone-harness-bootstrap）
- 構造化ブリーフ + fresh spawn の構成維持（codex-token-analysis-playbook: fork は
  親 transcript を複製し高コスト）

## 将来拡張（本体には含めない）

- **done モードの Stop hook 強制**: Codex hooks（実験的、Claude Code スキーマ互換）の
  Stop hook で「transcript に advisor 実行痕跡がなければ block」を機械強制できる
  見込み（skill-to-harness-enforcement: 文書トリガーは強制強度レベル1〜2）。
  発火ログで plan/stuck/done の遵守率を観測し、done の遵守漏れが実際に観測されたら
  導入を検討する
- 仕様の穴出しに特化した第2 advisor プロファイル（軽量ティア + high effort が
  「要確認」列挙に強いという実測がある）
