"""Hai handler cho cùng một use-case POST /orders."""
import itertools

_ids = itertools.count(1001)


def v1_create_order(body):
    # v1: total là số nguyên VND, không có currency
    items = body.get("items", [])
    total = sum(i.get("price", 0) * i.get("qty", 1) for i in items)
    return {"order_id": next(_ids), "total": total}


def v2_create_order(body):
    # v2: total là object {amount, currency}, trả thêm status
    items = body.get("items", [])
    total = sum(i.get("price", 0) * i.get("qty", 1) for i in items)
    return {"id": f"ord_{next(_ids)}", "status": "pending",
            "total": {"amount": total, "currency": body.get("currency", "VND")}}
