"""上游网课 API 封装。key 只在这里注入，绝不下发给前端。

业务结果（查询、下单、查单）一律原样返回上游 JSON，不在这里整理格式。
"""

import httpx

from .config import settings

TIMEOUT = 15.0


class UpstreamError(Exception):
    """网络或返回格式问题，业务失败不算。"""


def code_of(data):
    """上游 code 可能是 0、0.0、"0"、"1"、"200" 等，统一转成 int，解析失败返回 None。"""
    try:
        return int(float(str(data.get("code", "")).strip()))
    except (TypeError, ValueError):
        return None


def is_ok(data):
    """各接口成功码不一致（0 / 1 / 200 都见过），失败统一是负数。"""
    code = code_of(data)
    return code is not None and code >= 0


def _client():
    return httpx.AsyncClient(
        base_url=settings.upstream_base,
        timeout=TIMEOUT,
        follow_redirects=True,
    )


async def _call(act, with_auth=True, **params):
    query = {"act": act, **params}
    if with_auth:
        query["uid"] = settings.upstream_uid
        query["key"] = settings.upstream_key

    try:
        async with _client() as client:
            resp = await client.get("/api.php", params=query)
    except httpx.HTTPError as exc:
        raise UpstreamError(f"请求上游失败：{exc}") from exc

    try:
        data = resp.json()
    except ValueError as exc:
        raise UpstreamError(f"上游返回非 JSON（HTTP {resp.status_code}）：{resp.text[:200]}") from exc
    if not isinstance(data, dict):
        raise UpstreamError("上游返回格式异常")
    return data


async def query_courses(platform, school, user, password):
    """act=get：原样返回上游响应。"""
    return await _call(
        "get",
        platform=platform,
        school=school if school else " ",
        user=user,
        **{"pass": password},
    )


async def create_orders(platform, school, user, password, kcname, kcid="", score="", shichang=""):
    """act=add：原样返回上游响应（id 为逗号分隔的上游订单号）。"""
    params = {
        "platform": platform,
        "school": school if school else " ",
        "user": user,
        "pass": password,
        "kcname": kcname,
    }
    if kcid:
        params["kcid"] = kcid
    if score:
        params["score"] = score
    if shichang:
        params["shichang"] = shichang
    return await _call("add", **params)


async def query_orders(username="", order_id=""):
    """act=chadan：原样返回上游响应（data 为订单数组）。"""
    params = {}
    if username:
        params["username"] = username
    if order_id:
        params["id"] = order_id
    if not params:
        raise UpstreamError("查单需要 username 或 id")
    return await _call("chadan", with_auth=False, **params)
