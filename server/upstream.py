"""上游网课 API 封装。key 只在这里注入，绝不下发给前端。"""

import httpx

from .config import settings

TIMEOUT = 10.0


class UpstreamError(Exception):
    pass


def _client() -> httpx.Client:
    return httpx.Client(base_url=settings.upstream_base, timeout=TIMEOUT)


def _check(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
    except ValueError as exc:
        raise UpstreamError(f"上游返回非 JSON：{resp.text[:200]}") from exc
    if not isinstance(data, dict):
        raise UpstreamError("上游返回格式异常")
    return data


def _base_params(act: str) -> dict:
    return {
        "act": act,
        "uid": settings.upstream_uid,
        "key": settings.upstream_key,
    }


def query_courses(platform: str, school: str, user: str, password: str) -> dict:
    """act=get：查询该账号下可下单的课程。"""
    params = {
        **_base_params("get"),
        "platform": platform,
        "school": school,
        "user": user,
        "pass": password,
    }
    with _client() as client:
        data = _check(client.get("/api.php", params=params))

    if data.get("code") != 0:
        raise UpstreamError(data.get("msg") or "查询失败")

    courses = []
    for key, value in data.items():
        if key.isdigit() and isinstance(value, dict):
            courses.append({"name": value.get("name", ""), "id": value.get("id", "")})
    courses.sort(key=lambda c: c["name"])
    return {"courses": courses, "userinfo": data.get("userinfo", "")}


def create_orders(
    platform: str,
    school: str,
    user: str,
    password: str,
    kcname: str,
    kcid: str,
    score: str = "",
    shichang: str = "",
) -> list[str]:
    """act=add：提交上游下单，返回上游订单 ID 列表。"""
    data = {
        **_base_params("add"),
        "platform": platform,
        "school": school,
        "user": user,
        "pass": password,
        "kcname": kcname,
    }
    if kcid:
        data["kcid"] = kcid
    if score:
        data["score"] = score
    if shichang:
        data["shichang"] = shichang

    with _client() as client:
        result = _check(client.post("/api.php", data=data))

    if result.get("code") != 0:
        raise UpstreamError(result.get("msg") or "下单失败")

    return [x.strip() for x in str(result.get("id", "")).split(",") if x.strip()]


def query_orders(username: str = "", order_id: str = "") -> list[dict]:
    """act=chadan：查询上游订单，成功码是 1。"""
    params = _base_params("chadan")
    if username:
        params["username"] = username
    if order_id:
        params["id"] = order_id

    with _client() as client:
        result = _check(client.get("/api.php", params=params))

    if result.get("code") != 1:
        raise UpstreamError(result.get("msg") or "查单失败")

    data = result.get("data")
    return data if isinstance(data, list) else []
