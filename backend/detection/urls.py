from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    path("health/", views.health),
    path("register/", views.register),
    path("token/", TokenObtainPairView.as_view()),
    path("token/refresh/", TokenRefreshView.as_view()),
    path("me/", views.me),
    path("predict/", views.predict_scan),
    path("scans/", views.scan_list),
    path("scans/<int:pk>/", views.scan_detail),
    path("stats/", views.stats),
    path("images/<int:pk>/<uuid:key>/<str:kind>.jpg", views.scan_image),
]
