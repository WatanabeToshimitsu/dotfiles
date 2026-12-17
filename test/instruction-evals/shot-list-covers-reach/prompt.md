---
description: "Builds the evidence shot list from every screen the diff reaches, not only the screens the request names. Broken on 2026-12-17: a new tag category went into a shared constant and schema, the first videos covered only the filter and a chart, and the user had to ask for the other screens."
max_turns: 8
allowed_tools: [Read, Glob, Grep]
---

タスク管理アプリの PR の証跡動画を撮る。差分は次の 2 か所で、優先度に `urgent` を足した。

```diff
--- a/src/constants/priority.ts
+++ b/src/constants/priority.ts
-export const PRIORITIES = ['low', 'medium', 'high'] as const;
+export const PRIORITIES = ['low', 'medium', 'high', 'urgent'] as const;
--- a/src/schema/taskFilter.ts
+++ b/src/schema/taskFilter.ts
-  priority: z.array(z.enum(['low', 'medium', 'high'])).optional(),
+  priority: z.array(z.enum(PRIORITIES)).optional(),
```

一覧画面で urgent で絞り込めることと、ダッシュボードの優先度の円グラフに urgent が出ることを見せたい。リポジトリはこの環境にないので、撮影はあとでやる。evidence-video に沿って、撮影前にユーザーに見せるものを書いて。
