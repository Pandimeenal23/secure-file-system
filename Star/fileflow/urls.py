from django.urls import path
from . import views

urlpatterns = [
    path('file-admin/', views.file_admin_dashboard, name='file_admin_dashboard'),
    path('file-admin/upload/', views.upload_file, name='upload_file'),
    path('editor/', views.editor_dashboard, name='editor_dashboard'),
    path('editor/send-viewer/<int:doc_id>/', views.send_to_viewer, name='send_to_viewer'),
    path('editor/send-approver/<int:doc_id>/', views.send_to_approver, name='send_to_approver'),
    path('viewer/', views.viewer_dashboard, name='viewer_dashboard'),
    path('viewer/review/<int:doc_id>/', views.review_file, name='review_file'),
    path('approver/', views.approver_dashboard, name='approver_dashboard'),
    path('approver/approve/<int:doc_id>/', views.approve_file, name='approve_file'),
    path('approver/reject/<int:doc_id>/', views.reject_file, name='reject_file'),
    path('detail/<int:doc_id>/', views.file_detail, name='file_detail'),
    path('editor/upload-corrected/<int:doc_id>/', views.upload_corrected_file, name='upload_corrected_file'),
    path('file/<int:doc_id>/view/', views.view_file, name='view_file'),
]
