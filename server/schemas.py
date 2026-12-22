from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Course(BaseModel):
    """课程对象原样保留上游字段（name、id、kcjs 等），不做裁剪。"""

    model_config = ConfigDict(extra="allow")

    name: str
    id: str = ""


class QueryRequest(BaseModel):
    product_id: int
    school: Optional[str] = ""
    account: str
    password: str


class OrderCreate(QueryRequest):
    courses: list[Course]


class PayRequest(BaseModel):
    pay_type: str = ""


class ProductIn(BaseModel):
    name: str
    platform_cid: str
    price_cents: int = Field(ge=0)
    description: str = ""
    enabled: bool = True


class SettingsIn(BaseModel):
    """后台设置：扁平 KV，双方都只认识已知键，未知键忽略。"""

    announcement: str = ""
    announcement_enabled: bool = True
