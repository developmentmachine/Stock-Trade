"""
市场数据服务

提供市场数据的获取、存储、查询和管理功能。
整合多个数据提供者，提供统一的数据访问接口。
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import asyncio

from sqlalchemy import select, and_, func, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DataSourceException, DatabaseException
from app.core.logging import LoggerMixin
from app.core.redis import get_cache
from app.models.market_data import (
    MarketDataDB, MarketDataCreate, MarketDataResponse, 
    MarketDataQuery, MarketDataStats
)
from app.services.data_providers.yahoo_finance import YahooFinanceProvider
from app.services.data_providers.base import DataProviderConfig


class MarketDataService(LoggerMixin):
    """
    市场数据服务
    
    负责协调数据提供者、数据存储和缓存，提供高级的数据获取和管理功能。
    """
    
    def __init__(self):
        self.cache = get_cache()
        self.data_providers = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """初始化数据提供者"""
        # Yahoo Finance 提供者
        yahoo_config = DataProviderConfig(
            name="yahoo_finance",
            rate_limit=2000,
            timeout=30,
        )
        self.data_providers["yahoo"] = YahooFinanceProvider(yahoo_config)
        
        # 可以添加更多数据提供者
        # self.data_providers["alpha_vantage"] = AlphaVantageProvider(alpha_config)
    
    async def get_provider(self, provider_name: str = "yahoo"):
        """获取数据提供者实例"""
        if provider_name not in self.data_providers:
            raise DataSourceException(f"未知的数据提供者: {provider_name}", provider_name)
        
        provider = self.data_providers[provider_name]
        if not hasattr(provider, '_initialized'):
            await provider.initialize()
            provider._initialized = True
        
        return provider
    
    async def get_historical_data(
        self,
        db: AsyncSession,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
        provider_name: str = "yahoo",
        use_cache: bool = True,
        force_refresh: bool = False
    ) -> List[MarketDataResponse]:
        """
        获取历史市场数据
        
        Args:
            db: 数据库会话
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            interval: 数据间隔
            provider_name: 数据提供者名称
            use_cache: 是否使用缓存
            force_refresh: 是否强制刷新数据
            
        Returns:
            历史市场数据列表
        """
        symbol = symbol.upper()
        cache_key = f"market_data:{symbol}:{start_date.date()}:{end_date.date()}:{interval}"
        
        # 检查缓存
        if use_cache and not force_refresh:
            cached_data = await self.cache.get(cache_key)
            if cached_data:
                self.log_info("从缓存获取数据", symbol=symbol, cache_key=cache_key)
                return [MarketDataResponse(**item) for item in cached_data]
        
        try:
            # 首先从数据库查询
            db_data = await self._get_data_from_db(db, symbol, start_date, end_date, interval)
            
            # 检查数据完整性
            missing_dates = self._find_missing_dates(db_data, start_date, end_date, interval)
            
            if missing_dates and not force_refresh:
                # 从数据提供者获取缺失的数据
                await self._fetch_and_store_missing_data(
                    db, symbol, missing_dates, interval, provider_name
                )
                
                # 重新查询数据库
                db_data = await self._get_data_from_db(db, symbol, start_date, end_date, interval)
            
            elif force_refresh:
                # 强制刷新：从数据提供者获取所有数据
                await self._fetch_and_store_data(
                    db, symbol, start_date, end_date, interval, provider_name
                )
                
                # 重新查询数据库
                db_data = await self._get_data_from_db(db, symbol, start_date, end_date, interval)
            
            # 转换为响应模型
            result = [MarketDataResponse.from_orm(item) for item in db_data]
            
            # 缓存结果
            if use_cache and result:
                cache_data = [item.dict() for item in result]
                await self.cache.set(cache_key, cache_data, expire=3600)  # 缓存1小时
            
            self.log_info(
                "获取历史数据完成",
                symbol=symbol,
                records_count=len(result),
                from_cache=False
            )
            
            return result
            
        except Exception as e:
            error_msg = f"获取历史数据失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            raise DataSourceException(error_msg, provider_name)
    
    async def get_real_time_data(
        self,
        symbol: str,
        provider_name: str = "yahoo",
        use_cache: bool = True
    ) -> Optional[MarketDataResponse]:
        """
        获取实时市场数据
        
        Args:
            symbol: 股票代码
            provider_name: 数据提供者名称
            use_cache: 是否使用缓存
            
        Returns:
            实时市场数据
        """
        symbol = symbol.upper()
        cache_key = f"realtime:{symbol}"
        
        # 检查缓存（实时数据缓存时间较短）
        if use_cache:
            cached_data = await self.cache.get(cache_key)
            if cached_data:
                self.log_debug("从缓存获取实时数据", symbol=symbol)
                return MarketDataResponse(**cached_data)
        
        try:
            provider = await self.get_provider(provider_name)
            data = await provider.get_real_time_data(symbol)
            
            if not data:
                return None
            
            # 转换为响应模型
            result = MarketDataResponse(
                id=0,  # 实时数据没有ID
                created_at=datetime.now(),
                updated_at=datetime.now(),
                **data.dict()
            )
            
            # 缓存结果（缓存30秒）
            if use_cache:
                await self.cache.set(cache_key, result.dict(), expire=30)
            
            self.log_debug("获取实时数据成功", symbol=symbol)
            return result
            
        except Exception as e:
            error_msg = f"获取实时数据失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            return None
    
    async def get_multiple_symbols_data(
        self,
        db: AsyncSession,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
        provider_name: str = "yahoo"
    ) -> Dict[str, List[MarketDataResponse]]:
        """
        批量获取多个股票的历史数据
        
        Args:
            db: 数据库会话
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            interval: 数据间隔
            provider_name: 数据提供者名称
            
        Returns:
            股票代码到数据列表的映射
        """
        if not symbols:
            return {}
        
        symbols = [s.upper() for s in symbols]
        
        try:
            # 并行获取每个股票的数据
            tasks = [
                self.get_historical_data(
                    db, symbol, start_date, end_date, interval, provider_name
                )
                for symbol in symbols
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            symbol_data = {}
            for symbol, result in zip(symbols, results):
                if isinstance(result, Exception):
                    self.log_error(f"获取股票数据失败", symbol=symbol, error=str(result))
                    symbol_data[symbol] = []
                else:
                    symbol_data[symbol] = result
            
            total_records = sum(len(data) for data in symbol_data.values())
            self.log_info(
                "批量获取数据完成",
                symbols_count=len(symbols),
                total_records=total_records
            )
            
            return symbol_data
            
        except Exception as e:
            error_msg = f"批量获取数据失败: {str(e)}"
            self.log_error(error_msg, symbols=symbols)
            raise DataSourceException(error_msg, provider_name)
    
    async def query_data(
        self,
        db: AsyncSession,
        query: MarketDataQuery
    ) -> List[MarketDataResponse]:
        """
        查询市场数据
        
        Args:
            db: 数据库会话
            query: 查询参数
            
        Returns:
            市场数据列表
        """
        try:
            # 构建查询条件
            conditions = []
            
            if query.symbol:
                conditions.append(MarketDataDB.symbol == query.symbol.upper())
            
            if query.start_date:
                conditions.append(MarketDataDB.timestamp >= query.start_date)
            
            if query.end_date:
                conditions.append(MarketDataDB.timestamp <= query.end_date)
            
            # 构建查询
            stmt = select(MarketDataDB)
            
            if conditions:
                stmt = stmt.where(and_(*conditions))
            
            # 排序
            if query.order_by and hasattr(MarketDataDB, query.order_by):
                order_column = getattr(MarketDataDB, query.order_by)
                if query.order_direction == "desc":
                    stmt = stmt.order_by(desc(order_column))
                else:
                    stmt = stmt.order_by(asc(order_column))
            
            # 分页
            stmt = stmt.offset(query.offset).limit(query.limit)
            
            # 执行查询
            result = await db.execute(stmt)
            data = result.scalars().all()
            
            # 转换为响应模型
            response_data = [MarketDataResponse.from_orm(item) for item in data]
            
            self.log_info(
                "查询数据完成",
                symbol=query.symbol,
                records_count=len(response_data)
            )
            
            return response_data
            
        except Exception as e:
            error_msg = f"查询数据失败: {str(e)}"
            self.log_error(error_msg, query=query.dict())
            raise DatabaseException(error_msg, "query")
    
    async def get_data_statistics(
        self,
        db: AsyncSession,
        symbol: str,
        start_date: datetime,
        end_date: datetime
    ) -> Optional[MarketDataStats]:
        """
        获取数据统计信息
        
        Args:
            db: 数据库会话
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            数据统计信息
        """
        try:
            symbol = symbol.upper()
            
            # 查询统计数据
            stmt = select(
                func.count(MarketDataDB.id).label('total_records'),
                func.avg(MarketDataDB.close_price).label('avg_price'),
                func.max(MarketDataDB.high_price).label('max_price'),
                func.min(MarketDataDB.low_price).label('min_price'),
                func.sum(MarketDataDB.volume).label('total_volume'),
                func.avg(MarketDataDB.volume).label('avg_volume'),
            ).where(
                and_(
                    MarketDataDB.symbol == symbol,
                    MarketDataDB.timestamp >= start_date,
                    MarketDataDB.timestamp <= end_date
                )
            )
            
            result = await db.execute(stmt)
            stats_row = result.first()
            
            if not stats_row or stats_row.total_records == 0:
                return None
            
            # 获取期间首末价格计算涨跌幅
            first_price_stmt = select(MarketDataDB.close_price).where(
                and_(
                    MarketDataDB.symbol == symbol,
                    MarketDataDB.timestamp >= start_date,
                    MarketDataDB.timestamp <= end_date
                )
            ).order_by(asc(MarketDataDB.timestamp)).limit(1)
            
            last_price_stmt = select(MarketDataDB.close_price).where(
                and_(
                    MarketDataDB.symbol == symbol,
                    MarketDataDB.timestamp >= start_date,
                    MarketDataDB.timestamp <= end_date
                )
            ).order_by(desc(MarketDataDB.timestamp)).limit(1)
            
            first_result = await db.execute(first_price_stmt)
            last_result = await db.execute(last_price_stmt)
            
            first_price = first_result.scalar()
            last_price = last_result.scalar()
            
            # 计算价格变化
            price_change = float(last_price - first_price) if first_price and last_price else 0
            price_change_percent = (price_change / float(first_price) * 100) if first_price else 0
            
            # 计算波动率（简化版本）
            volatility = 0.0  # 这里可以实现更复杂的波动率计算
            
            stats = MarketDataStats(
                symbol=symbol,
                period_start=start_date,
                period_end=end_date,
                total_records=stats_row.total_records,
                avg_price=float(stats_row.avg_price),
                max_price=float(stats_row.max_price),
                min_price=float(stats_row.min_price),
                total_volume=stats_row.total_volume,
                avg_volume=float(stats_row.avg_volume),
                price_change=price_change,
                price_change_percent=price_change_percent,
                volatility=volatility,
            )
            
            self.log_info("获取统计信息成功", symbol=symbol, stats=stats.dict())
            return stats
            
        except Exception as e:
            error_msg = f"获取统计信息失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            raise DatabaseException(error_msg, "statistics")
    
    async def _get_data_from_db(
        self,
        db: AsyncSession,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        interval: str
    ) -> List[MarketDataDB]:
        """从数据库获取数据"""
        stmt = select(MarketDataDB).where(
            and_(
                MarketDataDB.symbol == symbol,
                MarketDataDB.timestamp >= start_date,
                MarketDataDB.timestamp <= end_date
            )
        ).order_by(asc(MarketDataDB.timestamp))
        
        result = await db.execute(stmt)
        return result.scalars().all()
    
    def _find_missing_dates(
        self,
        db_data: List[MarketDataDB],
        start_date: datetime,
        end_date: datetime,
        interval: str
    ) -> List[datetime]:
        """找出缺失的日期"""
        if not db_data:
            return [start_date, end_date]
        
        # 简化实现：如果数据不完整，返回整个日期范围
        expected_days = (end_date - start_date).days + 1
        actual_days = len(db_data)
        
        if actual_days < expected_days * 0.8:  # 如果缺失超过20%的数据
            return [start_date, end_date]
        
        return []
    
    async def _fetch_and_store_missing_data(
        self,
        db: AsyncSession,
        symbol: str,
        date_ranges: List[datetime],
        interval: str,
        provider_name: str
    ):
        """获取并存储缺失的数据"""
        if len(date_ranges) < 2:
            return
        
        start_date, end_date = date_ranges[0], date_ranges[-1]
        await self._fetch_and_store_data(db, symbol, start_date, end_date, interval, provider_name)
    
    async def _fetch_and_store_data(
        self,
        db: AsyncSession,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        interval: str,
        provider_name: str
    ):
        """从数据提供者获取数据并存储到数据库"""
        try:
            provider = await self.get_provider(provider_name)
            data_list = await provider.get_historical_data(symbol, start_date, end_date, interval)
            
            if not data_list:
                return
            
            # 批量插入数据
            db_objects = []
            for data in data_list:
                db_obj = MarketDataDB(**data.dict())
                db_objects.append(db_obj)
            
            db.add_all(db_objects)
            await db.commit()
            
            self.log_info(
                "存储数据成功",
                symbol=symbol,
                records_count=len(db_objects)
            )
            
        except Exception as e:
            await db.rollback()
            error_msg = f"获取并存储数据失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            raise DataSourceException(error_msg, provider_name)
