import random
import string
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import payment, upstream
from .config import settings
from .db import get_db
from .models import Order, Payment, Product
from .schemas import OrderCreate, PayRequest, ProductIn, QueryRequest

router = APIRouter(prefix="/api")


# ---------- 工具 ----------


def _product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product or not product.enabled:
        raise HTTPException(404, "商品不存在或已下架")
    return product


def _money(cents: int) -> str:
    return f"{cents / 100:.2f}"


def _new_order_id() -> str:
    suffix = "".join(random.choices(string.digits, k=6))
    return f"S{datetime.now():%Y%m%d%H%M%S}{suffix}"


def _check_course_names(courses: list) -> None:
    for c in courses:
        if not c.name.strip():
            raise HTTPException(400, "课程名称不能为空")
        if "," in c.name or "," in (c.id or ""):
            raise HTTPException(400, f"课程「{c.name}」含英文逗号，无法下单")


def _require_admin(pwd: str = Query(default="")) -> None:
    if not settings.admin_password or pwd != settings.admin_password:
        raise HTTPException(401, "密码错误")


# ---------- 订单流程（notify 也复用） ----------


def mark_paid(order: Order) -> None:
    if order.status in ("paid", "submitted"):
        return
    order.status = "paid"
    order.paid_at = order.paid_at or datetime.now()


def submit_upstream(db: Session, order: Order) -> None:
    """调上游 add。已 submitted 直接跳过；failed 不自动重试。"""
    if order.status != "paid":
        return
    names = ",".join(c["name"] for c in order.courses)
    ids = ",".join(c.get("id", "") for c in order.courses if c.get("id"))
    try:
        upstream_ids = upstream.create_orders(
            platform=order.platform_cid,
            school=order.school,
            user=order.account,
            password=order.password,
            kcname=names,
            kcid=ids,
        )
    except upstream.UpstreamError as exc:
        order.status = "failed"
        order.message = str(exc)[:255]
    else:
        order.status = "submitted"
        order.message = ""
        order.upstream_orders = [
            {
                "id": uid,
                "kcname": order.courses[i]["name"] if i < len(order.courses) else "",
                "status": "",
                "process": "",
                "remarks": "",
                "raw": {},
            }
            for i, uid in enumerate(upstream_ids)
        ]
    db.commit()


def refresh_upstream(db: Session, order: Order) -> None:
    """从上游 chadan 同步订单快照。"""
    local = order.upstream_orders or []
    if local and all(str(i.get("status")) in ("2", "3") for i in local):
        return

    try:
        remote = upstream.query_orders(username=order.account)
    except upstream.UpstreamError:
        return

    by_id = {str(item.get("id")): item for item in remote}
    updated = []
    changed = False
    for entry in local:
        item = by_id.get(str(entry.get("id")))
        if not item:
            updated.append(entry)
            continue
        changed = True
        updated.append(
            {
                **entry,
                "kcname": item.get("kcname", entry.get("kcname", "")),
                "status": str(item.get("status", "")),
                "process": item.get("process", ""),
                "remarks": item.get("remarks", ""),
                "raw": item,
            }
        )
    if changed:
        order.upstream_orders = updated
        db.commit()


def settle_if_paid(db: Session, order: Order) -> None:
    """兜底：回调没到时，主动查支付平台订单，已付则完成下单。"""
    if order.status != "unpaid":
        return
    record = db.scalars(
        select(Payment)
        .where(Payment.order_id == order.id)
        .order_by(Payment.id.desc())
        .limit(1)
    ).first()
    if not record:
        return

    result = payment.query_payment(record.out_trade_no)
    if result.get("code") != 1 or result.get("status") != 1:
        return
    try:
        paid_money = round(float(result.get("money", "0")), 2)
    except (TypeError, ValueError):
        return
    if int(paid_money * 100) != record.amount_cents:
        return

    record.status = "success"
    record.trade_no = str(result.get("trade_no", ""))
    record.paid_at = datetime.now()
    db.commit()
    mark_paid(order)
    db.commit()
    submit_upstream(db, order)


# ---------- 前端接口 ----------


@router.get("/products")
def list_products(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Product).where(Product.enabled.is_(True)).order_by(Product.id.desc())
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
def query_courses(req: QueryRequest, db: Session = Depends(get_db)):
    product = _product(db, req.product_id)
    try:
        return upstream.query_courses(
            platform=product.platform_cid,
            school=req.school,
            user=req.account,
            password=req.password,
        )
    except upstream.UpstreamError as exc:
        raise HTTPException(400, str(exc))


@router.post("/orders")
def create_order(req: OrderCreate, db: Session = Depends(get_db)):
    product = _product(db, req.product_id)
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
        courses=[c.model_dump() for c in req.courses],
        amount_cents=product.price_cents * len(req.courses),
        status="unpaid",
        upstream_orders=[],
        message="",
    )
    db.add(order)
    db.commit()
    return {
        "order_id": order.id,
        "amount_cents": order.amount_cents,
        "amount": _money(order.amount_cents),
        "status": order.status,
    }


@router.post("/orders/{order_id}/pay")
def pay_order(order_id: str, req: PayRequest, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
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
    db.commit()

    url = payment.build_pay_url(
        out_trade_no=out_trade_no,
        name=f"{order.product_name} - {order.account}",
        money=_money(order.amount_cents),
        pay_type=req.pay_type,
        param=order.id,
    )
    return {"pay_url": url}


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "订单不存在")

    if order.status == "unpaid":
        settle_if_paid(db, order)
    if order.status == "submitted":
        refresh_upstream(db, order)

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
        "upstream_orders": order.upstream_orders,
        "created_at": order.created_at,
    }


# ---------- 后台接口 ----------


@router.get("/admin/products", dependencies=[Depends(_require_admin)])
def admin_list(db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).order_by(Product.id.desc())).all()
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
def admin_create(req: ProductIn, db: Session = Depends(get_db)):
    product = Product(**req.model_dump())
    db.add(product)
    db.commit()
    return {"id": product.id}


@router.put("/admin/products/{product_id}", dependencies=[Depends(_require_admin)])
def admin_update(product_id: int, req: ProductIn, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "商品不存在")
    for key, value in req.model_dump().items():
        setattr(product, key, value)
    db.commit()
    return {"ok": True}


@router.delete("/admin/products/{product_id}", dependencies=[Depends(_require_admin)])
def admin_delete(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "商品不存在")
    db.delete(product)
    db.commit()
    return {"ok": True}
