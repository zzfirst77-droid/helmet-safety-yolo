"""YOLO 推理服务：懒加载模型、执行检测并绘制结果。"""
import os
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from PIL import Image, ImageDraw, ImageOps

_model = None
_model_path = None


def _load_model():
    """首次请求时加载权重；服务启动不因缺权重失败。"""
    global _model, _model_path
    path = Path(os.getenv("YOLO_WEIGHTS", str(settings.BASE_DIR / "weights" / "helmet_p2.onnx")))
    if not path.is_file():
        raise ImproperlyConfigured(f"未找到模型权重：{path}。请先运行 download_weights.py 获取演示模型。")
    if _model is None or _model_path != path:
        if path.suffix.lower() == ".onnx":
            try:
                import onnxruntime as ort
            except ImportError as exc:
                raise ImproperlyConfigured("未安装 onnxruntime，请按 requirements.txt 安装依赖。") from exc
            # 关闭外部图优化线程堆栈，仅执行已校验的本地 ONNX 图。
            _model = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        else:
            try:
                from ultralytics import YOLO
            except ImportError as exc:
                raise ImproperlyConfigured("未安装 ultralytics，请按 requirements.txt 安装依赖。") from exc
            _model = YOLO(str(path))
        _model_path = path
    return _model


def _category(label):
    """将模型类别名称映射为 helmet / no_helmet / person。"""
    text = str(label).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "helmet": "helmet", "hardhat": "helmet", "hard_hat": "helmet", "with_helmet": "helmet",
        "no_helmet": "no_helmet", "without_helmet": "no_helmet", "nohardhat": "no_helmet",
        "no_hardhat": "no_helmet", "head": "no_helmet", "person": "person",
        "bare_head": "no_helmet", "no_hat": "no_helmet",
    }
    return aliases.get(text, "other")


def _round_even(value):
    """按 Python/JavaScript 的 ties-to-even 规则取整，匹配模型预处理。"""
    return int(round(value))


def _onnx_predict(model, image_path, confidence, iou):
    """使用发布方的 640 方形 letterbox 规则解析头部检测 ONNX 输出。"""
    try:
        import numpy as np
    except ImportError as exc:
        raise ImproperlyConfigured("未安装 numpy，请按 requirements.txt 安装依赖。") from exc

    with Image.open(image_path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB").copy()
    width, height = image.size
    if width * height > 24_000_000 or max(width, height) > 16_384:
        raise ValueError("图片尺寸过大，请先缩小后重新上传。")
    size = 640
    scale = min(size / width, size / height)
    resized_width = _round_even(width * scale)
    resized_height = _round_even(height * scale)
    if resized_width < 1 or resized_height < 1:
        raise ValueError("图片过于狭长，请裁剪后重新上传。")
    left = _round_even((size - resized_width) / 2 - 0.1)
    top = _round_even((size - resized_height) / 2 - 0.1)
    resized = image.resize((resized_width, resized_height), Image.Resampling.BILINEAR)
    padded = Image.new("RGB", (size, size), (114, 114, 114))
    padded.paste(resized, (left, top))
    tensor = np.asarray(padded, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
    input_name = model.get_inputs()[0].name
    output = model.run(None, {input_name: tensor})[0]
    if output.shape != (1, 6, 34000):
        raise RuntimeError("安全帽模型输出格式不匹配，请确认使用项目附带的 ONNX 权重。")
    values = output[0]
    count = values.shape[1]
    candidates = []
    for anchor in range(count):
        helmet_score = float(values[4, anchor])
        bare_head_score = float(values[5, anchor])
        class_id = 1 if bare_head_score > helmet_score else 0
        score = max(helmet_score, bare_head_score)
        if score <= confidence:
            continue
        cx, cy, box_width, box_height = (float(v) for v in values[:4, anchor])
        if box_width <= 0 or box_height <= 0:
            continue
        candidates.append((anchor, class_id, score,
                           [cx - box_width / 2, cy - box_height / 2,
                            cx + box_width / 2, cy + box_height / 2]))

    def box_iou(first, second):
        """计算两个左上右下格式框的交并比。"""
        x1, y1 = max(first[0], second[0]), max(first[1], second[1])
        x2, y2 = min(first[2], second[2]), min(first[3], second[3])
        intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        area_a = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
        area_b = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
        union = area_a + area_b - intersection
        return intersection / union if union > 0 else 0.0

    # 按分数排序后执行按类别 NMS，最高保留 300 个头部框。
    kept = []
    for candidate in sorted(candidates, key=lambda row: (-row[2], row[0]))[:30000]:
        if any(prior[1] == candidate[1] and box_iou(prior[3], candidate[3]) > iou for prior in kept):
            continue
        kept.append(candidate)
        if len(kept) >= 300:
            break

    boxes = []
    for _, class_id, score, coords in kept:
        x1, y1, x2, y2 = coords
        restored = [
            max(0, min(width, int(round((x1 - left) / scale)))),
            max(0, min(height, int(round((y1 - top) / scale)))),
            max(0, min(width, int(round((x2 - left) / scale)))),
            max(0, min(height, int(round((y2 - top) / scale)))),
        ]
        if restored[2] > restored[0] and restored[3] > restored[1]:
            category = "no_helmet" if class_id == 1 else "helmet"
            # 使用 ASCII 标注避免 Pillow 默认位图字体无法绘制中文字符。
            label = "NO HELMET" if class_id == 1 else "HELMET"
            boxes.append((restored, f"{label} {score:.2f}", category))
    return image, boxes


def detect(image_path, output_path, confidence=0.25, iou=0.7):
    """运行 ONNX 或 YOLO 检测并返回佩戴状态计数。"""
    model = _load_model()
    boxes = []
    unsafe = safe = persons = 0
    if _model_path.suffix.lower() == ".onnx":
        canvas, boxes = _onnx_predict(model, image_path, confidence, iou)
        for _, _, category in boxes:
            if category == "no_helmet":
                unsafe += 1
            else:
                safe += 1
    else:
        results = model.predict(source=str(image_path), conf=confidence, iou=iou, verbose=False)
        result = results[0]
        names = result.names
        for box in result.boxes:
            class_id = int(box.cls[0].item())
            score = float(box.conf[0].item())
            label = names[class_id] if isinstance(names, (dict, list)) else str(class_id)
            category = _category(label)
            if category == "no_helmet":
                unsafe += 1
            elif category == "helmet":
                safe += 1
            elif category == "person":
                persons += 1
            coords = [int(v) for v in box.xyxy[0].tolist()]
            boxes.append((coords, f"{label} {score:.2f}", category))
    # 结果由 Pillow 绘制，避免将用户文件名传入 shell 或不受控路径。
    if _model_path.suffix.lower() != ".onnx":
        with Image.open(image_path) as source:
            canvas = ImageOps.exif_transpose(source).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    colors = {"no_helmet": (220, 38, 38), "helmet": (22, 163, 74), "person": (37, 99, 235), "other": (245, 158, 11)}
    for coords, label, category in boxes:
        draw.rectangle(coords, outline=colors[category], width=max(2, canvas.width // 400))
        x1, y1, _, _ = coords
        draw.text((x1, max(0, y1 - 20)), label, fill=colors[category])
    canvas.save(output_path, format="JPEG", quality=90)
    return {"unsafe_count": unsafe, "safe_count": safe, "head_count": unsafe + safe,
            "person_count": persons, "alert_triggered": unsafe > 0}
