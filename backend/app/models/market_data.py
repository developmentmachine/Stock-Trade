"""
市场数据模型

定义市场数据的数据库模型和API模型，包括股票价格、成交量等信息。
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, validator
from sqlalchemy import Column, DateTime, Integer, Numeric, String, Index
from sqlalchemy.sql import func

from app.core.database import Base


class MarketDataDB(Base):
    """市场数据数据库模型"""
    
    __tablename__ = "market_data"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True, comment="股票代码")
    timestamp = Column(DateTime, nullable=False, index=True, comment="时间戳")
    open_price = Column(Numeric(10, 4), nullable=False, comment="开盘价")
    high_price = Column(Numeric(10, 4), nullable=False, comment="最高价")
    low_price = Column(Numeric(10, 4), nullable=False, comment="最低价")
    close_price = Column(Numeric(10, 4), nullable=False, comment="收盘价")
    volume = Column(Integer, nullable=False, comment="成交量")
    adjusted_close = Column(Numeric(10, 4), comment="调整收盘价")
    dividend_amount = Column(Numeric(10, 4), default=0, comment="分红金额")
    split_coefficient = Column(Numeric(8, 6), default=1, comment="拆股系数")
    created_at = Column(DateTime, default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), comment="更新时间")
    
    # 创建复合索引
    __table_args__ = (
        Index('idx_symbol_timestamp', 'symbol', 'timestamp'),
        Index('idx_timestamp_symbol', 'timestamp', 'symbol'),
    )


class MarketDataBase(BaseModel):
    """市场数据基础模型"""
    
    symbol: str = Field(..., description="股票代码", min_length=1, max_length=20)
    timestamp: datetime = Field(..., description="时间戳")
    open_price: Decimal = Field(..., description="开盘价", gt=0, decimal_places=4)
    high_price: Decimal = Field(..., description="最高价", gt=0, decimal_places=4)
    low_price: Decimal = Field(..., description="最低价", gt=0, decimal_places=4)
    close_price: Decimal = Field(..., description="收盘价", gt=0, decimal_places=4)
    volume: int = Field(..., description="成交量", ge=0)
    adjusted_close: Optional[Decimal] = Field(None, description="调整收盘价", decimal_places=4)
    dividend_amount: Decimal = Field(default=Decimal("0"), description="分红金额", decimal_places=4)
    split_coefficient: Decimal = Field(default=Decimal("1"), description="拆股系数", decimal_places=6)
    
    @validator("symbol")
    def validate_symbol(cls, v):
        """验证股票代码格式"""
        if not v or not v.strip():
            raise ValueError("股票代码不能为空")
        return v.upper().strip()
    
    @validator("high_price", "low_price", "close_price")
    def validate_prices(cls, v, values):
        """验证价格逻辑"""
        if "open_price" in values and "high_price" in values and "low_price" in values:
            open_price = values.get("open_price")
            high_price = values.get("high_price", v)
            low_price = values.get("low_price", v)
            
            if high_price < max(open_price, low_price):
                raise ValueError("最高价不能低于开盘价或最低价")
            if low_price > min(open_price, high_price):
                raise ValueError("最低价不能高于开盘价或最高价")
        
        return v
    
    class Config:
        from_attributes = True
        json_encoders = {
            Decimal: lambda v: float(v),
            datetime: lambda v: v.isoformat(),
        }


class MarketDataCreate(MarketDataBase):
    """创建市场数据请求模型"""
    pass


class MarketDataUpdate(BaseModel):
    """更新市场数据请求模型"""
    
    open_price: Optional[Decimal] = Field(None, description="开盘价", gt=0, decimal_places=4)
    high_price: Optional[Decimal] = Field(None, description="最高价", gt=0, decimal_places=4)
    low_price: Optional[Decimal] = Field(None, description="最低价", gt=0, decimal_places=4)
    close_price: Optional[Decimal] = Field(None, description="收盘价", gt=0, decimal_places=4)
    volume: Optional[int] = Field(None, description="成交量", ge=0)
    adjusted_close: Optional[Decimal] = Field(None, description="调整收盘价", decimal_places=4)
    dividend_amount: Optional[Decimal] = Field(None, description="分红金额", decimal_places=4)
    split_coefficient: Optional[Decimal] = Field(None, description="拆股系数", decimal_places=6)


class MarketDataResponse(MarketDataBase):
    """市场数据响应模型"""
    
    id: int = Field(..., description="数据ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class MarketDataQuery(BaseModel):
    """市场数据查询参数模型"""
    
    symbol: Optional[str] = Field(None, description="股票代码")
    start_date: Optional[datetime] = Field(None, description="开始日期")
    end_date: Optional[datetime] = Field(None, description="结束日期")
    limit: int = Field(default=100, description="返回条数限制", ge=1, le=10000)
    offset: int = Field(default=0, description="偏移量", ge=0)
    order_by: str = Field(default="timestamp", description="排序字段")
    order_direction: str = Field(default="desc", description="排序方向", regex="^(asc|desc)$")
    
    @validator("symbol")
    def validate_symbol(cls, v):
        """验证股票代码格式"""
        if v:
            return v.upper().strip()
        return v
    
    @validator("end_date")
    def validate_date_range(cls, v, values):
        """验证日期范围"""
        if v and "start_date" in values and values["start_date"]:
            if v <= values["start_date"]:
                raise ValueError("结束日期必须大于开始日期")
        return v


class MarketDataStats(BaseModel):
    """市场数据统计模型"""
    
    symbol: str = Field(..., description="股票代码")
    period_start: datetime = Field(..., description="统计期间开始")
    period_end: datetime = Field(..., description="统计期间结束")
    total_records: int = Field(..., description="总记录数")
    avg_price: Decimal = Field(..., description="平均价格", decimal_places=4)
    max_price: Decimal = Field(..., description="最高价格", decimal_places=4)
    min_price: Decimal = Field(..., description="最低价格", decimal_places=4)
    total_volume: int = Field(..., description="总成交量")
    avg_volume: Decimal = Field(..., description="平均成交量", decimal_places=2)
    price_change: Decimal = Field(..., description="价格变化", decimal_places=4)
    price_change_percent: Decimal = Field(..., description="价格变化百分比", decimal_places=4)
    volatility: Decimal = Field(..., description="波动率", decimal_places=6)
    
    class Config:
        json_encoders = {
            Decimal: lambda v: float(v),
            datetime: lambda v: v.isoformat(),
        }


# 类型别名
MarketData = MarketDataResponse
