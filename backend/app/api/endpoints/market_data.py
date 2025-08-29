"""
市场数据API端点

提供市场数据的REST API接口，包括历史数据查询、实时数据获取等功能。
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import DataSourceException, DatabaseException
from app.models.market_data import (
    MarketDataResponse, MarketDataQuery, MarketDataStats
)
from app.services.market_data_service import MarketDataService

# 创建路由器
router = APIRouter()

# 创建市场数据服务实例
market_data_service = MarketDataService()


@router.get("/historical/{symbol}", response_model=List[MarketDataResponse])
async def get_historical_data(
    symbol: str,
    start_date: Optional[datetime] = Query(
        default=None,
        description="开始日期，格式：YYYY-MM-DD 或 YYYY-MM-DDTHH:MM:SS"
    ),
    end_date: Optional[datetime] = Query(
        default=None,
        description="结束日期，格式：YYYY-MM-DD 或 YYYY-MM-DDTHH:MM:SS"
    ),
    interval: str = Query(
        default="1d",
        description="数据间隔：1m, 5m, 15m, 30m, 1h, 1d, 1wk, 1mo",
        regex="^(1m|2m|5m|15m|30m|60m|90m|1h|1d|5d|1wk|1mo|3mo)$"
    ),
    provider: str = Query(
        default="yahoo",
        description="数据提供者：yahoo, alpha_vantage"
    ),
    force_refresh: bool = Query(
        default=False,
        description="是否强制刷新数据"
    ),
    db: AsyncSession = Depends(get_db)
):
    """
    获取历史市场数据
    
    - **symbol**: 股票代码（如：AAPL, MSFT, GOOGL）
    - **start_date**: 开始日期，默认为30天前
    - **end_date**: 结束日期，默认为今天
    - **interval**: 数据间隔，默认为1天
    - **provider**: 数据提供者，默认为yahoo
    - **force_refresh**: 是否强制从数据源刷新
    """
    try:
        # 设置默认日期范围
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        # 验证日期范围
        if start_date >= end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="开始日期必须早于结束日期"
            )
        
        # 限制查询范围（防止查询过大的数据集）
        max_days = 365 * 2  # 最多2年
        if (end_date - start_date).days > max_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"查询范围不能超过{max_days}天"
            )
        
        data = await market_data_service.get_historical_data(
            db=db,
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            interval=interval,
            provider_name=provider,
            force_refresh=force_refresh
        )
        
        return data
        
    except DataSourceException as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"数据源错误: {str(e)}"
        )
    except DatabaseException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"数据库错误: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"内部服务器错误: {str(e)}"
        )


@router.get("/realtime/{symbol}", response_model=Optional[MarketDataResponse])
async def get_real_time_data(
    symbol: str,
    provider: str = Query(
        default="yahoo",
        description="数据提供者：yahoo, alpha_vantage"
    )
):
    """
    获取实时市场数据
    
    - **symbol**: 股票代码（如：AAPL, MSFT, GOOGL）
    - **provider**: 数据提供者，默认为yahoo
    """
    try:
        data = await market_data_service.get_real_time_data(
            symbol=symbol,
            provider_name=provider
        )
        
        return data
        
    except DataSourceException as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"数据源错误: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"内部服务器错误: {str(e)}"
        )


@router.post("/batch/historical", response_model=Dict[str, List[MarketDataResponse]])
async def get_multiple_symbols_data(
    symbols: List[str],
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    interval: str = "1d",
    provider: str = "yahoo",
    db: AsyncSession = Depends(get_db)
):
    """
    批量获取多个股票的历史数据
    
    - **symbols**: 股票代码列表（最多50个）
    - **start_date**: 开始日期，默认为30天前
    - **end_date**: 结束日期，默认为今天
    - **interval**: 数据间隔，默认为1天
    - **provider**: 数据提供者，默认为yahoo
    """
    try:
        # 限制股票数量
        if len(symbols) > 50:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="一次最多只能查询50个股票"
            )
        
        # 设置默认日期范围
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        data = await market_data_service.get_multiple_symbols_data(
            db=db,
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            interval=interval,
            provider_name=provider
        )
        
        return data
        
    except DataSourceException as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"数据源错误: {str(e)}"
        )
    except DatabaseException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"数据库错误: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"内部服务器错误: {str(e)}"
        )


@router.get("/query", response_model=List[MarketDataResponse])
async def query_market_data(
    symbol: Optional[str] = Query(None, description="股票代码"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    limit: int = Query(100, description="返回条数限制", ge=1, le=10000),
    offset: int = Query(0, description="偏移量", ge=0),
    order_by: str = Query("timestamp", description="排序字段"),
    order_direction: str = Query("desc", description="排序方向", regex="^(asc|desc)$"),
    db: AsyncSession = Depends(get_db)
):
    """
    查询市场数据
    
    支持多种查询条件和排序方式的灵活数据查询接口。
    """
    try:
        query = MarketDataQuery(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset,
            order_by=order_by,
            order_direction=order_direction
        )
        
        data = await market_data_service.query_data(db=db, query=query)
        return data
        
    except DatabaseException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"数据库错误: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"内部服务器错误: {str(e)}"
        )


@router.get("/stats/{symbol}", response_model=Optional[MarketDataStats])
async def get_data_statistics(
    symbol: str,
    start_date: Optional[datetime] = Query(
        default=None,
        description="开始日期，默认为30天前"
    ),
    end_date: Optional[datetime] = Query(
        default=None,
        description="结束日期，默认为今天"
    ),
    db: AsyncSession = Depends(get_db)
):
    """
    获取市场数据统计信息
    
    - **symbol**: 股票代码
    - **start_date**: 统计开始日期
    - **end_date**: 统计结束日期
    
    返回包括平均价格、最高最低价、成交量、涨跌幅等统计信息。
    """
    try:
        # 设置默认日期范围
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        stats = await market_data_service.get_data_statistics(
            db=db,
            symbol=symbol,
            start_date=start_date,
            end_date=end_date
        )
        
        return stats
        
    except DatabaseException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"数据库错误: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"内部服务器错误: {str(e)}"
        )


@router.get("/providers", response_model=Dict[str, Any])
async def get_data_providers():
    """
    获取可用的数据提供者列表
    
    返回系统中配置的所有数据提供者及其状态信息。
    """
    try:
        providers_info = {}
        
        for name, provider in market_data_service.data_providers.items():
            # 执行健康检查
            is_healthy = await provider.health_check()
            
            providers_info[name] = {
                "name": provider.name,
                "config": {
                    "rate_limit": provider.config.rate_limit,
                    "timeout": provider.config.timeout,
                },
                "status": "healthy" if is_healthy else "unhealthy",
                "features": {
                    "historical_data": True,
                    "real_time_data": True,
                    "batch_request": True,
                    "company_info": hasattr(provider, 'get_company_info'),
                }
            }
        
        return {
            "providers": providers_info,
            "default_provider": "yahoo",
            "total_count": len(providers_info)
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取数据提供者信息失败: {str(e)}"
        )
