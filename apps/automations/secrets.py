import json
import os
from cryptography.fernet import Fernet, InvalidToken
from django.core.exceptions import ImproperlyConfigured

def cipher():
    key = os.environ.get("CONNECTOR_ENCRYPTION_KEY", "")
    if not key: raise ImproperlyConfigured("Set CONNECTOR_ENCRYPTION_KEY to a Fernet key before connecting providers.")
    try: return Fernet(key.encode())
    except (ValueError, TypeError) as exc: raise ImproperlyConfigured("CONNECTOR_ENCRYPTION_KEY is invalid.") from exc

def seal(value): return cipher().encrypt(json.dumps(value).encode()).decode()
def unseal(value):
    try: return json.loads(cipher().decrypt(value.encode()))
    except (InvalidToken, ValueError) as exc: raise ImproperlyConfigured("Stored connector credentials cannot be decrypted.") from exc
