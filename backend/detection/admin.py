from django.contrib import admin

from .models import Scan


@admin.register(Scan)
class ScanAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "patient_name", "prediction", "confidence", "status", "created_at")
    search_fields = ("patient_name", "notes", "user__username")
    list_filter = ("prediction", "status")
