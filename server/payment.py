"""聚合支付：MD5 签名、生成跳转链接、验证回调。"""

import hashlib
from urllib.parse import urlencode

import httpx

from .config import settings


def sign(params):
    """按文档：key 字典序，去掉 sign/sign_type/空值，拼 a=b&c=d 后接 KEY，MD5 小写。"""
    items = [
        (k, str(v))
        for k, v in params.items()
        if k not in ("sign", "sign_type") and v not in (None, "")
    ]
    items.sort(key=lambda kv: kv[0])
    raw = "&".join(f"{k}={v}" for k, v in items) + settings.pay_key
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def build_pay_url(out_trade_no, name, money, pay_type, param=""):
    params = {
        "pid": settings.pay_pid,
        "out_trade_no": out_trade_no,
        "notify_url": f"{settings.public_base_url}/pay/notify",
        "return_url": f"{settings.public_base_url}/pay/return",
        "name": name,
        "money": money,
        "param": param,
        "sign_type": "MD5",
    }
    # 不传 type 网关就跳收银台，支付方式由网关页选择，本项目不指定
    if pay_type:
        params["type"] = pay_type
    params["sign"] = sign(params)
    return f"{settings.pay_base}/submit.php?{urlencode(params)}"


def verify_callback(params):
    given = str(params.get("sign", "")).lower()
    return bool(given) and given == sign(params)


async def query_payment(out_trade_no):
    """支付平台查单，用于回调不通时的兜底。返回 status=1 表示已支付。"""
    url = f"{settings.pay_base}/api.php"
    params = {
        "act": "order",
        "pid": settings.pay_pid,
        "key": settings.pay_key,
        "out_trade_no": out_trade_no,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params)
            data = resp.json()
    except (httpx.HTTPError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def money_cents(value):
    """把上游/支付平台的金额字符串转成分，避免浮点误差。"""
    try:
        yuan, _, fen = str(value).strip().partition(".")
        return int(yuan or "0") * 100 + int((fen + "00")[:2])
    except ValueError:
        return None
