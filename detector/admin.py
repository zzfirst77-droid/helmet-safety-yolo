"""检测事件管理界面。"""
from django.contrib import admin
from .models import DetectionEvent


@admin.register(DetectionEvent)
class DetectionEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "unsafe_count", "safe_count", "alert_triggered")
    list_filter = ("alert_triggered", "created_at")
    readonly_fields = ("created_at", "image_name", "unsafe_count", "safe_count", "alert_triggered")
