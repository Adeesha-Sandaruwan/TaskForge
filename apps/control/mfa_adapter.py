import base64
import hashlib
from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from allauth.mfa.adapter import DefaultMFAAdapter


def cipher():
    key=settings.MFA_ENCRYPTION_KEY
    if not key:
        if not settings.DEBUG:
            raise ImproperlyConfigured("Configure MFA_ENCRYPTION_KEY before using MFA.")
        key=base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest()).decode()
    return Fernet(key.encode())


class EncryptedMFAAdapter(DefaultMFAAdapter):
    def encrypt(self, text):
        return cipher().encrypt(text.encode()).decode()
    def decrypt(self, encrypted_text):
        return cipher().decrypt(encrypted_text.encode()).decode()

