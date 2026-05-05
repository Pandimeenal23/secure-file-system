from django.urls import path
from . import views
from .views import unblock_honeytrap

urlpatterns = [
    path('', views.user_dashboard, name='user_dashboard'),
    path('admin-panel/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-panel/approve/<int:user_id>/', views.approve_user, name='approve_user'),
    path('admin-panel/block/<int:user_id>/', views.block_user, name='block_user'),
    path('admin-panel/unblock/<int:user_id>/', views.unblock_user, name='unblock_user'),
    path('admin-panel/delete/<int:user_id>/', views.delete_user, name='delete_user'),
    path('admin-panel/notification/<int:notif_id>/read/', views.mark_notification_read, name='mark_read'),
    path('admin-panel/logs/', views.security_logs, name='security_logs'),
    path('admin/unblock_honeytrap/<int:user_id>/', unblock_honeytrap, name='unblock_honeytrap'),
    
]

