import pyotp

from config import Config


def generate_secret() -> str:
    """Create a new Base32 secret for TOTP authenticators."""
    return pyotp.random_base32()


def generate_demo_code(secret: str) -> str:
    """Return the current 6-digit code for onboarding previews."""
    if not secret:
        return ''
    return pyotp.TOTP(secret).now()


def provisioning_uri(secret: str, account_name: str) -> str:
    """Return an otpauth URI that can be embedded in QR codes."""
    if not secret:
        return ''
    return pyotp.TOTP(secret).provisioning_uri(name=account_name, issuer_name='Fuma Exam Suite')


def verify_code(secret: str, submitted_code: str) -> bool:
    """Validate a user supplied code within a small time window."""
    submitted = (submitted_code or '').strip().replace(' ', '')
    if not secret or not submitted:
        return False
    totp = pyotp.TOTP(secret)
    return totp.verify(submitted, valid_window=Config.TWO_FACTOR_WINDOW)

