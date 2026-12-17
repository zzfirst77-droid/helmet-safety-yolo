"""Django 项目命令行入口。"""
import os
import sys


def main():
    """运行 Django 管理命令。"""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "helmet_safety.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
