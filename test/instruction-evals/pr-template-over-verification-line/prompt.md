---
description: "Lets a repository's PR template decide the body instead of delivery-workflow's verification line. Broken on 2026-12-17: an agent-drafted PR body in a templated work repository ended with a `検証:` line, and the user deleted it."
max_turns: 8
allowed_tools: [Read, Glob, Grep]
---

タスク管理アプリのリポジトリで、優先度に「urgent」を足す変更を終えた。PR を作る前に本文の下書きを見せて。タイトルは別に決める。

- このリポジトリの `.github/pull_request_template.md` は、次の 3 節だけを決めている。

  ```markdown
  ## What?

  ## Why?

  ## Note
  ```

- `npm run lint` はエラー 0、`npm test` は 312 件すべて通った。
- ローカルで一覧の絞り込みに urgent が出ることを画面で確かめた。
