from django.urls import path
from .views import DashboardOverviewView, DashboardAnalyticsView, GettingStartedView

urlpatterns = [
    path('dashboard/overview/', DashboardOverviewView.as_view(), name='dashboard-overview'),
    path('dashboard/analytics/', DashboardAnalyticsView.as_view(), name='dashboard-analytics'),
    path('dashboard/getting-started/', GettingStartedView.as_view(), name='dashboard-getting-started'),
]
