import base64
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from app.core.config import settings


class WalmartAuth:
    """Generates Walmart Open API authentication headers using RSA signing.

    Encapsulates the signing logic so it can be reused without duplication
    across any number of Walmart API calls (DRY principle).
    """

    def get_headers(self) -> dict[str, str]:
        """Build and return the four required Walmart auth headers."""
        timestamp = str(int(time.time() * 1000))
        signature = self._sign(timestamp)

        return {
            "WM_CONSUMER.ID": settings.walmart_consumer_id,
            "WM_SEC.KEY_VERSION": settings.walmart_key_version,
            "WM_CONSUMER.INTIMESTAMP": timestamp,
            "WM_SEC.AUTH_SIGNATURE": signature,
        }

    def _sign(self, timestamp: str) -> str:
        """Create a base64-encoded RSA-SHA256 signature for the given timestamp."""
        string_to_sign = (
            f"{settings.walmart_consumer_id}\n"
            f"{timestamp}\n"
            f"{settings.walmart_key_version}\n"
        )

        private_key = self._load_private_key()
        raw_signature = private_key.sign(
            string_to_sign.encode(),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return base64.b64encode(raw_signature).decode()

    @staticmethod
    def _load_private_key():
        """Load the RSA private key from the configured file path."""
        with open(settings.walmart_private_key_path, "rb") as key_file:
            return serialization.load_pem_private_key(key_file.read(), password=None)
