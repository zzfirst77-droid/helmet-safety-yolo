"""上传和告警记录路由。"""
from django.urls import path
from . import views

urlpatterns = [path("", views.index, name="index"), path("api/events/", views.events_api, name="events_api")]
