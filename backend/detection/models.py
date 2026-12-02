from django.conf import settings
from django.db import models


class Scan(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scans")
    original = models.ImageField(upload_to="scans/original/")
    heatmap = models.ImageField(upload_to="scans/heatmap/")
    status = models.CharField(max_length=20)
    prediction = models.CharField(max_length=30)
    confidence = models.FloatField()
    probabilities = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.prediction} ({self.confidence:.0%})"
