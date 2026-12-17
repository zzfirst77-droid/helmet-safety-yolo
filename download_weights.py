"""下载并校验安全帽 ONNX 演示权重，不覆盖已有文件。"""
import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path


MODEL_URL = (
    "https://huggingface.co/spaces/CJ2323232/helmet-detection-browser/"
    "resolve/main/helmet_p2.onnx"
)
MODEL_SHA256 = "7122cb4675126e230b7b0322bca2ef5eceb34382c3fe9ac914d0fb8a5ac92d91"
MODEL_SIZE = 12_417_480
MODEL_PATH = Path(__file__).resolve().parent / "weights" / "helmet_p2.onnx"


def sha256_file(path):
    """以分块方式计算 SHA-256，避免将权重整体读入内存。"""
    digest = hashlib.sha256()
    with path.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    """下载、校验模型字节数和哈希，再原子安装到 weights 目录。"""
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists():
        if MODEL_PATH.stat().st_size == MODEL_SIZE and sha256_file(MODEL_PATH) == MODEL_SHA256:
            print(f"权重已存在且校验通过：{MODEL_PATH}")
            return
        raise SystemExit(f"目标文件已存在但校验不符，为避免覆盖已停止：{MODEL_PATH}")

    request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "HelmetSafetyDemo/1.0"})
    with tempfile.NamedTemporaryFile(
        mode="wb", prefix="helmet-", suffix=".onnx.tmp", dir=MODEL_PATH.parent, delete=False
    ) as temp_file:
        temp_path = Path(temp_file.name)
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > MODEL_SIZE:
                        raise ValueError("下载文件超过已知模型大小，已中止。")
                    temp_file.write(chunk)
            if total != MODEL_SIZE or sha256_file(temp_path) != MODEL_SHA256:
                raise ValueError("下载的权重大小或 SHA-256 不匹配，未安装。")
            # hard link 原子创建目标，若并发或其他文件已创建则不会覆盖它。
            os.link(temp_path, MODEL_PATH)
        finally:
            temp_path.unlink(missing_ok=True)
    print(f"权重下载并通过 SHA-256 校验：{MODEL_PATH}")


if __name__ == "__main__":
    main()
