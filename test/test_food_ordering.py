import json
import os
import sys
import types
import unittest
from unittest import mock

try:
    import boto3  # noqa: F401
except ImportError:
    sys.modules["boto3"] = types.ModuleType("boto3")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambdas"))
os.environ["ADMIN_TOKEN"] = "secret-token-123"
import food_ordering as app  # noqa: E402


def call(method, path, body=None, token=None):
    res = app.lambda_handler({
        "rawPath": path, "headers": {"x-admin-token": token} if token else {},
        "body": json.dumps(body) if body is not None else None,
        "requestContext": {"http": {"method": method}}}, None)
    return res["statusCode"], res["body"]


class Tests(unittest.TestCase):
    def test_page_is_served(self):
        self.assertEqual(call("GET", "/")[0], 200)

    def test_admin_routes_need_token(self):
        for method, path in (("GET", "/api/orders"), ("POST", "/api/progress"), ("POST", "/api/menu")):
            with mock.patch.object(app, "table"):  # no real database in unit tests
                self.assertEqual(call(method, path, {})[0], 401, path)

    def test_orders_are_private(self):
        with mock.patch.object(app, "table"):
            self.assertEqual(call("GET", "/api/orders")[0], 401)


if __name__ == "__main__":
    unittest.main()
