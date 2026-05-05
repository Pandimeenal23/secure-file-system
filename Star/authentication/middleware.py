from .models import SecurityLog
from .utils import honey_home_encrypt, get_client_ip


class SecurityMiddleware:
    SUSPICIOUS_PATHS = ['/admin/', '/wp-admin/', '/phpmyadmin/', '/.env', '/config']

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = get_client_ip(request)
        path = request.path.lower()

        # Detect suspicious path probing
        for sp in self.SUSPICIOUS_PATHS:
            if path.startswith(sp) and not request.user.is_staff:
                SecurityLog.objects.create(
                    log_type='suspicious_activity',
                    ip_address=ip,
                    user_agent=request.META.get('HTTP_USER_AGENT', ''),
                    description=f'Suspicious path access: {request.path}',
                    honey_home_data=honey_home_encrypt({'path': request.path, 'ip': ip})
                )
                break

        response = self.get_response(request)
        return response