"""Decorator @deprecate_at — RFC 8594 Sunset header.

Trước ngày sunset: response bình thường + Sunset, Deprecation: true, Link.
Sau ngày sunset:   410 Gone, chỉ đường sang version mới.
Mỗi lần gọi đều log warning để đo xem còn ai dùng version cũ.
"""
import logging
from datetime import datetime, timezone
from email.utils import format_datetime
from functools import wraps

from flask import jsonify, request

log = logging.getLogger("sunset")


def http_date(dt):
    return format_datetime(dt.astimezone(timezone.utc), usegmt=True)


def _utcnow():
    return datetime.now(timezone.utc)


def deprecate_at(sunset_date, replacement=None, now=_utcnow):
    def wrap(fn):
        @wraps(fn)
        def inner(*a, **kw):
            log.warning("deprecated_call %s %s", request.path, request.remote_addr)
            if now() >= sunset_date:
                r = jsonify(error="gone", sunset=http_date(sunset_date),
                            use_instead=replacement)
                r.status_code = 410
            else:
                result = fn(*a, **kw)
                body, status = result if isinstance(result, tuple) else (result, 200)
                r = jsonify(body)
                r.status_code = status
                r.headers["Deprecation"] = "true"
            r.headers["Sunset"] = http_date(sunset_date)
            if replacement:
                r.headers["Link"] = f'<{replacement}>; rel="successor-version"'
            return r
        return inner
    return wrap
