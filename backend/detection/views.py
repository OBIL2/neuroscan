from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .ml.predictor import CLASS_INFO, analyze
from .models import Scan

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/bmp", "image/webp"}
MAX_SIZE_MB = 10


def scan_to_json(scan, request):
    return {
        "id": scan.id,
        "created_at": scan.created_at.isoformat(),
        "status": scan.status,
        "prediction": scan.prediction,
        "confidence": scan.confidence,
        "description": CLASS_INFO.get(scan.prediction, ""),
        "probabilities": scan.probabilities,
        "original": request.build_absolute_uri(scan.original.url),
        "heatmap": request.build_absolute_uri(scan.heatmap.url),
    }


@api_view(["POST"])
@permission_classes([AllowAny])
@parser_classes([JSONParser])
def register(request):
    """POST {"username", "password"} -> creates an account."""
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    if not username or len(password) < 6:
        return Response(
            {"error": "Username is required and password must be at least 6 characters."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if User.objects.filter(username=username).exists():
        return Response({"error": "That username is taken."}, status=status.HTTP_400_BAD_REQUEST)
    User.objects.create_user(username=username, password=password)
    return Response({"username": username}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    return Response({"username": request.user.username})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser])
def predict_scan(request):
    """POST form-data field "image" -> analyzes and saves the scan."""
    f = request.FILES.get("image")
    if not f:
        return Response({"error": "No image uploaded."}, status=status.HTTP_400_BAD_REQUEST)
    if f.content_type not in ALLOWED_TYPES:
        return Response({"error": "Upload a JPG, PNG, BMP or WEBP image."}, status=status.HTTP_400_BAD_REQUEST)
    if f.size > MAX_SIZE_MB * 1024 * 1024:
        return Response({"error": f"Image must be under {MAX_SIZE_MB} MB."}, status=status.HTTP_400_BAD_REQUEST)

    result = analyze(f.read())
    if result["status"] == "invalid_image":
        # Not saved to history; nothing was predicted.
        return Response({"status": "invalid_image", "error": result["message"]}, status=status.HTTP_200_OK)

    scan = Scan(
        user=request.user,
        status=result["status"],
        prediction=result["prediction"],
        confidence=result["confidence"],
        probabilities=result["probabilities"],
    )
    scan.original.save("scan.png", ContentFile(result["original_png"]), save=False)
    scan.heatmap.save("heatmap.png", ContentFile(result["heatmap_png"]), save=False)
    scan.save()
    return Response(scan_to_json(scan, request), status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def scan_list(request):
    """GET -> the logged-in user's scans, newest first."""
    scans = Scan.objects.filter(user=request.user)
    return Response([scan_to_json(s, request) for s in scans])


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def scan_detail(request, pk):
    """GET -> one scan. DELETE -> remove it from history."""
    scan = get_object_or_404(Scan, pk=pk, user=request.user)
    if request.method == "DELETE":
        scan.original.delete(save=False)
        scan.heatmap.delete(save=False)
        scan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    return Response(scan_to_json(scan, request))
