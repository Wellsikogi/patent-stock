from django.urls import path
from . import views

urlpatterns = [
    path('patents/', views.PatentListView.as_view()),
    path('chat/', views.ChatView.as_view()),
]
