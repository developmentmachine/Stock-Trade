"""
API 主路由

汇总所有API路由，提供统一的API入口。
"""

from fastapi import APIRouter

from app.api.endpoints import market_data

# 创建主API路由
api_router = APIRouter()

# 包含各个模块的路由
api_router.include_router(
    market_data.router,
    prefix="/market-data",
    tags=["市场数据"]
)
