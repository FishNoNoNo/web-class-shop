from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from sqlalchemy import select

from . import payment
from .api import mark_paid, submit_upstream
from .db import get_db
from .models import Order, Payment

router = APIRouter(prefix="/pay")


@router.get("/notify", response_class=PlainTextResponse)
async def notify(request: Request, db=Depends(get_db)):
    params = dict(request.query_params)

    if not payment.verify_callback(params):
        return PlainTextResponse("fail", status_code=400)
    if params.get("trade_status") != "TRADE_SUCCESS":
        return PlainTextResponse("fail", status_code=400)

    out_trade_no = params.get("out_trade_no", "")
    record = (
        await db.scalars(select(Payment).where(Payment.out_trade_no == out_trade_no))
    ).first()
    if not record:
        return PlainTextResponse("fail", status_code=404)

    order = await db.get(Order, record.order_id)
    if not order:
        return PlainTextResponse("fail", status_code=404)

    if record.status != "success":
        if payment.money_cents(params.get("money")) != record.amount_cents:
            return PlainTextResponse("fail", status_code=400)

        record.status = "success"
        record.trade_no = params.get("trade_no", "")
        record.paid_at = datetime.now()
        record.notify_raw = params
        await db.commit()

    # 支付已确认但订单还没推进（首次回调，或上次进程在两步之间中断）
    if order.status == "unpaid":
        mark_paid(order)
        await db.commit()

    # 已 submitted / failed 时 submit_upstream 内部会跳过
    await submit_upstream(db, order)
    return PlainTextResponse("success")


@router.get("/return")
async def return_page(request: Request, db=Depends(get_db)):
    out_trade_no = request.query_params.get("out_trade_no", "")
    order_id = request.query_params.get("param", "")
    if not order_id and out_trade_no:
        record = (
            await db.scalars(select(Payment).where(Payment.out_trade_no == out_trade_no))
        ).first()
        if record:
            order_id = record.order_id
    if not order_id:
        return RedirectResponse("/result.html")
    return RedirectResponse(f"/result.html?order={order_id}")
