from django.contrib import admin
from .models import FileDocument, FileActivity


@admin.register(FileDocument)
class FileDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'uploaded_by', 'assigned_editor', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('title',)


@admin.register(FileActivity)
class FileActivityAdmin(admin.ModelAdmin):
    list_display = ('document', 'actor', 'action', 'timestamp')
