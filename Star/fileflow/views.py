from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from authentication.models import User
from .models import FileDocument, FileActivity
from .utils import send_file_email


def role_required(*roles):
    def decorator(func):
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                messages.error(request, 'Access denied: insufficient role.')
                return redirect('user_dashboard')
            return func(request, *args, **kwargs)
        return wrapper
    return decorator


# ─── File Administrator ───────────────────────────────────────────────────────
@role_required('file_admin')
def file_admin_dashboard(request):
    my_files = FileDocument.objects.filter(uploaded_by=request.user)
    approved_files = my_files.filter(status='approved')
    pending_files = my_files.exclude(status='approved')
    editors = User.objects.filter(role='editor', status='approved')
    return render(request, 'fileflow/file_admin.html', {
        'my_files': my_files,
        'approved_files': approved_files,
        'pending_files': pending_files,
        'editors': editors,
    })


@role_required('file_admin')
def upload_file(request):
    editors = User.objects.filter(role='editor', status='approved')
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        desc = request.POST.get('description', '').strip()
        file = request.FILES.get('file')
        editor_id = request.POST.get('editor_id')

        if not file or not title:
            messages.error(request, 'Title and file are required.')
            return render(request, 'fileflow/upload_file.html', {'editors': editors})

        editor = get_object_or_404(User, id=editor_id, role='editor') if editor_id else None

        doc = FileDocument.objects.create(
            title=title, description=desc, file=file,
            uploaded_by=request.user, assigned_editor=editor,
            status='sent_to_editor'
        )
        FileActivity.objects.create(
            document=doc, actor=request.user,
            action='Uploaded and sent to editor',
            note=f'Assigned to editor: {editor.username if editor else "None"}'
        )
        # 📧 EMAIL
        if editor:
            send_file_email(
                editor,
                "New File Assigned",
                f"""
        Hello {editor.username},

        You have been assigned a new file.

        Title: {title}
        Uploaded by: {request.user.username}

        Please login and process it.

        - SecureApp
        """
            )
        messages.success(request, f'File "{title}" uploaded and sent to editor.')
        return redirect('file_admin_dashboard')

    return render(request, 'fileflow/upload_file.html', {'editors': editors})


# ─── Editor ──────────────────────────────────────────────────────────────────
@role_required('editor')
def editor_dashboard(request):
    my_files = FileDocument.objects.filter(
        assigned_editor=request.user,
        status__in=['sent_to_editor', 'editing', 'reviewed', 'rejected']
    )
    viewers = User.objects.filter(role='viewer', status='approved')
    approvers = User.objects.filter(role='approver', status='approved')
    return render(request, 'fileflow/editor.html', {
        'my_files': my_files,
        'viewers': viewers,
        'approvers': approvers,
    })


@role_required('editor')
def send_to_viewer(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_editor=request.user)
    viewers = User.objects.filter(role='viewer', status='approved')

    if request.method == 'POST':
        viewer_id = request.POST.get('viewer_id')
        viewer = get_object_or_404(User, id=viewer_id, role='viewer')
        doc.assigned_viewer = viewer
        doc.status = 'sent_to_viewer'
        doc.save()
        FileActivity.objects.create(
            document=doc, actor=request.user,
            action='Sent to viewer for review',
            note=f'Assigned to viewer: {viewer.username}'
        )
        # 📧 EMAIL
        send_file_email(
            viewer,
            "File Sent for Review",
            f"""
        Hello {viewer.username},

        A file has been sent to you for review.

        Title: {doc.title}
        Editor: {request.user.username}

        Please review it.

        - SecureApp
        """
        )
        messages.success(request, f'File sent to viewer {viewer.username}.')
        return redirect('editor_dashboard')

    return render(request, 'fileflow/send_to_viewer.html', {'doc': doc, 'viewers': viewers})


@role_required('editor')
def send_to_approver(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_editor=request.user, status='reviewed')
    approvers = User.objects.filter(role='approver', status='approved')

    if request.method == 'POST':
        approver_id = request.POST.get('approver_id')
        approver = get_object_or_404(User, id=approver_id, role='approver')
        doc.assigned_approver = approver
        doc.status = 'sent_to_approver'
        doc.save()
        FileActivity.objects.create(
            document=doc, actor=request.user,
            action='Sent to approver',
            note=f'Assigned to approver: {approver.username}'
        )
        
        # 📧 EMAIL
        send_file_email(
            approver,
            "File Sent for Approval",
            f"""
        Hello {approver.username},

        A file has been sent for approval.

        Title: {doc.title}
        Editor: {request.user.username}

        Please approve or reject.

        - SecureApp
        """
        )
        messages.success(request, f'File sent to approver {approver.username}.')
        return redirect('editor_dashboard')

    return render(request, 'fileflow/send_to_approver.html', {'doc': doc, 'approvers': approvers})

@role_required('editor')
def upload_corrected_file(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_editor=request.user)

    if request.method == 'POST':
        corrected_file = request.FILES.get('corrected_file')

        if not corrected_file:
            messages.error(request, 'Please upload a file.')
            return redirect('editor_dashboard')

        doc.corrected_file = corrected_file
        doc.status = 'editing'  # or 'corrected'
        doc.save()

        FileActivity.objects.create(
            document=doc,
            actor=request.user,
            action='Uploaded corrected file',
            note='Editor uploaded corrected version'
        )

        # 📧 EMAIL TO FILE ADMIN
        send_file_email(
            doc.uploaded_by,
            "Corrected File Uploaded",
            f"""
Hello {doc.uploaded_by.username},

Editor {request.user.username} has uploaded a corrected file.

Title: {doc.title}

- SecureApp
"""
        )

        messages.success(request, 'Corrected file uploaded successfully.')
        return redirect('editor_dashboard')

    return render(request, 'fileflow/upload_corrected.html', {'doc': doc})
# ─── Viewer ───────────────────────────────────────────────────────────────────
@role_required('viewer')
def viewer_dashboard(request):
    my_files = FileDocument.objects.filter(
        assigned_viewer=request.user,
        status='sent_to_viewer'
    )
    return render(request, 'fileflow/viewer.html', {'my_files': my_files})


@role_required('viewer')
def review_file(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_viewer=request.user)

    if request.method == 'POST':
        note = request.POST.get('reviewer_note', '').strip()
        doc.reviewer_note = note
        doc.status = 'reviewed'
        doc.save()
        FileActivity.objects.create(
            document=doc, actor=request.user,
            action='Reviewed and returned to editor',
            note=note
        )
        
        # 📧 EMAIL
        send_file_email(
            doc.assigned_editor,
            "File Reviewed",
            f"""
        Hello {doc.assigned_editor.username},

        The file has been reviewed.

        Title: {doc.title}
        Reviewer: {request.user.username}

        Note:
        {note}

        - SecureApp
        """
        )
        messages.success(request, 'Review submitted. File returned to editor.')
        return redirect('viewer_dashboard')

    return render(request, 'fileflow/review_file.html', {'doc': doc})


# ─── Approver ─────────────────────────────────────────────────────────────────
@role_required('approver')
def approver_dashboard(request):
    my_files = FileDocument.objects.filter(
        assigned_approver=request.user,
        status='sent_to_approver'
    )
    return render(request, 'fileflow/approver.html', {'my_files': my_files})


@role_required('approver')
def approve_file(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_approver=request.user)
    doc.status = 'approved'
    doc.save()
    FileActivity.objects.create(
        document=doc, actor=request.user,
        action='Approved — visible on File Admin dashboard'
    )
    messages.success(request, f'File "{doc.title}" has been approved.')
    return redirect('approver_dashboard')


@role_required('approver')
def reject_file(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id, assigned_approver=request.user)
    if request.method == 'POST':
        reason = request.POST.get('rejection_reason', '').strip()
        doc.rejection_reason = reason
        doc.status = 'rejected'
        doc.save()
        FileActivity.objects.create(
            document=doc, actor=request.user,
            action='Rejected — returned to editor',
            note=reason
        )
        messages.warning(request, f'File "{doc.title}" rejected and returned to editor.')
        return redirect('approver_dashboard')
    return render(request, 'fileflow/reject_file.html', {'doc': doc})


# ─── File Detail (all roles can view timeline) ───────────────────────────────
@login_required
def file_detail(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id)
    activities = doc.activities.all()
    return render(request, 'fileflow/file_detail.html', {'doc': doc, 'activities': activities})
@login_required
def view_file(request, doc_id):
    doc = get_object_or_404(FileDocument, id=doc_id)
    return render(request, 'fileflow/view_file.html', {'doc': doc})