# 矿山安全帽隐患检测

基于 Django + ONNX Runtime 的图片上传检测示例。项目使用一个公开的 YOLOv8n-P2 安全帽演示模型：`hat` 表示戴帽头部，`person` 表示未戴帽头部（不是整个人体）。检出未戴帽头部后生成红框标注结果并记录告警事件。该模型可供本地学习和演示，不代表已适配矿井场景或达到矿山安全要求。

## 文件结构

- `manage.py`：Django 命令入口。
- `helmet_safety/settings.py`：项目配置、上传限制和 SQLite 开发数据库设置。
- `helmet_safety/urls.py`、`wsgi.py`：路由和服务入口。
- `detector/forms.py`：图片格式、大小校验。
- `detector/services.py`：ONNX / YOLO 权重加载、推理、类别映射和结果绘制。
- `detector/views.py`：上传处理、告警事件记录、事件 JSON 接口。
- `detector/models.py`、`admin.py`：检测事件数据模型和管理界面。
- `templates/detector/index.html`、`static/detector/style.css`：中文上传页面和结果展示。
- `dataset/data.yaml`：YOLO 数据集配置示例，类别 ID 依次为 person、helmet、no_helmet。
- `download_weights.py`：从公开模型发布页下载权重，并核验大小和 SHA-256。
- `start_web.py`：一键初始化数据库、启动 Django 服务并自动打开浏览器。

## Windows 安装与启动

在 PowerShell 中进入项目目录，使用 Python 3.10 或更高版本（建议 3.11 x64）：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

先安装 PyTorch。CPU 示例：

```powershell
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

如需 NVIDIA GPU，请按 PyTorch 官方安装选择器提供的命令安装与本机 CUDA 驱动匹配的版本，再继续安装项目依赖：

```powershell
python -m pip install -r requirements.txt
python manage.py makemigrations detector
python manage.py migrate
python download_weights.py
python manage.py runserver 127.0.0.1:8000
```

如果你使用的 pip 镜像提示找不到 `onnxruntime`，先从可用镜像单独安装该包，再安装项目依赖：

```powershell
python -m pip install --index-url https://pypi.tuna.tsinghua.edu.cn/simple onnxruntime==1.23.2
python -m pip install -r requirements.txt
```

浏览器打开 `http://127.0.0.1:8000/` 上传图片。上传大小上限 10 MB。首次运行 `download_weights.py` 会从公开发布页下载 12 MB 左右的 ONNX 权重并校验 SHA-256；如果权重已由本项目工作区提供且校验通过，则会直接使用。事件记录保存在项目目录的 `db.sqlite3`，检测输出位于 `media/results/`。告警查询接口为 `GET /api/events/`。

## 一键打开网页

无需手动分别执行数据库迁移和 `runserver`，在 PowerShell 运行：

```powershell
.\.venv\Scripts\python.exe .\start_web.py
```

脚本会自动迁移数据库、等待本地服务就绪，再打开 `http://127.0.0.1:8000/`。若需使用其他端口，可运行 `.\.venv\Scripts\python.exe .\start_web.py --port 8080`。按 Ctrl+C 停止服务。

## 预训练模型来源和限制

- 来源： [YOLOv8 SHWD 模型项目](https://github.com/CJ2323232/yolov8-learning) 发布的 [ONNX 模型卡与权重](https://huggingface.co/spaces/CJ2323232/helmet-detection-browser)。下载器固定校验 SHA-256：`7122cb4675126e230b7b0322bca2ef5eceb34382c3fe9ac914d0fb8a5ac92d91`。
- 类别：0=`hat`（戴安全帽的头部），1=`person`（裸头/未戴帽头部）。因此网页统计的是头部框，不是全身人员数。
- 训练数据 SHWD 来源包括网络图片及 SCUT-HEAD 派生样本。模型发布者将用途界定为学术研究和学习演示，并指出数据与衍生模型的商用权利链未完全核实。请勿将其作为矿山生产告警或商业部署的合规依据。
- 模型报告的历史实验指标不是本项目独立复测结果，也不能说明模型在矿井光照、粉尘、遮挡、摄像机角度等条件下的准确率。
- 生产矿山使用前，需要取得适用数据和模型授权，采集并标注矿山现场数据，独立训练/验证，评估漏报和误报，并由现场人员验收。

## 准备和训练安全帽模型

1. 准备有使用权的矿山/安全帽图片数据，并框选 `person`、`helmet`、`no_helmet` 目标。将图像按 `dataset/images/{train,val,test}/` 放置，YOLO 标签按 `dataset/labels/{train,val,test}/` 放置；每张图对应一个同名 `.txt`，每行格式为 `class_id x_center y_center width height`，坐标归一化至 0–1。
2. 检查 `dataset/data.yaml` 中类别 ID 与标注完全一致。若数据集只有“戴帽/未戴帽”，应用也能按自有两类训练，但需删去 person 类并确保名称匹配。
3. 执行训练（先激活虚拟环境）：

```powershell
yolo detect train model=yolov8s.pt data=dataset/data.yaml imgsz=640 epochs=100 batch=8 patience=20 device=cpu project=runs name=helmet
```

GPU 可将 `device=cpu` 改为 `device=0`。训练结束后将 `runs/detect/helmet/weights/best.pt` 复制到 `weights/best.pt`。
4. 重启 Django 服务，上传测试图片。也可设置自定义权重路径：

```powershell
$env:YOLO_WEIGHTS = "D:\models\helmet_best.pt"
python manage.py runserver 127.0.0.1:8000
```

类别映射识别 `helmet`、`hardhat`、`with_helmet` 为戴帽；`no_helmet`、`no_hardhat`、`without_helmet`、`head` 为未戴帽；`person` 为人物。其他类别仍绘制框，但不会计入这三种计数。检测置信度默认 0.35，IoU 默认 0.5，可在 `detector/services.py` 中调整并使用验证集评估。

## 数据库说明

本项目使用 Django ORM，默认 SQLite，便于 Windows 上零配置启动和图片验收。Djongo 依赖链落后且与当前受支持的 Django 版本存在兼容性限制，因此没有将其放入必装依赖，避免安装后无法启动或引入陈旧依赖。需要 MongoDB 时建议使用兼容的 Django MongoDB 后端并在部署环境单独验证迁移和事务行为。

## 安全与使用限制

- 默认仅监听本机地址并开启本地开发模式；生产部署需设置随机 `DJANGO_SECRET_KEY`、`DJANGO_ALLOWED_HOSTS`，设置 `DJANGO_DEBUG=0`，并通过 HTTPS 反向代理运行。
- 上传图像校验类型和大小，随机化存储名称，不接受用户路径；CSRF 保护保持开启。
- 图片检测是辅助筛查，不是安全合规判定。需用真实现场数据评估漏检、误检及遮挡/光照情况，配置人工复核和现场告警链路后再投入生产。
- 参考图片中的 mAP 数值是目标示例，本项目未在矿山现场数据上复测，不得据此宣称达到该指标。
