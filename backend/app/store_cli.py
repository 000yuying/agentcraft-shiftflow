"""維運者授予總部權限與指定班表所屬門市；不提供網頁或 API 授權入口。"""
import argparse
import sqlite3
import sys
from . import stores
from .auth import database


def main(argv=None):
    parser = argparse.ArgumentParser(description='管理 ShiftFlow 多店總覽設定')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('grant-hq', help='授予總部多店查看權限').add_argument('username')
    commands.add_parser('revoke-hq', help='收回總部權限').add_argument('username')
    target = commands.add_parser('schedule-store', help='指定現行班表所屬門市').add_mutually_exclusive_group(required=True)
    target.add_argument('name', nargs='?')
    target.add_argument('--clear', action='store_true', help='取消指定')
    args = parser.parse_args(argv)
    try:
        with database() as db:
            db.execute('BEGIN IMMEDIATE')
            if args.command == 'grant-hq':
                stores.grant_hq(db, args.username)
            elif args.command == 'revoke-hq':
                stores.revoke_hq(db, args.username)
            else:
                stores.set_schedule_store(db, None if args.clear else args.name)
    except (ValueError, sqlite3.Error) as error:
        print(str(error), file=sys.stderr)
        return 1
    print('設定已更新。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
