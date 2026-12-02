"""Blue-Green routing 3 tầng: cohort header -> allow-list account -> hash bucket %."""
import hashlib
import logging
import os

from flask import request

from handlers import v1_create_order, v2_create_order

# Config: "flip" V2_PERCENT qua env/dashboard: 0 -> 5 -> 25 -> 100
V2_PERCENT = int(os.environ.get("V2_PERCENT", "5"))
V2_COHORTS = {"beta", "internal"}
V2_FORCE_ACCOUNTS = {"acct_42", "acct_99"}

log = logging.getLogger("gateway")


def bucket(account_id: str) -> int:
    """Bucket 0..99 deterministic: cùng account luôn rơi vào cùng bucket."""
    return int(hashlib.md5(account_id.encode()).hexdigest(), 16) % 100


def route_to_v2(body):
    # 1. Cohort tường minh có ưu tiên cao nhất
    cohort = request.headers.get("X-Cohort", "").lower()
    if cohort in V2_COHORTS:
        return True, "cohort"
    # 2. Account nằm trong allow-list
    acct = body.get("account_id", "")
    if acct in V2_FORCE_ACCOUNTS:
        return True, "allow-list"
    # 3. Bucket theo phần trăm
    if V2_PERCENT <= 0:
        return False, "percent=0"
    return bucket(acct) < V2_PERCENT, f"bucket={bucket(acct)}<{V2_PERCENT}?"


def dispatch(body):
    to_v2, reason = route_to_v2(body)
    which = "v2" if to_v2 else "v1"
    log.info("route account=%s -> %s (%s)", body.get("account_id"), which, reason)
    handler = v2_create_order if to_v2 else v1_create_order
    return which, handler(body)
