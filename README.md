# Slack 自動チャンネル参加スクリプト

2025年12月1日(JST)以降に**ユーザーの実投稿**があったパブリックチャンネルを検出し、自分のアカウントで自動参加するPythonスクリプト。

チャンネル参加/退出通知やボット投稿などのシステムメッセージは除外し、実際のユーザー投稿があるチャンネルのみを対象とする。

## 前提条件

- Python 3.9+
- Slack ワークスペースの管理者権限、または Slack App を作成できる権限

## Slack App の準備

1. [api.slack.com/apps](https://api.slack.com/apps) で新しい Slack App を作成
2. **OAuth & Permissions** を開く
3. **User Token Scopes** に以下を追加：
   - `channels:read` — パブリックチャンネル一覧の取得
   - `channels:history` — チャンネルのメッセージ履歴の取得
   - `channels:write` — チャンネルへの参加
4. **Install to Workspace** でワークスペースにインストール
5. 表示される **User OAuth Token**（`xoxp-` で始まる）をコピー

## セットアップ

```bash
git clone https://github.com/yourname/slack-join.git
cd slack-join
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 使い方

```bash
source .venv/bin/activate
export SLACK_USER_TOKEN="xoxp-your-token-here"
python3 join_channels.py
```

### オプション

| オプション | 説明 |
|---|---|
| `--dry-run` | 実際には参加せず、対象チャンネルの一覧だけ表示する |
| `--limit N` | 処理するチャンネル数を N 件に制限する |

### 使用例

```bash
# まずドライランで確認
python3 join_channels.py --dry-run

# 5件だけ試す
python3 join_channels.py --limit 5

# 全チャンネルを対象に実行
python3 join_channels.py
```

## 出力例

```
=== パブリックチャンネル一覧を取得中 ===
取得チャンネル数: 120
  [1/120] #general - 既に参加済み
  [2/120] #random - 既に参加済み
  [3/120] #project-alpha - 参加成功
  [4/120] #old-channel - ユーザー投稿なし、スキップ
  ...

=== サマリー ===
処理チャンネル数: 120
新規参加: 15
既に参加済み: 80
非アクティブ（スキップ）: 23
エラー: 2
```

## 仕組み

1. `conversations.list` で全パブリックチャンネル（アーカイブ済みを除く）を取得
2. 既に参加済みのチャンネルはスキップ
3. `conversations.history` で 2025/12/1 (JST) 以降のメッセージを取得
4. システムメッセージ（join/leave通知、bot投稿、ピン留め等）を除外し、ユーザーの実投稿があるか判定
5. 条件を満たすチャンネルに `conversations.join` で参加

## 注意事項

- Slack API のレートリミットを考慮して各リクエスト間に待機時間を設けているため、チャンネル数が多い場合は時間がかかる
- トークンは環境変数で管理し、コードにハードコードしないこと
- `.env` ファイルを使う場合は `.gitignore` に含まれていることを確認すること
