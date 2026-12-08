from pydantic import BaseModel, Field


class Course(BaseModel):
    name: str
    id: str = ""


class QueryRequest(BaseModel):
    product_id: int
    school: str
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
