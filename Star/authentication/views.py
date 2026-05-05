import base64
from datetime import timedelta
import io

from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth import login, logout
from django.contrib import messages
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.decorators import login_required
import qrcode
from .models import User, SecurityLog, AdminNotification
from .utils import (
    generate_dynamic_password, verify_dynamic_password,
    generate_email_otp, honey_home_encrypt, get_client_ip
)
import random
import string


# ─── Step 1: Username & Password ───────────────────────────────────────────
def login_step1(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        ip = get_client_ip(request)

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            SecurityLog.objects.create(
                log_type='login_failed',
                ip_address=ip,
                description=f'Unknown username: {username}',
                honey_home_data=honey_home_encrypt({'username': username, 'ip': ip})
            )
            messages.error(request, 'Invalid credentials.')
            return render(request, 'authentication/login_step1.html')

        # # 🚨 IF USER ALREADY HONEY TRAPPED → DIRECT REDIRECT
        # if user.is_honey_trapped:
        #     login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        #     return redirect('fake_dashboard')

        # Status check
        if user.status == 'pending':
            messages.error(request, 'Your account is pending admin approval.')
            return render(request, 'authentication/login_step1.html')

        if user.status == 'blocked':
            messages.error(request, 'Your account has been blocked.')
            return render(request, 'authentication/login_step1.html')

        # ❌ WRONG PASSWORD
        if not user.check_password(password):
            if user.failed_attempts is None:
                user.failed_attempts = 0
            user.failed_attempts += 1
            user.save()

            SecurityLog.objects.create(
                user=user,
                log_type='login_failed',
                ip_address=ip,
                description=f'Wrong password attempt #{user.failed_attempts}',
            )

            # 🚨 HONEY TRAP LOGIC
            if user.failed_attempts >= settings.HONEY_TRAP_THRESHOLD:   # or settings.HONEY_TRAP_THRESHOLD
                user.is_honey_trapped = True
                
                user.save()

                AdminNotification.objects.create(
                    notif_type='honey_trap',
                    user=user,
                    message=f'{username} trapped after {user.failed_attempts} attempts'
                )
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                request.session['is_honeypot'] = True
                messages.error(request, 'Too many attempts! Redirecting...')
                
                # 🔥 IMPORTANT REDIRECT
                return redirect('fake_dashboard')

            messages.error(request, 'Invalid credentials.')
            return render(request, 'authentication/login_step1.html')

        # ✅ SUCCESS LOGIN
        user.failed_attempts = 0
        user.last_login_ip = ip
        user.save()

        # 👑 ADMIN BYPASS (NO 4 STEPS)
        if user.is_superuser:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, 'Welcome Main Admin!')
            return redirect('admin_dashboard')

        # 🔐 PASSWORD EXPIRY CHECK
        if user.password_changed_at:
            expiry_time = user.password_changed_at + timedelta(hours=4)

            if timezone.now() > expiry_time:
                request.session['expired_user_id'] = user.id
                messages.warning(request, 'Password expired. Update required.')
                return redirect('password_update', user_id=user.id)

        # ✅ NORMAL USER → STEP LOGIN
        request.session['auth_user_id'] = user.id
        request.session['auth_step'] = 1

        return redirect('login_step2')

    return render(request, 'authentication/login_step1.html')

# ─── Step 2: Dynamic Time-Based Password ────────────────────────────────────
def login_step2(request):
    if request.session.get('auth_step') != 1:
        return redirect('login_step1')

    user_id = request.session.get('auth_user_id')
    user = User.objects.get(id=user_id)

    # Generate & show the expected dynamic password hint (based on current time)
    dynamic_pwd = generate_dynamic_password()

    if request.method == 'POST':
        entered = request.POST.get('dynamic_password', '').strip()
        ip = get_client_ip(request)

        if verify_dynamic_password(entered):
            request.session['auth_step'] = 2
            # Generate & send Email OTP
            otp = generate_email_otp()
            user.email_otp = otp
            user.email_otp_created_at = timezone.now()
            user.save()
            try:
                send_mail(
                    'Your SecureApp Login OTP',
                    f'Hello {user.username},\n\nYour OTP for login is: {otp}\n\nThis OTP expires in 10 minutes.\n\nIf this was not you, please ignore this email.',
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )
            except Exception as e:
                print("EMAIL ERROR:", e)
                messages.error(request, 'Failed to send OTP email.')
            # try:
            #     send_mail(
            #         subject='Your SecureApp Login OTP',
            #         message=f'Your OTP for login is: {otp}\nThis OTP expires in 10 minutes.',
            #         from_email=settings.DEFAULT_FROM_EMAIL,
            #         recipient_list=[user.email],
            #         fail_silently=False,
            #     )
               
            # except Exception:
            #     # In dev mode (console backend), OTP is printed to console
            #     pass

            messages.success(request, f'OTP sent to {user.email}')
            return redirect('login_step3')
        else:
            SecurityLog.objects.create(
                user=user, log_type='dynamic_pwd_failed', ip_address=ip,
                description='Wrong dynamic password entered',
                honey_home_data=honey_home_encrypt({'user': user.username, 'entered': entered})
            )
            messages.error(request, 'Incorrect dynamic password. Check current system time.')

    return render(request, 'authentication/login_step2.html', {
        'dynamic_hint': dynamic_pwd,  # In real system, remove this hint!
    })


# ─── Step 3: Email OTP ───────────────────────────────────────────────────────
def login_step3(request):
    if request.session.get('auth_step') != 2:
        return redirect('login_step1')

    user_id = request.session.get('auth_user_id')
    user = User.objects.get(id=user_id)

    if request.method == 'POST':
        entered_otp = request.POST.get('email_otp', '').strip()
        ip = get_client_ip(request)

        # Check OTP expiry (10 minutes)
        otp_age = (timezone.now() - user.email_otp_created_at).seconds if user.email_otp_created_at else 9999
        if otp_age > 600:
            messages.error(request, 'OTP has expired. Please start login again.')
            return redirect('login_step1')

        if entered_otp == user.email_otp:
            request.session['auth_step'] = 3
            return redirect('login_step4')
        else:
            SecurityLog.objects.create(
                user=user, log_type='otp_failed', ip_address=ip,
                description='Wrong email OTP entered',
                honey_home_data=honey_home_encrypt({'user': user.username})
            )
            messages.error(request, 'Invalid OTP. Please try again.')

    return render(request, 'authentication/login_step3.html', {'email': user.email})


# ─── Step 4: QR/TOTP OTP ────────────────────────────────────────────────────
def login_step4(request):
    if request.session.get('auth_step') != 3:
        return redirect('login_step1')

    user_id = request.session.get('auth_user_id')
    user = get_object_or_404(User, id=user_id)

    import pyotp, qrcode, base64, io

    request.session.set_expiry(300)

    # ✅ Generate secret ONCE per session — never overwrite it
    if 'totp_secret' not in request.session:
        request.session['totp_secret'] = pyotp.random_base32()
        request.session.modified = True  # force Django to save it immediately

    secret = request.session['totp_secret']  # always read from session
    totp = pyotp.TOTP(secret)

    if request.method == 'POST':
        token = request.POST.get('totp_token', '').strip()
       
        if totp.verify(token, valid_window=1):
            request.session.pop('totp_secret', None)

            user.totp_enabled = True
            user.save()

            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            request.session.cycle_key()
            messages.success(request, 'Login successful!')
            return redirect('user_dashboard')

        else:
            SecurityLog.objects.create(
                user=user,
                log_type='otp_failed',
                ip_address=get_client_ip(request),
                description='Wrong TOTP token on step 4',
                honey_home_data=honey_home_encrypt({
                    'user': user.username,
                    'step': 'totp'
                })
            )
            messages.error(request, 'Invalid code. Please re-scan and try again.')
            # ✅ Falls through — re-renders with the SAME secret/QR below

    # ✅ Always render QR using the stable session secret
    uri = totp.provisioning_uri(name=user.username, issuer_name="SecureApp")
    qr = qrcode.make(uri)
    buffer = io.BytesIO()
    qr.save(buffer, format='PNG')
    qr_code = base64.b64encode(buffer.getvalue()).decode()

    return render(request, 'authentication/login_step4.html', {
        'user': user,
        'qr_code': qr_code,
        'totp_enabled': False,
    })
# ─── Registration ────────────────────────────────────────────────────────────
def register(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        role = request.POST.get('role', '')

        if password != confirm:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'authentication/register.html')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return render(request, 'authentication/register.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
            return render(request, 'authentication/register.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role=role,
            status='pending'
        )

        # ✅ ADD THIS LINE
        user.password_changed_at = timezone.now()
        user.save()
        user.generate_totp_secret()

        # Notify admin
        AdminNotification.objects.create(
            notif_type='new_user', user=user,
            message=f'New user {username} registered with role {role}. Pending approval.'
        )
        messages.success(request, 'Registration successful! Awaiting admin approval. Set up your authenticator app below.')
        return redirect('setup_totp', user_id=user.id)

    return render(request, 'authentication/register.html')

def setup_totp(request, user_id):
    """Link user's TOTP authenticator app and display QR code"""
    user = User.objects.get(id=user_id)

    # Ensure user has a TOTP secret
    user.generate_totp_secret()
    uri = user.get_totp_uri()

    # Generate QR code image and encode as base64
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(uri)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    qr_b64 = base64.b64encode(buffer.getvalue()).decode()

    if request.method == 'POST':
        token = request.POST.get('verify_token', '').strip()
        if token and user.verify_totp(token):
            user.totp_enabled = True
            user.save()
            messages.success(request, 'Authenticator app linked successfully!')
            return redirect('login_step1')
        else:
            messages.error(request, 'Invalid token. Please try again.')

    return render(request, 'authentication/setup_totp.html', {
        'user': user,
        'qr_code': qr_b64,  # Base64 QR code for HTML img tag
        'totp_uri': uri
    })

# ─── Fake / Honey Trap Dashboard ─────────────────────────────────────────────
@login_required
def fake_dashboard(request):
    if not request.session.get('is_honeypot'):
        return redirect('login_step1')  # prevent normal access
    SecurityLog.objects.create(
        user=request.user,
        log_type='honey_trap',
        ip_address=get_client_ip(request),
        description='Honeypot dashboard accessed',
        honey_home_data=honey_home_encrypt({
            'user': request.user.username,
            'action': 'fake_dashboard_access'
        })
    )
    fake_files = [
        {"name": "confidential.pdf", "status": "Processing"},
        {"name": "bank_data.xlsx", "status": "Encrypted"},
    ]


    return render(request, 'authentication/fake_dashboard.html', {
        'files': fake_files
    })

# ─── Logout ──────────────────────────────────────────────────────────────────
def logout_view(request):
    request.session.flush()
    logout(request)
    return redirect('login_step1')

def password_update(request, user_id):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return redirect('login_step1')

    if request.method == 'POST':
        new_password = request.POST.get('password')
        confirm = request.POST.get('confirm_password')

        if new_password != confirm:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'authentication/password_update.html')

        # ✅ UPDATE PASSWORD
        user.set_password(new_password)
        user.password_changed_at = timezone.now()
        user.save()

        messages.success(request, 'Password updated successfully. Please login again.')
        return redirect('login_step1')

    return render(request, 'authentication/password_update.html')


