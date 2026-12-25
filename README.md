# dotfiles

[![CI](https://github.com/WatanabeToshimitsu/dotfiles/actions/workflows/ci.yml/badge.svg)](https://github.com/WatanabeToshimitsu/dotfiles/actions/workflows/ci.yml)

個人の開発環境と Claude Code・Codex の設定です。macOS、Linux、WSL2 に対応します。

## インストール

```bash
git clone https://github.com/WatanabeToshimitsu/dotfiles.git ~/dotfiles
cd ~/dotfiles
bash install.sh
```

端末ごとの設定や秘密情報は `~/.zshrc.local` に書きます。このファイルは Git で管理しません。1Password から生成する場合は `dotfiles-secrets.sh` を実行してください。

Codex の Herdr 連携には端末タイトル設定と `/hooks` の承認が必要です。[自動引き継ぎと除外設定](docs/herdr.md)

## 全体像

- `~/.claude/` などの設定ファイルはリポジトリへのシンボリックリンク
- エージェント設定の正本は `claude/` にある
  - `claude/CLAUDE.md`: 毎回読み込まれる共通ルール
  - `claude/skills/`: 作業手順（PRのレビュー画面は `review-workspace`）
  - `claude/hooks/`: 危険な操作を止めるチェック
- Codex は `claude/` と[端末内のスキル](codex/README.md#machine-local-skills)を同期する。`codex/generated/` は編集しない
- 外部からは ponytail（変更を最小限に抑えるプラグイン）を入れ、pstack からは考え方を 10 項目だけ取り込んでいる
- ルールを追加するのは、同じ課題をルールあり・なしで実行して、結果がよくなったときだけ

## よく使うコマンド

| コマンド | 内容 |
| --- | --- |
| `gcd` | リポジトリを選んで移動する |
| `gco` | ブランチを切り替える。別の worktree で使用中なら、その worktree へ移動する |
| `worktree-gc` | マージ済みの worktree を洗い出す。`--apply` で削除する |

## 困ったときは

| 状況 | 対処 |
| --- | --- |
| 何かがおかしい | `~/.shell-utils/dotfiles-doctor.sh --harness-only` で診断する |
| 設定が反映されない | `bash install.sh --symlinks-only` でリンクを張り直す |
| Codex の挙動が Claude と違う | `bash install.sh --codex-only` で設定を同期する |
| エージェントの操作がフックに拒否された | 拒否理由を読む。誤検知なら Issue を立てる。別の書き方で回避させない |
| `claude/settings.json` に覚えのない差分がある | `/model` などの CLI 操作や、ツールのインストーラーが書き換えたもの。同期はエージェントに任せる |
| Claude の使用量の上限が気になる | `python3 ~/.claude/hooks/plan-budget.py check --usd <見積もり>` で確認する |

## もっと詳しく知りたいときは

このリポジトリでエージェントを起動して質問してください。エージェント向けの指示はルートの `CLAUDE.md`（Codex は `AGENTS.md`）に、運用の詳細は `docs/agent-operations.md` にあります。
