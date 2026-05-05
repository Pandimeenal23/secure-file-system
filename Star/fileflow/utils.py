from django.core.mail import send_mail
from django.conf import settings


def send_file_email(user, subject, message):
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception as e:
        print("EMAIL ERROR:", e)