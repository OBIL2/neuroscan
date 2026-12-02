from django.contrib import admin

from .models import Scan


@admin.register(Scan)
class ScanAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "prediction", "confidence", "status", "created_at")
    list_filter = ("prediction", "status")
