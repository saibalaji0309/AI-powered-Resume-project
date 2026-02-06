from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ResumeViewSet, MatchViewSet

router = DefaultRouter()
router.register(r'', ResumeViewSet, basename='resume')
router.register(r'matches', MatchViewSet, basename='match')

urlpatterns = [
    path('', include(router.urls)),
]