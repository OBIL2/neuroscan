import uuid

from django.conf import settings
from django.db import models


class Scan(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scans")
    # Images are stored in the database (free hosts wipe their disk on restart).
    original_jpg = models.BinaryField(default=b"")
    heatmap_jpg = models.BinaryField(default=b"")
    # Random key in the image URLs, so <img src> works without a login header
    # but nobody can guess another user's image links.
    image_key = models.UUIDField(default=uuid.uuid4, editable=False)
    # Details the user can edit later (the "Update" in CRUD).
    patient_name = models.CharField(max_length=100, blank=True, default="")
    notes = models.TextField(max_length=1000, blank=True, default="")
    status = models.CharField(max_length=20)
    prediction = models.CharField(max_length=30)
    confidence = models.FloatField()
    probabilities = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.prediction} ({self.confidence:.0%})"
