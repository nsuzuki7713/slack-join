#!/usr/bin/env python3
"""Slack自動チャンネル参加スクリプト

2025年12月1日(JST)以降にメッセージ投稿があったパブリックチャンネルに自動参加する。
"""

import argparse
import os
import time
from datetime import datetime, timezone, timedelta

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

JST = timezone(timedelta(hours=9))
CUTOFF = datetime(2025, 12, 1, 0, 0, 0, tzinfo=JST)
CUTOFF_TS = str(CUTOFF.timestamp())

# レートリミット対策の待機時間（秒）
SLEEP_LIST = 0.3       # conversations.list (Tier 2: ~20req/min)
SLEEP_HISTORY = 0.2    # conversations.history (Tier 3: ~50req/min)
SLEEP_JOIN = 0.5       # conversations.join (Tier 3: ~50req/min)

# 除外するメッセージsubtype（システムメッセージ）
EXCLUDED_SUBTYPES = {
    "channel_join", "channel_leave", "channel_topic", "channel_purpose",
    "channel_name", "channel_archive", "channel_unarchive",
    "group_join", "group_leave", "group_topic", "group_purpose",
    "group_name", "group_archive", "group_unarchive",
    "bot_message", "bot_add", "bot_remove",
    "pinned_item", "unpinned_item",
}


def has_user_message(messages):
    """ユーザーの実投稿が含まれているか判定する。"""
    for msg in messages:
        subtype = msg.get("subtype")
        if subtype is None or subtype not in EXCLUDED_SUBTYPES:
            return True, msg
    return False, None


def main():
    parser = argparse.ArgumentParser(description="Slack自動チャンネル参加スクリプト")
    parser.add_argument("--limit", type=int, default=0, help="処理するチャンネル数の上限（0=無制限）")
    parser.add_argument("--dry-run", action="store_true", help="参加せずに対象チャンネルを表示するだけ")
    args = parser.parse_args()

    token = os.environ.get("SLACK_USER_TOKEN")
    if not token:
        print("エラー: 環境変数 SLACK_USER_TOKEN が設定されていません。")
        return

    client = WebClient(token=token)

    # 全パブリックチャンネルを取得
    print("=== パブリックチャンネル一覧を取得中 ===")
    channels = []
    cursor = None
    while True:
        try:
            resp = client.conversations_list(
                types="public_channel",
                exclude_archived=True,
                limit=200,
                cursor=cursor or "",
            )
            channels.extend(resp["channels"])
            cursor = resp.get("response_metadata", {}).get("next_cursor")
            if not cursor:
                break
            time.sleep(SLEEP_LIST)
        except SlackApiError as e:
            print(f"conversations.list エラー: {e.response['error']}")
            break

    if args.limit:
        channels = channels[:args.limit]
        print(f"取得チャンネル数: {len(channels)}（--limit {args.limit} 適用）")
    else:
        print(f"取得チャンネル数: {len(channels)}")

    if args.dry_run:
        print("（ドライランモード: 参加は実行しません）")

    joined_count = 0
    skipped_member = 0
    skipped_inactive = 0
    error_count = 0

    for i, ch in enumerate(channels, 1):
        name = ch["name"]
        ch_id = ch["id"]
        is_member = ch.get("is_member", False)

        if is_member:
            print(f"  [{i}/{len(channels)}] #{name} - 既に参加済み")
            skipped_member += 1
            continue

        # カットオフ以降のメッセージを取得してアクティビティ判定
        try:
            hist = client.conversations_history(
                channel=ch_id,
                oldest=CUTOFF_TS,
                limit=20,
            )
        except SlackApiError as e:
            err = e.response["error"]
            if err == "not_in_channel":
                pass
            else:
                print(f"  [{i}/{len(channels)}] #{name} - history取得エラー: {err}")
                error_count += 1
                time.sleep(SLEEP_HISTORY)
                continue

            if args.dry_run:
                print(f"  [{i}/{len(channels)}] #{name} - 未参加（history取得不可、要参加して確認）")
                time.sleep(SLEEP_HISTORY)
                continue

            # not_in_channel の場合: 一旦参加してhistoryを確認
            try:
                client.conversations_join(channel=ch_id)
                time.sleep(SLEEP_JOIN)
                hist = client.conversations_history(channel=ch_id, oldest=CUTOFF_TS, limit=20)
            except SlackApiError as e2:
                print(f"  [{i}/{len(channels)}] #{name} - 参加/history取得エラー: {e2.response['error']}")
                error_count += 1
                time.sleep(SLEEP_HISTORY)
                continue

            found, _ = has_user_message(hist.get("messages", []))
            if not found:
                try:
                    client.conversations_leave(channel=ch_id)
                except SlackApiError:
                    pass
                print(f"  [{i}/{len(channels)}] #{name} - ユーザー投稿なしのため参加後に退出")
                skipped_inactive += 1
                time.sleep(SLEEP_HISTORY)
                continue

            print(f"  [{i}/{len(channels)}] #{name} - 参加成功（history取得のため参加）")
            joined_count += 1
            time.sleep(SLEEP_HISTORY)
            continue

        found, _ = has_user_message(hist.get("messages", []))
        if not found:
            print(f"  [{i}/{len(channels)}] #{name} - ユーザー投稿なし、スキップ")
            skipped_inactive += 1
            time.sleep(SLEEP_HISTORY)
            continue

        # 参加実行
        if args.dry_run:
            print(f"  [{i}/{len(channels)}] #{name} - 参加対象（ドライラン）")
            joined_count += 1
        else:
            try:
                client.conversations_join(channel=ch_id)
                print(f"  [{i}/{len(channels)}] #{name} - 参加成功")
                joined_count += 1
            except SlackApiError as e:
                print(f"  [{i}/{len(channels)}] #{name} - 参加エラー: {e.response['error']}")
                error_count += 1

        time.sleep(SLEEP_JOIN)

    print("\n=== サマリー ===")
    print(f"処理チャンネル数: {len(channels)}")
    print(f"新規参加: {joined_count}")
    print(f"既に参加済み: {skipped_member}")
    print(f"非アクティブ（スキップ）: {skipped_inactive}")
    print(f"エラー: {error_count}")


if __name__ == "__main__":
    main()
