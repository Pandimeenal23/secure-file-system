from django.contrib.auth.models import AbstractUser
from django.db import models
import pyotp


class User(AbstractUser):
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('blocked', 'Blocked'),
    ]
    ROLE_CHOICES = [
        ('file_admin', 'File Administrator'),
        ('editor', 'Editor'),
        ('approver', 'Approver'),
        ('viewer', 'Viewer'),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, null=True, blank=True)
    email = models.EmailField(unique=True)
    password_changed_at = models.DateTimeField(auto_now_add=True)
    # MFA / OTP
    totp_secret = models.CharField(max_length=32, blank=True)  # Base32 standard length
    totp_enabled = models.BooleanField(default=False)
    email_otp = models.CharField(max_length=6, blank=True)
    email_otp_created_at = models.DateTimeField(null=True, blank=True)

    # Dynamic password
    dynamic_password_hash = models.CharField(max_length=256, blank=True)

    # Security tracking
    failed_attempts = models.IntegerField(default=0)
    is_honey_trapped = models.BooleanField(default=False)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    def generate_totp_secret(self):
        """Generate and save TOTP secret if not set"""
        if not self.totp_secret:
            self.totp_secret = pyotp.random_base32()
            self.save()
        return self.totp_secret

    def get_totp_uri(self):
        """Provisioning URI for QR code"""
        self.generate_totp_secret()
        return pyotp.TOTP(self.totp_secret).provisioning_uri(
            name=self.email, issuer_name="SecureApp"
        )

    def verify_totp(self, token):
        """Verify TOTP token"""
        if not self.totp_secret:
            return False
        totp = pyotp.TOTP(self.totp_secret)
        return totp.verify(token)

    def __str__(self):
        return f"{self.username} ({self.get_role_display() or 'No Role'})"


class SecurityLog(models.Model):
    LOG_TYPES = [
        ('login_attempt', 'Login Attempt'),
        ('login_success', 'Login Success'),
        ('login_failed', 'Login Failed'),
        ('honey_trap', 'Honey Trap Triggered'),
        ('otp_failed', 'OTP Failed'),
        ('dynamic_pwd_failed', 'Dynamic Password Failed'),
        ('account_blocked', 'Account Blocked'),
        ('suspicious_activity', 'Suspicious Activity'),
    ]
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    log_type = models.CharField(max_length=30, choices=LOG_TYPES)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    description = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    honey_home_data = models.JSONField(default=dict)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{self.log_type}] {self.user} @ {self.timestamp}"


class AdminNotification(models.Model):
    NOTIF_TYPES = [
        ('new_user', 'New User Registration'),
        ('honey_trap', 'Honey Trap Triggered'),
        ('multiple_failures', 'Multiple Login Failures'),
        ('suspicious', 'Suspicious Activity'),
        ('blocked', 'User Blocked'),
    ]
    notif_type = models.CharField(max_length=30, choices=NOTIF_TYPES)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.notif_type}] {self.user} @ {self.created_at}"