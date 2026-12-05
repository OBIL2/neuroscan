import re

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Avg, Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .ml.predictor import CLASS_INFO, CLASSES, analyze
from .models import Scan

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/bmp", "image/webp"}
MAX_SIZE_MB = 10
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]*$")
MAX_NAME, MAX_NOTES = 100, 1000


def bad_request(fields):
    """400 response: a summary in "error" plus one message per field in "fields"."""
    return Response(
        {"error": next(iter(fields.values())), "fields": fields},
        status=status.HTTP_400_BAD_REQUEST,
    )


def clean_details(data, partial):
    """Validate patient_name / notes. Returns (values, errors)."""
    values, errors = {}, {}
    if "patient_name" in data or not partial:
        name = data.get("patient_name", "")
        if not isinstance(name, str):
            errors["patient_name"] = "Patient name must be text."
        else:
            name = " ".join(name.split())
            if len(name) > MAX_NAME:
                errors["patient_name"] = f"Patient name must be at most {MAX_NAME} characters."
            elif name and not NAME_RE.match(name):
                errors["patient_name"] = "Patient name can only contain letters, spaces, dots, hyphens and apostrophes."
            else:
                values["patient_name"] = name
    if "notes" in data or not partial:
        notes = data.get("notes", "")
        if not isinstance(notes, str):
            errors["notes"] = "Notes must be text."
        elif len(notes.strip()) > MAX_NOTES:
            errors["notes"] = f"Notes must be at most {MAX_NOTES} characters."
        else:
            values["notes"] = notes.strip()
    return values, errors


def absolute_url(request, path):
    """Full link to a path. Always https on the live site, so images load on https pages."""
    url = request.build_absolute_uri(path)
    if not settings.DEBUG and url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    return url


def scan_to_json(scan, request):
    return {
        "id": scan.id,
        "created_at": scan.created_at.isoformat(),
        "patient_name": scan.patient_name,
        "notes": scan.notes,
        "status": scan.status,
        "prediction": scan.prediction,
        "confidence": scan.confidence,
        "description": CLASS_INFO.get(scan.prediction, ""),
        "probabilities": scan.probabilities,
        "original": absolute_url(request, f"/api/images/{scan.id}/{scan.image_key}/original.jpg"),
        "heatmap": absolute_url(request, f"/api/images/{scan.id}/{scan.image_key}/heatmap.jpg"),
    }


@api_view(["POST"])
@permission_classes([AllowAny])
@parser_classes([JSONParser])
def register(request):
    """POST {"username", "password"} -> creates an account."""
    username = request.data.get("username")
    password = request.data.get("password")
    username = username.strip() if isinstance(username, str) else ""
    password = password if isinstance(password, str) else ""
    errors = {}
    if not username:
        errors["username"] = "Username is required."
    elif not USERNAME_RE.match(username):
        errors["username"] = "Username must be 3-30 characters: letters, numbers or underscores."
    elif User.objects.filter(username__iexact=username).exists():
        errors["username"] = "That username is taken."
    if not password:
        errors["password"] = "Password is required."
    elif len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."
    elif len(password) > 128:
        errors["password"] = "Password must be at most 128 characters."
    if errors:
        return bad_request(errors)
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
    """POST form-data: "image" (required), "patient_name" and "notes" (optional)."""
    f = request.FILES.get("image")
    if not f:
        return bad_request({"image": "No image uploaded."})
    if f.content_type not in ALLOWED_TYPES:
        return bad_request({"image": "Upload a JPG, PNG, BMP or WEBP image."})
    if f.size > MAX_SIZE_MB * 1024 * 1024:
        return bad_request({"image": f"Image must be under {MAX_SIZE_MB} MB."})
    details, errors = clean_details(request.data, partial=True)
    if errors:
        return bad_request(errors)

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
        original_jpg=result["original_jpg"],
        heatmap_jpg=result["heatmap_jpg"],
        **details,
    )
    scan.save()
    return Response(scan_to_json(scan, request), status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def scan_list(request):
    """GET -> the logged-in user's scans, newest first."""
    scans = Scan.objects.filter(user=request.user).defer("original_jpg", "heatmap_jpg")
    return Response([scan_to_json(s, request) for s in scans])


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def scan_detail(request, pk):
    """GET -> one scan. PATCH {patient_name?, notes?} -> edit it. DELETE -> remove it."""
    scan = get_object_or_404(Scan.objects.defer("original_jpg", "heatmap_jpg"), pk=pk, user=request.user)
    if request.method == "DELETE":
        scan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "PATCH":
        if not isinstance(request.data, dict) or not ({"patient_name", "notes"} & set(request.data)):
            return bad_request({"non_field": "Send patient_name and/or notes to update."})
        values, errors = clean_details(request.data, partial=True)
        if errors:
            return bad_request(errors)
        for field, value in values.items():
            setattr(scan, field, value)
        scan.save(update_fields=list(values))
    return Response(scan_to_json(scan, request))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def stats(request):
    """GET -> counts for the logged-in user's scans (for charts)."""
    scans = Scan.objects.filter(user=request.user)
    counts = dict(scans.order_by().values("prediction").annotate(n=Count("id")).values_list("prediction", "n"))
    avg = scans.aggregate(a=Avg("confidence"))["a"]
    last = scans.values_list("created_at", flat=True).first()
    return Response({
        "total": scans.count(),
        "by_type": {c: counts.get(c, 0) for c in CLASSES},
        "low_confidence": scans.filter(status="low_confidence").count(),
        "average_confidence": round(avg, 4) if avg is not None else None,
        "last_scan_at": last.isoformat() if last else None,
    })


def scan_image(request, pk, key, kind):
    """Public image URL used in <img src>. The random key stops guessing."""
    field = {"original": "original_jpg", "heatmap": "heatmap_jpg"}.get(kind)
    scan = Scan.objects.filter(pk=pk, image_key=key).only(field).first() if field else None
    if scan is None:
        raise Http404
    response = HttpResponse(bytes(getattr(scan, field)), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=86400"
    return response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Used by the host to check the server is up."""
    return Response({"status": "ok"})
