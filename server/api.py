import random
import string
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select

from . import payment, upstream
from .config import settings
from .db import get_db
from .models import KVSetting, Order, Payment, Product
from .schemas import OrderCreate, PayRequest, ProductIn, QueryRequest, SettingsIn

router = APIRouter(prefix="/api")


# ---------- 工具 ----------


async def _product(db, product_id):
    product = await db.get(Product, product_id)
    if not product or not product.enabled:
        raise HTTPException(404, "商品不存在或已下架")
    return product


def _money(cents):
    return f"{cents / 100:.2f}"


def _new_order_id():
    suffix = "".join(random.choices(string.digits, k=6))
    return f"S{datetime.now():%Y%m%d%H%M%S}{suffix}"


def _check_course_names(courses):
    for c in courses:
        if not c.name.strip():
            raise HTTPException(400, "课程名称不能为空")
        if "," in c.name or "," in (c.id or ""):
            raise HTTPException(400, f"课程「{c.name}」含英文逗号，无法下单")


def _require_admin(pwd: str = Query(default="")):
    if not settings.admin_password or pwd != settings.admin_password:
        raise HTTPException(401, "密码错误")


def is_finished(item):
    """上游 status 可能是数字 2/3，也可能是「已完成」「已取消」这类文字。"""
    status = str(item.get("status", "")).strip()
    return status in ("2", "3") or "完成" in status or "取消" in status


# ---------- 订单流程（notify 也复用） ----------


def mark_paid(order):
    if order.status in ("paid", "submitted"):
        return
    order.status = "paid"
    order.paid_at = order.paid_at or datetime.now()


async def submit_upstream(db, order):
    """调上游 add。已 submitted 直接跳过；failed 不自动重试。"""
    if order.status != "paid":
        return
    names = ",".join(c["name"] for c in order.courses)
    ids = ",".join(c.get("id", "") for c in order.courses if c.get("id"))
    try:
        result = await upstream.create_orders(
            platform=order.platform_cid,
            school=order.school or "",
            user=order.account,
            password=order.password,
            kcname=names,
            kcid=ids,
        )
    except upstream.UpstreamError as exc:
        order.status = "failed"
        order.message = str(exc)[:255]
    else:
        # 原样保存上游返回
        order.upstream_add = result
        upstream_ids = [
            x.strip() for x in str(result.get("id", "")).split(",") if x.strip()
        ]
        if upstream.is_ok(result) and upstream_ids:
            order.status = "submitted"
            order.message = ""
            order.upstream_ids = upstream_ids
        else:
            order.status = "failed"
            order.message = str(result.get("msg") or "下单失败")[:255]
    await db.commit()


async def refresh_upstream(db, order):
    """从上游 chadan 同步本单的原始订单对象。"""
    local = order.upstream_orders or []
    if local and all(is_finished(i) for i in local):
        return
    if not order.upstream_ids:
        return

    wanted = {str(i) for i in order.upstream_ids}
    matched = []

    try:
        resp = await upstream.query_orders(username=order.account)
        items = resp.get("data")
        if isinstance(items, list):
            matched = [i for i in items if str(i.get("id")) in wanted]
    except upstream.UpstreamError:
        return

    if not matched:
        for oid in order.upstream_ids:
            try:
                resp = await upstream.query_orders(order_id=str(oid))
            except upstream.UpstreamError:
                continue
            items = resp.get("data")
            if isinstance(items, list):
                matched.extend(items)

    if matched:
        order.upstream_orders = matched
        await db.commit()


async def settle_if_paid(db, order):
    """兜底：回调没到时，主动查支付平台订单，已付则完成下单。"""
    if order.status != "unpaid":
        return
    record = (
        await db.scalars(
            select(Payment)
            .where(Payment.order_id == order.id)
            .order_by(Payment.id.desc())
            .limit(1)
        )
    ).first()
    if not record:
        return

    result = await payment.query_payment(record.out_trade_no)
    if str(result.get("code")) != "1" or str(result.get("status")) != "1":
        return
    if payment.money_cents(result.get("money")) != record.amount_cents:
        return

    record.status = "success"
    record.trade_no = str(result.get("trade_no", ""))
    record.paid_at = datetime.now()
    await db.commit()
    mark_paid(order)
    await db.commit()
    await submit_upstream(db, order)


# ---------- 前端接口 ----------


@router.get("/products")
async def list_products(db=Depends(get_db)):
    rows = (
        await db.scalars(
            select(Product).where(Product.enabled.is_(True)).order_by(Product.id.desc())
        )
    ).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "price_cents": p.price_cents,
            "price": _money(p.price_cents),
            "description": p.description,
        }
        for p in rows
    ]


@router.post("/query")
async def query_courses(req: QueryRequest, db=Depends(get_db)):
    """透传上游 act=get 的原始响应。"""
    product = await _product(db, req.product_id)
    try:
        return await upstream.query_courses(
            platform=product.platform_cid,
            school=req.school or "",
            user=req.account,
            password=req.password,
        )
    except upstream.UpstreamError as exc:
        raise HTTPException(502, str(exc))


@router.post("/orders")
async def create_order(req: OrderCreate, db=Depends(get_db)):
    product = await _product(db, req.product_id)
    if not req.courses:
        raise HTTPException(400, "请至少选择一门课程")
    _check_course_names(req.courses)

    order = Order(
        id=_new_order_id(),
        product_id=product.id,
        product_name=product.name,
        platform_cid=product.platform_cid,
        school=req.school,
        account=req.account,
        password=req.password,
        # 课程对象原样保存，不裁剪字段
        courses=[c.model_dump() for c in req.courses],
        amount_cents=product.price_cents * len(req.courses),
        status="unpaid",
        upstream_add={},
        upstream_ids=[],
        upstream_orders=[],
        message="",
    )
    db.add(order)
    await db.commit()
    return {
        "order_id": order.id,
        "amount_cents": order.amount_cents,
        "amount": _money(order.amount_cents),
        "status": order.status,
    }


@router.post("/orders/{order_id}/pay")
async def pay_order(order_id: str, req: PayRequest, db=Depends(get_db)):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    if order.status != "unpaid":
        raise HTTPException(400, "当前订单状态不可支付")

    out_trade_no = f"{order.id}-{int(datetime.now().timestamp())}{random.randint(100, 999)}"
    record = Payment(
        out_trade_no=out_trade_no,
        order_id=order.id,
        pay_type=req.pay_type,
        amount_cents=order.amount_cents,
        status="created",
        notify_raw={},
    )
    db.add(record)
    await db.commit()

    url = payment.build_pay_url(
        out_trade_no=out_trade_no,
        name=f"{order.product_name} - {order.account}",
        money=_money(order.amount_cents),
        pay_type=req.pay_type,
        param=order.id,
    )
    return {"pay_url": url}


@router.get("/orders/{order_id}")
async def get_order(order_id: str, db=Depends(get_db)):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    return await _sync_and_serialize(db, order)


# ---------- 查询订单（按单号或网课账号） ----------


@router.get("/lookup")
async def lookup_order(
    q: str = Query(min_length=1, description="本服务订单号或网课账号"),
    db=Depends(get_db),
):
    """按订单号或网课账号查本服务订单，查到后同步上游进度。

    只查本地库（order.id / order.account），一次返回匹配到的订单列表。
    没有记录就是没在本服务下过单，不请求上游。
    """
    key = q.strip()
    if not key:
        raise HTTPException(400, "请输入订单号或账号")

    # 一条 SQL 同时匹配主键 id 和账号，订单号命中的排在最前
    rows = (
        await db.scalars(
            select(Order)
            .where(or_(Order.id == key, Order.account == key))
            .order_by((Order.id == key).desc(), Order.created_at.desc())
        )
    ).all()
    if not rows:
        raise HTTPException(404, "没有该账号的订单")

    # 只同步第一单（订单号命中就是那一单，账号命中就是最新一单），
    # 其余用本地快照，点开某条时再单独同步
    items = [_serialize(row) for row in rows]
    items[0] = await _sync_and_serialize(db, rows[0])
    return {"orders": items}


def _serialize(order):
    return {
        "order_id": order.id,
        "product_name": order.product_name,
        "school": order.school,
        "account": order.account,
        "courses": order.courses,
        "amount_cents": order.amount_cents,
        "amount": _money(order.amount_cents),
        "status": order.status,
        "message": order.message,
        # 上游原始返回，原样透出
        "upstream_add": order.upstream_add or {},
        "upstream_orders": order.upstream_orders or [],
        "created_at": order.created_at,
    }


async def _sync_and_serialize(db, order):
    """同步上游进度并按原格式返回订单。终态订单不请求上游。"""
    if order.status == "unpaid":
        await settle_if_paid(db, order)
    if order.status == "submitted":
        await refresh_upstream(db, order)
    return _serialize(order)


# ---------- 后台接口 ----------


@router.get("/admin/products", dependencies=[Depends(_require_admin)])
async def admin_list(db=Depends(get_db)):
    rows = (await db.scalars(select(Product).order_by(Product.id.desc()))).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "platform_cid": p.platform_cid,
            "price_cents": p.price_cents,
            "description": p.description,
            "enabled": p.enabled,
        }
        for p in rows
    ]


@router.post("/admin/products", dependencies=[Depends(_require_admin)])
async def admin_create(req: ProductIn, db=Depends(get_db)):
    product = Product(**req.model_dump())
    db.add(product)
    await db.commit()
    return {"id": product.id}


@router.put("/admin/products/{product_id}", dependencies=[Depends(_require_admin)])
async def admin_update(product_id: int, req: ProductIn, db=Depends(get_db)):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "商品不存在")
    for key, value in req.model_dump().items():
        setattr(product, key, value)
    await db.commit()
    return {"ok": True}


@router.delete("/admin/products/{product_id}", dependencies=[Depends(_require_admin)])
async def admin_delete(product_id: int, db=Depends(get_db)):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "商品不存在")
    await db.delete(product)
    await db.commit()
    return {"ok": True}


# ---------- 后台订单 ----------


@router.get("/admin/orders", dependencies=[Depends(_require_admin)])
async def admin_orders(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    q: str = Query(default="", description="订单号 / 账号 / 学校 模糊匹配"),
    status: str = Query(default="", description="unpaid / paid / submitted / failed"),
    db=Depends(get_db),
):
    """后台订单列表：分页 + 关键字 + 状态筛选，只读本地库，不碰上游。"""
    conditions = []
    keyword = q.strip()
    if keyword:
        like = f"%{keyword}%"
        conditions.append(
            or_(Order.id.like(like), Order.account.like(like), Order.school.like(like))
        )
    if status:
        if status not in ("unpaid", "paid", "submitted", "failed"):
            raise HTTPException(400, "状态值无效")
        conditions.append(Order.status == status)

    total = (
        await db.scalar(select(func.count()).select_from(Order).where(*conditions))
    ) or 0

    rows = (
        await db.scalars(
            select(Order)
            .where(*conditions)
            .order_by(Order.created_at.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
    ).all()

    return {
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, (total + size - 1) // size),
        "items": [
            {
                **_serialize(o),
                "platform_cid": o.platform_cid,
                "paid_at": o.paid_at,
                "updated_at": o.updated_at,
            }
            for o in rows
        ],
    }


@router.get("/admin/orders/{order_id}", dependencies=[Depends(_require_admin)])
async def admin_order_detail(order_id: str, db=Depends(get_db)):
    """后台订单详情：本地快照，可选同步上游由前端另行调用 /api/orders/{id}。"""
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    return {
        **_serialize(order),
        "platform_cid": order.platform_cid,
        "password": order.password,
        "paid_at": order.paid_at,
        "updated_at": order.updated_at,
    }


# ---------- 设置（kv_settings） ----------


async def _read_settings(db) -> dict:
    rows = (await db.scalars(select(KVSetting))).all()
    kv = {row.key: row.value for row in rows}
    return {
        "announcement": kv.get("announcement", ""),
        "announcement_enabled": kv.get("announcement_enabled", "1") != "0",
    }


async def _write_setting(db, key: str, value: str):
    row = await db.get(KVSetting, key)
    if row:
        row.value = value
    else:
        db.add(KVSetting(key=key, value=value))


@router.get("/settings")
async def public_settings(db=Depends(get_db)):
    """前台读取公告等公开设置。"""
    data = await _read_settings(db)
    return {
        "announcement": data["announcement"],
        "announcement_enabled": data["announcement_enabled"],
    }


@router.get("/admin/settings", dependencies=[Depends(_require_admin)])
async def admin_get_settings(db=Depends(get_db)):
    return await _read_settings(db)


@router.put("/admin/settings", dependencies=[Depends(_require_admin)])
async def admin_update_settings(req: SettingsIn, db=Depends(get_db)):
    await _write_setting(db, "announcement", req.announcement.strip())
    await _write_setting(db, "announcement_enabled", "1" if req.announcement_enabled else "0")
    await db.commit()
    return await _read_settings(db)
