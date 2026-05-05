from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from authentication.models import User, SecurityLog, AdminNotification

def is_admin(user):
    return user.is_authenticated and user.is_superuser
 
 
@login_required
@user_passes_test(is_admin, login_url='login_step1')
def admin_dashboard(request):
    # ✅ FIXED: was filter(is_staff=False, is_superuser=True) — wrong, showed no one
    users = User.objects.filter(is_superuser=False).order_by('-date_joined')
 
    # Separate pending users for the approval section
    pending_users = users.filter(status='pending')
 
    notifications = AdminNotification.objects.filter(is_read=False)[:10]
    logs = SecurityLog.objects.all()[:20]
 
    stats = {
        'total_users': users.count(),
        'pending': pending_users.count(),
        'approved': users.filter(status='approved').count(),
        'blocked': users.filter(status='blocked').count(),
        'honey_trapped': users.filter(is_honey_trapped=True).count(),
        'unread_alerts': notifications.count(),
    }
 
    return render(request, 'dashboard/admin_dashboard.html', {
        'users': users,
        'pending_users': pending_users,       # ✅ new — for pending section
        'notifications': notifications,
        'logs': logs,
        'stats': stats,
    })

@login_required
@user_passes_test(is_admin)
def approve_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.status = 'approved'
    user.save()
    AdminNotification.objects.filter(user=user, notif_type='new_user').update(is_read=True)
    messages.success(request, f'{user.username} has been approved.')
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_admin)
def block_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.status = 'blocked'
    user.save()
    AdminNotification.objects.create(
        notif_type='blocked', user=user,
        message=f'Admin blocked user {user.username}'
    )
    messages.warning(request, f'{user.username} has been blocked.')
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_admin)
def unblock_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.status = 'approved'
    user.failed_attempts = 0
    user.is_honey_trapped = False
    user.save()
    messages.success(request, f'{user.username} has been unblocked.')
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_admin)
def delete_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    username = user.username
    user.delete()
    messages.error(request, f'User {username} has been permanently deleted.')
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_admin)
def mark_notification_read(request, notif_id):
    notif = get_object_or_404(AdminNotification, id=notif_id)
    notif.is_read = True
    notif.save()
    return redirect('admin_dashboard')


@login_required
@user_passes_test(is_admin)
def security_logs(request):
    logs = SecurityLog.objects.all()
    return render(request, 'dashboard/security_logs.html', {'logs': logs})


# ─── User Dashboard (role-based) ─────────────────────────────────────────────
@login_required
def user_dashboard(request):
    user = request.user
    if user.is_staff or user.is_superuser:
        return redirect('admin_dashboard')
    return render(request, 'dashboard/user_dashboard.html', {'user': user})

def unblock_honeytrap(request, user_id):
    user = get_object_or_404(User, id=user_id)

    if user.is_honey_trapped:
        user.is_honey_trapped = False
        user.failed_attempts = 0  # optional, reset attempts
        user.save()
        messages.success(request, f'{user.username} is now unblocked from honeytrap.')
    else:
        messages.info(request, f'{user.username} was not marked as honeytrap.')

    return redirect('admin_dashboard')