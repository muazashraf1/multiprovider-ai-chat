from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ConversationViewSet, stream_chat

router = DefaultRouter()
router.register(r'conversations', ConversationViewSet, basename='conversation')

urlpatterns = [
    path('', include(router.urls)),
    path('chat/stream/', stream_chat, name='stream_chat'),
]
