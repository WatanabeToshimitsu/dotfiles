# エージェント運用ガイド

Claude Code・Codexの状態確認と、使い方を調整するときの手順です。環境全体の構成と導入方法は[README](../README.md)を参照してください。

## 目次

- [エージェント環境の診断](#agent-diagnostics)
- [Claudeのツール出力の圧縮](#claude-tool-output-compaction)
- [Headroomによる応答量の調整](#headroom-proxy)
- [ClaudeのBash sandbox](#claude-bash-sandbox)
- [Auto Memoryと共通ルールへの反映](#claude-auto-memory)
- [TypeScriptの言語サーバー](#typescript-lsp)
- [定期実行をエージェントに依頼する](#loop-contracts)

<a id="agent-diagnostics"></a>

## エージェント環境の診断

以下のコマンドで、エージェント環境をまとめて確認できます。

```bash
~/.shell-utils/dotfiles-doctor.sh --harness-only
```

現在の診断対象は、Headroomへの接続と削減量、MCP接続、Claude Codeのバージョン差分、Codex設定の同期状態、`~/.claude`へのリンクの欠落、外部スキルのClaude CodeとCodexでの差分、Codexのフックが実行するスクリプトの有無です。Codexのフックの承認・有効状態は診断対象外のため、Codexの`/hooks`で確認してください。出力圧縮フックの動作確認は診断対象外のため、圧縮量は[専用の統計コマンド](#claude-tool-output-compaction)で確認できます。

オプションを付けずに実行すると、端末の設定とリポジトリの差分や、Auto Memoryから共通ルールへの反映待ちも確認できます。

```bash
~/.shell-utils/dotfiles-doctor.sh
```

macOSでは、`install.sh`が毎週月曜10:00の診断を登録します。以下のコマンドで、登録状態と直近の診断結果を確認できます。

```bash
launchctl print "gui/$(id -u)/com.kz86n.dotfiles-doctor"
tail -n 80 ~/Library/Logs/dotfiles-doctor.log
```

`last exit code`が`0`なら警告なし、`1`なら警告があります。詳しい内容はログを確認してください。

<a id="claude-tool-output-compaction"></a>

## Claudeのツール出力の圧縮

フックによる圧縮の対象は、Readの本文、Grepの検索内容、成功したWebFetchの結果、MCPのテキスト部分です。画像・メタデータ・配列の全要素は保持されます。形式を判別できない出力や、エラー・診断用の語句を含む出力もそのまま残ります。保持する情報だけでサイズの目安を超える場合は、圧縮せずに渡されます。

元の出力はローカルに7日間保存され、本人だけがアクセスできます。省略された内容が必要なときは、エージェントに[`expand-tool-output`](../claude/skills/expand-tool-output/SKILL.md)での再取得を依頼してください。

以下のコマンドで、保存中のJSONの文字数がどれだけ減ったかを確認できます。トークン数・料金・応答品質や、クライアントが結果を受理したかを示す統計ではありません。

```bash
python3 ~/.claude/hooks/compact-tool-output.py stats
```

<a id="headroom-proxy"></a>

## Headroomによる応答量の調整

`install.sh`では、Headroomを導入し、Claude Code・Codexの通信をローカルプロキシへ通す設定を行います。応答の長さを調整する構成になっており、macOSではlaunchdがログイン時の起動と異常終了時の再起動を担います。

ツール出力の圧縮は、原文に戻せる畳み込みだけに絞っています（`HEADROOM_LOSSLESS=1`）。会話をまたいだ重複の置き換えも止めています（`HEADROOM_DEDUPE=0`）。既定の設定では、ツール出力の語や行が落ちたり、`<<ccr:…>>`や`[↑NL same as msg M]`の印に置き換わったりして、モデルが原文を読めないことがありました。経緯は[#304](https://github.com/WatanabeToshimitsu/dotfiles/issues/304)にあります。

会話の10%は調整をかけず、削減効果を測るための比較対象になります。`headroom output-savings`の`MEASURED`は比較対象を使った実測、`ESTIMATED`は合成した基準値による推定です。

以下のコマンドで、プロキシの状態と出力の削減量を調べることができます。

```bash
headroom install status
headroom doctor
headroom output-savings
```

Claudeの履歴がたまったら、以下のコマンドで好みの応答の長さを学習し直せます。

```bash
headroom learn --verbosity --apply --all
```

<a id="claude-bash-sandbox"></a>

## ClaudeのBash sandbox

信頼できるリポジトリでは、通常の`claude`を使います。信頼できるのは、`origin`が自分のアカウントか勤務先のorganizationの下にあり、自分か同僚が書いたコードのものです。第三者のプロジェクトのcloneは、読むだけでも信頼しません。そうしたリポジトリでは、Claude Codeの`/sandbox`でsandboxを有効にしてから作業します。

<a id="claude-auto-memory"></a>

## Auto Memoryと共通ルールへの反映

記憶の保存にはClaude Code標準のAuto Memoryを使っており、同じリポジトリのworktree間で共有されます。

このリポジトリ独自の仕組みは、学びを共通ルールに反映したかどうかの管理です。エージェントはfeedback形式の記憶に`metadata.promoted`を記録し、`CLAUDE.md`・ルール・スキル・テスト・hookへの反映先、または反映しない判断を残します。この値は、記憶ファイル先頭のfrontmatterに`type`と並べて書きます。本文に書いても読まれません。doctorはこの情報から、反映待ちの記憶と、反映先のパスが消えた記憶を報告します。記憶のディレクトリがない端末では、対象外と表示するだけで、警告は出しません。

今後も守ってほしい好みや方針は、エージェントに伝えてください。反映先の記録方法は、エージェント向けの[`claude-maintenance.md`](../claude/skills/delivery-workflow/references/claude-maintenance.md#claude-auto-memory)にあります。

記憶の仕組みを変える前には、`~/.claude/projects/<リポジトリ>/memory/`をバックアップしてください。`~/.claude/worktree-memory-archive/`は以前の仕組みの記憶を退避したもので、復旧のときだけ使います。自動では読み込みません。以前のworktreeに残る`memory`のシンボリックリンクも、今は使われていません。消すのは、リンク先がバックアップされていることを確かめてからにしてください。

<a id="typescript-lsp"></a>

## TypeScriptの言語サーバー

Claude Codeの`typescript-lsp`プラグインは、ユーザー設定で無効にしています。有効なセッションでは、TypeScriptやJavaScriptのファイルを最初に編集したときにtsserverが起動します。数時間放置したセッションでも残っており、観測時には1プロセスで約3.2GBを使っていました。

定義へのジャンプや編集後の型エラー表示が必要なリポジトリでは、そのリポジトリで以下のコマンドを実行してください。gitで管理されない`.claude/settings.local.json`に書き込まれ、そのリポジトリだけで有効になります。

```bash
claude plugin enable typescript-lsp@claude-plugins-official --scope local
```

無効に戻すときは、`enable`を`disable`に替えて実行します。

<a id="loop-contracts"></a>

## 定期実行をエージェントに依頼する

定期実行を頼むときは、任せたい作業、触れてよい範囲、時間・回数の上限、判断に迷ったら確認してほしい点を伝えてください。実行方法や検証コマンドはエージェントが調べ、承認用の実行案にまとめます。

実行案は「Loop契約」と呼びます。内容を確認して承認すると、その範囲で定期実行を設定できます。契約が未承認の間は、リポジトリの変更を許可しない構成です。具体的な準備・実行手順は、エージェント向けの[`delivery-workflow`](../claude/skills/delivery-workflow/SKILL.md#scheduled-repository-work)にまとめています。
