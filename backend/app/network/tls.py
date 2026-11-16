import ssl
from app.core.config import Settings


def server_tls_context(settings: Settings) -> ssl.SSLContext | None:
    if not settings.NETWORK_TLS_ENABLED:
        return None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(settings.NETWORK_TLS_CERT_FILE, settings.NETWORK_TLS_KEY_FILE)
    return context


def client_tls_context(settings: Settings) -> ssl.SSLContext | None:
    if not settings.NETWORK_TLS_ENABLED:
        return None
    context = ssl.create_default_context(cafile=settings.NETWORK_TLS_CA_FILE or None)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context
