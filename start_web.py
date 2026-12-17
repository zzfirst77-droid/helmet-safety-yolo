"""启动 Django 安全帽检测网站，并在服务就绪后打开默认浏览器。"""
import argparse
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


# 项目根目录固定为本文件所在目录，允许从其他工作目录启动。
PROJECT_DIR = Path(__file__).resolve().parent
MANAGE_FILE = PROJECT_DIR / "manage.py"


def parse_args():
    """读取监听地址和浏览器启动选项。"""
    parser = argparse.ArgumentParser(description="启动矿山安全帽检测网页并打开浏览器。")
    parser.add_argument("--host", default="127.0.0.1", help="本地监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=8000, help="网页端口，默认 8000")
    parser.add_argument("--no-browser", action="store_true", help="启动服务但不自动打开浏览器")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("端口号必须在 1 到 65535 之间。")
    return args


def wait_until_ready(process, url, timeout=30):
    """轮询本地网页，服务响应后返回；进程异常退出或超时则失败。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if 200 <= response.status < 500:
                    return True
        except urllib.error.HTTPError as exc:
            # 收到 HTTP 错误码也说明 Web 服务已开始监听。
            if 200 <= exc.code < 500:
                return True
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(0.3)
    return False


def main():
    """迁移数据库、启动 Django runserver，并管理服务进程生命周期。"""
    args = parse_args()
    if not MANAGE_FILE.is_file():
        raise SystemExit(f"未找到 Django 项目入口：{MANAGE_FILE}")

    # 开发环境只允许本机访问，默认开启 Django 开发模式以提供静态资源和检测图片。
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "helmet_safety.settings")
    os.environ.setdefault("DJANGO_DEBUG", "1")

    try:
        import django
        from django.core.management import call_command
    except ImportError as exc:
        raise SystemExit(
            "当前 Python 环境没有安装 Django。请使用项目虚拟环境运行：\n"
            ".\\.venv\\Scripts\\python.exe start_web.py"
        ) from exc

    django.setup()
    print("正在初始化数据库…")
    call_command("migrate", interactive=False, verbosity=0)

    url = f"http://{args.host}:{args.port}/"
    command = [
        sys.executable,
        str(MANAGE_FILE),
        "runserver",
        f"{args.host}:{args.port}",
        "--noreload",
    ]
    print(f"正在启动检测网页：{url}")
    process = subprocess.Popen(command, cwd=PROJECT_DIR)

    try:
        if not wait_until_ready(process, url):
            return_code = process.poll()
            if return_code is None:
                raise SystemExit("等待网页启动超时，请检查端口占用或 Django 服务日志。")
            raise SystemExit(f"Django 服务启动失败，退出代码：{return_code}")

        print(f"网页已就绪：{url}")
        if not args.no_browser:
            webbrowser.open(url, new=2)
        print("按 Ctrl+C 停止网站服务。")
        process.wait()
    except KeyboardInterrupt:
        print("正在停止网站服务…")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
