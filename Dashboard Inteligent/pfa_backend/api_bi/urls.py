from django.urls import path
from .views import generer_dashboard

urlpatterns = [
    path('generate/', generer_dashboard, name='generate_dashboard'),
]