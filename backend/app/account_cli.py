"""以互動方式建立本機帳號，不提供預設帳密。"""
import argparse
from getpass import getpass
import sys
from .auth import create_user


def main():
    parser = argparse.ArgumentParser(description='建立 ShiftFlow 本機帳號')
    parser.add_argument('--password-stdin', action='store_true', help='由標準輸入讀取兩行密碼（第二行確認）')
    args = parser.parse_args()
    try:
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
    except (ValueError, EOFError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print('帳號已建立。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
