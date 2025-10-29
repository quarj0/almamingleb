from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"events", views.EventViewSet, basename="event")
router.register(r"study-sessions", views.StudySessionViewSet, basename="studysession")
router.register(r"checkins", views.SafetyCheckInViewSet, basename="safetycheckin")

urlpatterns = [
    path("", include(router.urls)),
]
