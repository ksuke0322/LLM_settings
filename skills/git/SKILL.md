---
name: git-workflow-safety
description: 1 タスク = 1 PR の実行単位と、Git 操作（ブランチ作成、コミット、push、PR 作成）を行うときに必ず適用するルール集。main 直push禁止、force push 禁止（例外は単独PRブランチでの --force-with-lease のみ）、Conventional Commits、1コミット=1意図、PR の Why/What/How/Risk 記載、secrets・生成物・巨大バイナリのコミット禁止を強制する。
---

# git 操作ルール

## 1 タスク = 1 PR

- 1 タスク = 1 PR を原則とし、複数タスクをまとめて実行しない
- 各タスクは専用の worktree（とブランチ）を作ってから作業を始める
- コード変更は `skills/workflow/SKILL.md` の開発ワークフロー（TDD）に従う
- `specs/flow` 固有の task lifecycle は `task-flow-non-speckit` を正本とする

## ブランチの作成

- ベースブランチを最新化してから切る（例: git fetch → origin/main から作成）
  - ベースは通常 main。他のブランチに依存する場合はそのブランチをベースにし、同様に最新化する
- 作成前に現状の差分を確認し（git status, git diff）、不要な変更が含まれていないことを確かめる
  - 変更がある場合は、一時コミットするか、タグ付きの stash にしてから切る

## 命名規則

- ブランチ名と worktree 名の命名は `branch-worktree-naming` skill に従う
  - source of truth は `branch-worktree-naming` とし、この skill では命名規則を重複定義しない

## worktree作業の終了時

- 同一タスクのPRについて事前の明示的なマージ承認があり、差分レビューと指定されたローカル検証が完了し、そのPRがマージ可能であれば、追加確認をせずPR経由でマージする
- 差分レビューまたは指定されたローカル検証が未完了、あるいはPRがマージ可能でない場合は、マージを止め、未完了・阻害の理由を報告する
- 同一タスクのPRについて事前の明示的なマージ承認がない場合は、変更・検証・作業結果の整理が完了した後、ユーザーへ `mainへマージして、mainを更新しますか？ (y/n)` と確認する。明示的な `y` を受け取るまでmainへのマージや更新を行わない
- `y` の場合は、main直pushを行わず、PR経由で作業ブランチをmainへ取り込み、取り込み結果を確認する。`n` の場合はmainへのマージや更新を行わず、作業ブランチとworktreeを保持したまま状態を報告する
- PRのmainへのマージ完了、作業内容の保全、worktreeがcleanであることを確認したら、branchを保持したまま通常の作業worktreeを必ず削除する。追加承認は不要
- 未マージ・マージ未確認・dirty・未コミット差分あり・状態不明の場合はworktree削除を止め、作業内容を保全して状態と理由を報告する。`--force`による削除は個別承認を得る

## push

- mainブランチへの直push禁止
  - すべての変更は作業ブランチを切り、PR 経由でマージする
- ただし `/Users/sawairikeisuke/Documents/stock-analysis` の運用だけは例外とする
  - ユーザーが明示的に許可した場合に限り、`main` 直pushを許可する
  - この例外は `stock-analysis` 配下の state / script / output 更新に限定し、他 repo へ広げない
- `git push --force` は禁止
- 例外として、自分だけが使用している PR ブランチに限り
  `git push --force-with-lease` のみ許可する

## コミット

- Conventional Commits（例: `feat:`, `fix:`, `chore:`）を採用
- Conventional Commits 詳細:
  - 破壊的変更は `feat!:` もしくはフッターに `BREAKING CHANGE:` を記載
  - コミットメッセージは英語で簡潔に（動詞の原形で開始）
- **1コミット = 1意図（1論点）** を基本とする
- コミットメッセージは作業内容を鑑みて適切なメッセージを記載する

## PR

- PR のタイトルや説明は日本語で記載する
- PR の説明は `--body-file方式` を用いて作成するため説明内容をファイルに記載する
- PR のタイトルや下記の内容は作業の内容を鑑みて適切な内容を記載する
- PR には以下を必ず含める：
  - Why: なぜこの変更が必要か
  - What: 何を変更したか
  - How: どのように動作確認したか
  - Risk: 影響範囲・注意点
- PR 作成時は以下のサンプルコマンドを参考に必要な情報を記載してください。

```bash
  gh pr create \
    --title "feat:" \
    --body-file /tmp/pr-body.md \
    --base <base-branch> \
    --head <new-branch>
```

## 秘密情報・生成物の取り扱い

- `.env`、API Key、Token、認証情報は **絶対にコミットしない**
- 生成物（`dist/`, `build/` など）は原則コミットしない
- 巨大ファイル・バイナリは原則コミットしない（必要な場合は別途方針を定める）
