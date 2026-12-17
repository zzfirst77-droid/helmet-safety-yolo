"""网页上传、推理结果和告警事件接口。"""
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import ImageUploadForm
from .models import DetectionEvent
from .services import detect


@require_http_methods(["GET", "POST"])
def index(request):
    """显示上传页，并处理图片检测。"""
    context = {"form": ImageUploadForm(), "result": None}
    if request.method == "GET":
        return render(request, "detector/index.html", context)
    form = ImageUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        context["form"] = form
        return render(request, "detector/index.html", context, status=400)
    incoming = form.cleaned_data["image"]
    token = uuid.uuid4().hex
    source_path = Path(settings.MEDIA_ROOT) / "uploads" / f"{token}{Path(incoming.name).suffix.lower()}"
    output_path = Path(settings.MEDIA_ROOT) / "results" / f"{token}.jpg"
    source_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with source_path.open("wb") as target:
            for chunk in incoming.chunks():
                target.write(chunk)
        result = detect(source_path, output_path)
        event = DetectionEvent.objects.create(
            image_name=output_path.relative_to(settings.MEDIA_ROOT).as_posix(),
            unsafe_count=result["unsafe_count"], safe_count=result["safe_count"],
            alert_triggered=result["alert_triggered"],
        )
        context.update({"result": result, "result_url": settings.MEDIA_URL + event.image_name,
                        "event_time": event.created_at})
    except (ImproperlyConfigured, RuntimeError, ValueError, OSError) as exc:
        # 服务端仅向页面返回可操作的错误文字，不泄漏堆栈或本机路径。
        context["error"] = str(exc) if isinstance(exc, ImproperlyConfigured) else "图片无法完成检测，请确认图片有效并检查服务日志。"
        context["form"] = form
        return render(request, "detector/index.html", context, status=503 if isinstance(exc, ImproperlyConfigured) else 422)
    finally:
        source_path.unlink(missing_ok=True)
    return render(request, "detector/index.html", context)


@require_GET
def events_api(request):
    """提供最近 20 条告警记录的只读 JSON 接口。"""
    items = DetectionEvent.objects.filter(alert_triggered=True).order_by("-created_at")[:20]
    return JsonResponse({"events": [{"created_at": item.created_at.isoformat(),
                                     "unsafe_count": item.unsafe_count} for item in items]})
