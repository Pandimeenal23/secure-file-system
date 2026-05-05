from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, SecurityLog, AdminNotification

# Register your models here.

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'status', 'is_honey_trapped', 'totp_enabled', 'date_joined')
    list_filter = ('status', 'role', 'is_honey_trapped', 'totp_enabled')
    search_fields = ('username', 'email')
    fieldsets = UserAdmin.fieldsets + (
        ('Security Info', {
            'fields': ('status', 'role', 'totp_secret', 'totp_enabled',
                       'failed_attempts', 'is_honey_trapped', 'last_login_ip')
        }),
    )


@admin.register(SecurityLog)
class SecurityLogAdmin(admin.ModelAdmin):
    list_display = ('log_type', 'user', 'ip_address', 'timestamp')
    list_filter = ('log_type',)
    readonly_fields = ('honey_home_data',)


@admin.register(AdminNotification)
class AdminNotificationAdmin(admin.ModelAdmin):
    list_display = ('notif_type', 'user', 'is_read', 'created_at')
    list_filter = ('notif_type', 'is_read')
