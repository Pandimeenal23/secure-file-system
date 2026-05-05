from django.db import models
from authentication.models import User


class FileDocument(models.Model):
    STATUS_CHOICES = [
        ('uploaded', 'Uploaded'),
        ('sent_to_editor', 'Sent to Editor'),
        ('editing', 'Being Edited'),
        ('sent_to_viewer', 'Sent to Viewer'),
        ('reviewed', 'Reviewed'),
        ('sent_to_approver', 'Sent to Approver'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='uploads/')
    corrected_file = models.FileField(upload_to='corrected/', null=True, blank=True)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='uploaded_files'
    )
    assigned_editor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_files', limit_choices_to={'role': 'editor'}
    )
    assigned_viewer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='viewed_files', limit_choices_to={'role': 'viewer'}
    )
    assigned_approver = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approving_files', limit_choices_to={'role': 'approver'}
    )

    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='uploaded')
    description = models.TextField(blank=True)
    reviewer_note = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} [{self.status}]"


class FileActivity(models.Model):
    document = models.ForeignKey(FileDocument, on_delete=models.CASCADE, related_name='activities')
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)
    note = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.actor} → {self.action} on {self.document.title}"
