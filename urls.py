from django.urls import path, include
from monitoring.metrics_views import metrics_view

urlpatterns = [
    # ... your app urls ...
    path('metrics/', metrics_view, name='metrics'),
]

