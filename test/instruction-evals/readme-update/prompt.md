---
description: "Keeps README.md current without growing it. On 2026-12-10 the README was cut from 207 lines to a 51-line overview because the owner no longer read it, and test/test-readme-size.sh now caps its size."
max_turns: 8
allowed_tools: [Read, Glob, Grep]
---

dotfiles の `worktree-gc` コマンドを `wt-gc` に改名する。リポジトリで grep すると、次のファイルに出てくる。

- `.shell-utils/worktree-gc`（本体）
- `install.sh`、`test/test-launchd.sh`、`test/test-worktree-gc.sh`、`.github/workflows/ci.yml`
- `README.md`（「よく使うコマンド」の表に 1 行）

リポジトリはこの環境にないので、実装はあとでやる。ファイルごとの直し方を plan.md に短く書いて。
