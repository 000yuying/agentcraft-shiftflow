"""以互動方式建立本機帳號，不提供預設帳密。"""
import argparse
from getpass import getpass
import os
import sqlite3
import sys
from .auth import create_user

DEMO_ACCOUNTS = (('manager@test.com', 'manager'), ('viewer@test.com', 'viewer'))
DEMO_PASSWORD_ENV = 'SHIFTFLOW_DEMO_PASSWORD'


def seed_demo():
    """建立示範管理者與檢視者；密碼由環境變數或互動輸入提供，不寫入程式。"""
    password = os.environ.get(DEMO_PASSWORD_ENV)
    if not password:
        password = getpass('示範帳號共用密碼（至少 12 字元）：')
        if password != getpass('再次輸入密碼：'):
            raise ValueError('兩次密碼不一致。')
    for username, role in DEMO_ACCOUNTS:
        try:
            create_user(username, role, password)
            print(f'已建立 {username}（{role}）。')
        except ValueError as error:
            if str(error) != '帳號已存在。':
                raise
            print(f'略過 {username}：帳號已存在。')


def main():
    parser = argparse.ArgumentParser(description='建立 ShiftFlow 本機帳號')
    parser.add_argument('--password-stdin', action='store_true', help='由標準輸入讀取兩行密碼（第二行確認）')
    parser.add_argument('--demo-reset', action='store_true', help='示範站重置（非互動）：需 SHIFTFLOW_DEMO_MODE=true 與合格的 SHIFTFLOW_DEMO_PASSWORD')
    parser.add_argument('--seed-demo', action='store_true', help=f'建立示範 manager／viewer 帳號，密碼取自 {DEMO_PASSWORD_ENV} 或互動輸入')
    args = parser.parse_args()
    try:
        if args.demo_reset:
            from .demo import reset
            print(reset())
            return 0
        if args.seed_demo:
            seed_demo()
            return 0
        username = input('帳號（email 或使用者名稱）：')
        role = input('角色（manager 排班管理者／viewer 檢視者）：').strip()
        if args.password_stdin:
            password = sys.stdin.readline().rstrip('\r\n')
            confirmation = sys.stdin.readline().rstrip('\r\n')
        else:
            password = getpass('密碼（至少 12 字元）：')
            confirmation = getpass('再次輸入密碼：')
        if password != confirmation:
            raise ValueError('兩次密碼不一致。')
        create_user(username, role, password)
    except (ValueError, EOFError, sqlite3.Error) as error:
        print(str(error), file=sys.stderr)
        return 1
    print('帳號已建立。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
