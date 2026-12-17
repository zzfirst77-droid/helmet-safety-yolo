"""检测应用配置。"""
from django.apps import AppConfig


class DetectorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "detector"
    verbose_name = "安全帽检测"
