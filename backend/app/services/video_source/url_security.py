import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from app.services.video_source.base import InvalidSourceUrlError


_ALLOWED_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


@dataclass(frozen=True, slots=True)
class ValidatedSourceUrl:
    source_type: str
    source_platform: str
    canonical_url: str
    provider_id: str
    host: str


def _invalid(message: str = "Chỉ hỗ trợ liên kết video YouTube công khai"):
    raise InvalidSourceUrlError(message)


def _normalized_hostname(hostname: str | None) -> str:
    if not hostname:
        _invalid()
    try:
        return hostname.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError as error:
        raise InvalidSourceUrlError("Tên miền trong liên kết không hợp lệ") from error


def _ensure_global_dns(hostname: str) -> None:
    try:
        answers = socket.getaddrinfo(
            hostname,
            443,
            family=socket.AF_UNSPEC,
            type=socket.SOCK_STREAM,
        )
    except OSError as error:
        raise InvalidSourceUrlError("Không thể xác minh tên miền YouTube") from error
    if not answers:
        _invalid("Không thể xác minh tên miền YouTube")
    for answer in answers:
        raw_address = answer[4][0].split("%", 1)[0]
        try:
            address = ipaddress.ip_address(raw_address)
        except ValueError as error:
            raise InvalidSourceUrlError("Địa chỉ mạng không hợp lệ") from error
        if (
            not address.is_global
            or address.is_loopback
            or address.is_private
            or address.is_link_local
            or address.is_multicast
            or address.is_reserved
            or address.is_unspecified
        ):
            _invalid("Liên kết trỏ tới địa chỉ mạng không được phép")


def _extract_video_id(hostname: str, path: str, query: str) -> str:
    parts = [part for part in path.split("/") if part]
    if hostname == "youtu.be":
        video_id = parts[0] if len(parts) == 1 else ""
    elif path == "/watch":
        values = parse_qs(query, keep_blank_values=True).get("v", [])
        video_id = values[0] if len(values) == 1 else ""
    elif len(parts) == 2 and parts[0] in {"shorts", "embed"}:
        video_id = parts[1]
    else:
        video_id = ""
    if not _VIDEO_ID.fullmatch(video_id):
        _invalid("Liên kết không chứa mã video YouTube hợp lệ")
    return video_id


def validate_public_youtube_url(raw_url: str) -> ValidatedSourceUrl:
    if not isinstance(raw_url, str) or not raw_url.strip() or len(raw_url) > 2048:
        _invalid()
    if any(character.isspace() for character in raw_url):
        _invalid("Liên kết không hợp lệ")
    try:
        parsed = urlsplit(raw_url.strip())
        port = parsed.port
    except ValueError as error:
        raise InvalidSourceUrlError("Liên kết không hợp lệ") from error
    if parsed.scheme.lower() not in {"http", "https"}:
        _invalid()
    if parsed.username is not None or parsed.password is not None:
        _invalid("Liên kết không được chứa thông tin đăng nhập")
    if port not in {None, 80, 443}:
        _invalid("Cổng mạng trong liên kết không được hỗ trợ")
    host = _normalized_hostname(parsed.hostname)
    if host not in _ALLOWED_HOSTS:
        _invalid()
    video_id = _extract_video_id(host, parsed.path, parsed.query)
    _ensure_global_dns(host)
    canonical_url = urlunsplit(
        ("https", "www.youtube.com", "/watch", urlencode({"v": video_id}), "")
    )
    return ValidatedSourceUrl(
        source_type="youtube",
        source_platform="YouTube",
        canonical_url=canonical_url,
        provider_id=video_id,
        host=host,
    )
