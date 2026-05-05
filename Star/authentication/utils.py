from datetime import datetime
import hashlib
import json
import random
import string


def generate_dynamic_password():
    """
    Dynamic password is derived from current system time.
    Format: HHMM (24hr) + reversed minutes + hour sum
    e.g., at 14:30 → "1430" + "03" + str(1+4+3+0) = "143003" + "8" = "14300038"
    """
    now = datetime.now()
    hh = f"{now.hour:02d}"
    mm = f"{now.minute:02d}"
    reversed_mm = mm[::-1]
    digit_sum = sum(int(d) for d in hh + mm)
    return f"{hh}{mm}{reversed_mm}{digit_sum}"


def verify_dynamic_password(entered: str) -> bool:
    """Allow ±1 minute tolerance."""
    from datetime import timedelta
    now = datetime.now()
    for delta in [timedelta(minutes=0), timedelta(minutes=-1), timedelta(minutes=1)]:
        t = now + delta
        hh = f"{t.hour:02d}"
        mm = f"{t.minute:02d}"
        reversed_mm = mm[::-1]
        digit_sum = sum(int(d) for d in hh + mm)
        expected = f"{hh}{mm}{reversed_mm}{digit_sum}"
        if entered == expected:
            return True
    return False


def generate_email_otp(length=6) -> str:
    return ''.join(random.choices(string.digits, k=length))


def honey_home_encrypt(data: dict) -> dict:
    """
    Honey Home Encryption Algorithm:
    - Serializes attacker data to JSON
    - Creates SHA-256 fingerprint
    - Stores metadata for forensic analysis
    """
    payload = json.dumps(data, default=str)
    fingerprint = hashlib.sha256(payload.encode()).hexdigest()
    timestamp = datetime.now().isoformat()
    return {
        'fingerprint': fingerprint,
        'timestamp': timestamp,
        'payload_length': len(payload),
        'data_keys': list(data.keys()),
        'honey_layer': 'HHE-v1',
    }


def get_client_ip(request) -> str:
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')