"""本地冒烟测试：桩掉上游与支付平台，进程内跑完整流程。

用法：.venv/Scripts/python.exe scripts/smoke.py
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP_DB = Path(tempfile.gettempdir()) / "shop_smoke.db"
if TMP_DB.exists():
    TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB.as_posix()}"
os.environ["PAY_PID"] = "1001"
os.environ["PAY_KEY"] = "testkey"

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from server import payment, upstream  # noqa: E402
from app import app  # noqa: E402

state = {"uploads": 0}


def step(name: str) -> None:
    print(f"\n=== {name} ===")


upstream.query_courses = lambda **kw: {
    "courses": [{"name": "大学英语", "id": "1001"}, {"name": "高等数学", "id": "1002"}],
    "userinfo": "测试大学 张三 testuser",
}


def fake_create_orders(**kw):
    state["uploads"] += 1
    assert kw["kcname"] == "大学英语"
    assert kw["kcid"] == "1001"
    return ["U10001"]


upstream.create_orders = fake_create_orders

upstream.query_orders = lambda **kw: [
    {
        "id": "U10001",
        "kcname": "大学英语",
        "status": "1",
        "process": "学习中",
        "remarks": "",
    }
]

payment.query_payment = lambda out_trade_no: {
    "code": 1,
    "status": 1,
    "money": "5.00",
    "trade_no": "P999",
}


def main() -> None:
    with TestClient(app) as client:
        step("新增商品")
        r = client.post(
            "/api/admin/products",
            params={"pwd": "admin"},
            json={
                "name": "测试平台",
                "platform_cid": "123",
                "price_cents": 500,
                "description": "测试用",
                "enabled": True,
            },
        )
        print(r.status_code, r.json())
        product_id = r.json()["id"]

        step("密码错误")
        print(client.get("/api/admin/products", params={"pwd": "bad"}).status_code)

        step("商品列表")
        products = client.get("/api/products").json()
        print(products)
        assert products[0]["name"] == "测试平台"

        step("查询课程")
        r = client.post(
            "/api/query",
            json={"product_id": product_id, "school": "测试大学", "account": "testuser", "password": "pw"},
        )
        print(r.status_code, r.json())

        step("下单")
        r = client.post(
            "/api/orders",
            json={
                "product_id": product_id,
                "school": "测试大学",
                "account": "testuser",
                "password": "pw",
                "courses": [{"name": "大学英语", "id": "1001"}],
            },
        )
        print(r.status_code, r.json())
        order_id = r.json()["order_id"]
        assert r.json()["amount_cents"] == 500

        step("查单（未支付，无支付记录 → 不查平台）")
        print(client.get(f"/api/orders/{order_id}").json())

        step("发起支付")
        r = client.post(f"/api/orders/{order_id}/pay", json={"pay_type": "alipay"})
        pay_url = r.json()["pay_url"]
        print(pay_url)
        query = dict(httpx.URL(pay_url).params)
        assert payment.verify_callback(query), "签名校验失败"

        step("坏签名回调")
        bad = dict(query, trade_status="TRADE_SUCCESS", sign="deadbeef")
        r = client.get("/pay/notify", params=bad)
        print(r.status_code, r.text)
        assert r.status_code == 400

        step("正常回调")
        callback = {
            "pid": query["pid"],
            "trade_no": "P999",
            "out_trade_no": query["out_trade_no"],
            "type": "alipay",
            "name": query["name"],
            "money": query["money"],
            "trade_status": "TRADE_SUCCESS",
            "param": order_id,
            "sign_type": "MD5",
        }
        callback["sign"] = payment.sign(callback)
        r = client.get("/pay/notify", params=callback)
        print(r.status_code, r.text)
        assert r.text == "success"
        assert state["uploads"] == 1

        step("重复回调（幂等，不再 add）")
        r = client.get("/pay/notify", params=callback)
        print(r.status_code, r.text)
        assert state["uploads"] == 1

        step("查单（已提交，同步上游）")
        order = client.get(f"/api/orders/{order_id}").json()
        print(order)
        assert order["status"] == "submitted"
        assert order["upstream_orders"][0]["process"] == "学习中"

        step("return 跳转")
        r = client.get(
            "/pay/return",
            params={"out_trade_no": query["out_trade_no"], "param": order_id},
            follow_redirects=False,
        )
        print(r.status_code, r.headers.get("location"))

        step("兜底：回调丢失，查单触发支付平台核对")
        r = client.post(
            "/api/orders",
            json={
                "product_id": product_id,
                "school": "测试大学",
                "account": "testuser",
                "password": "pw",
                "courses": [{"name": "大学英语", "id": "1001"}],
            },
        )
        order_id2 = r.json()["order_id"]
        client.post(f"/api/orders/{order_id2}/pay", json={"pay_type": "alipay"})
        order2 = client.get(f"/api/orders/{order_id2}").json()
        print(order2["status"])
        assert order2["status"] == "submitted"
        assert state["uploads"] == 2

        step("静态页")
        for page in ["/", "/result.html", "/admin.html"]:
            print(page, client.get(page).status_code)

    print("\n全部通过")


if __name__ == "__main__":
    main()
