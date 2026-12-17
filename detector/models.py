"""保存上传检测事件的元数据。"""
from django.db import models


class DetectionEvent(models.Model):
    """一次图片检测记录；图片文件名采用随机 UUID，避免路径注入。"""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="检测时间")
    image_name = models.CharField(max_length=180, verbose_name="结果图片")
    unsafe_count = models.PositiveSmallIntegerField(default=0, verbose_name="未规范佩戴人数")
    safe_count = models.PositiveSmallIntegerField(default=0, verbose_name="规范佩戴人数")
    alert_triggered = models.BooleanField(default=False, verbose_name="是否触发告警")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "检测事件"
        verbose_name_plural = "检测事件"

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M:%S} 未规范佩戴 {self.unsafe_count} 人"
