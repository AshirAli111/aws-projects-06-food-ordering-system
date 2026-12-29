"""Food Ordering Lambda."""
import base64
import hmac
import json
import logging
import os
import re
import secrets
import time
import urllib.parse

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)
_tables = {}


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def table(env):
    if env not in _tables:
        _tables[env] = boto3.resource("dynamodb").Table(os.environ[env])
    return _tables[env]


def scan(t):
    resp = t.scan()
    items = resp["Items"]
    while "LastEvaluatedKey" in resp:
        resp = t.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items.extend(resp["Items"])
    return items


def check_admin(event):
    supplied = (event.get("headers") or {}).get("x-admin-token", "")
    if not hmac.compare_digest(supplied.encode(), os.environ["ADMIN_TOKEN"].encode()):
        raise ApiError(401, "Invalid or missing admin token")


def json_body(event):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise ApiError(400, "Body must be valid JSON")
    if not isinstance(data, dict):
        raise ApiError(400, "Body must be a JSON object")
    return data


def text(data, field, maximum=80):
    value = str(data.get(field, "")).strip()
    if not value or len(value) > maximum:
        raise ApiError(400, f"'{field}' is required (max {maximum} characters)")
    return value


def respond(status, body, content_type="application/json"):
    return {
        "statusCode": status,
        "headers": {"Content-Type": content_type, "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff"},
        "body": body if isinstance(body, str) else json.dumps(body),
    }

STAGES = ("Preparing", "Out for delivery", "Delivered", "Cancelled")


def route(event, method, path):
    menu, orders = table("MENU_TABLE_NAME"), table("ORDERS_TABLE_NAME")
    if method == "GET" and path == "/api/menu":
        rows = [{**m, "price": int(m["price"])} for m in scan(menu)]
        return respond(200, {"menu": sorted(rows, key=lambda m: m["name"])})
    if method == "POST" and path == "/api/orders":
        data = json_body(event)
        dish = menu.get_item(Key={"id": text(data, "dishId", 40)}).get("Item")
        if not dish:
            raise ApiError(404, "Dish not found")
        qty = text(data, "quantity", 2)
        if not qty.isdigit() or not 1 <= int(qty) <= 20:
            raise ApiError(400, "Quantity must be 1-20")
        # The total is calculated from the stored price, never from the browser.
        item = {"code": secrets.token_hex(5).upper(), "dish": dish["name"], "quantity": int(qty),
                "total": int(dish["price"]) * int(qty), "customer": text(data, "customer"),
                "address": text(data, "address", 200), "status": "Received"}
        orders.put_item(Item=item)
        return respond(200, {"code": item["code"], "total": item["total"]})
    if method == "GET" and path.startswith("/api/status/"):
        order = orders.get_item(Key={"code": path.rsplit("/", 1)[1].upper()}).get("Item")
        if not order:
            raise ApiError(404, "Order not found")
        return respond(200, {"status": order["status"]})
    check_admin(event)
    if method == "GET" and path == "/api/orders":
        rows = [{**o, "quantity": int(o["quantity"]), "total": int(o["total"])} for o in scan(orders)]
        return respond(200, {"orders": rows})
    if method == "POST" and path == "/api/progress":
        data = json_body(event)
        order = orders.get_item(Key={"code": text(data, "code", 20).upper()}).get("Item")
        if not order or data.get("status") not in STAGES:
            raise ApiError(400, "Unknown order or status")
        orders.put_item(Item={**order, "status": data["status"]})
        return respond(200, {"updated": True})
    if method == "POST" and path == "/api/menu":
        data = json_body(event)
        price = text(data, "price", 6)
        if not price.isdigit():
            raise ApiError(400, "Price must be a whole number")
        menu.put_item(Item={"id": secrets.token_hex(4), "name": text(data, "name"), "price": int(price)})
        return respond(200, {"saved": True})

    if method == "DELETE" and path.startswith("/api/menu/"):
        check_admin(event)
        table("MENU_TABLE_NAME").delete_item(Key={"id": path.rsplit("/", 1)[1]})
        return respond(200, {"deleted": True})
    raise ApiError(404, "Not found")


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    logger.info("Request: %s %s", method, path)
    try:
        if method == "GET" and path == "/":
            with open(os.path.join(os.path.dirname(__file__), "dashboard.html"), encoding="utf-8") as f:
                return respond(200, f.read(), "text/html; charset=utf-8")
        if method == "GET" and path == "/api/session":
            check_admin(event)
            return respond(200, {"admin": True})
        return route(event, method, path)
    except ApiError as exc:
        return respond(exc.status, {"error": str(exc)})
