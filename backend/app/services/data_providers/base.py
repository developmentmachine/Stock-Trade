"""
数据提供者基类

定义所有数据提供者必须实现的接口，确保数据获取的一致性。
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, AsyncGenerator, Dict, Any

import pandas as pd
from pydantic import BaseModel

from app.core.logging import LoggerMixin
from app.models.market_data import MarketDataCreate


class DataProviderConfig(BaseModel):
    """数据提供者配置"""
    
    name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    rate_limit: int = 60  # 每分钟请求限制
    timeout: int = 30  # 请求超时时间（秒）
    retry_attempts: int = 3  # 重试次数
    retry_delay: float = 1.0  # 重试延迟（秒）
    
    class Config:
        extra = "allow"


class BaseDataProvider(ABC, LoggerMixin):
    """
    数据提供者基类
    
    定义所有数据提供者必须实现的方法，提供统一的数据获取接口。
    """
    
    def __init__(self, config: DataProviderConfig):
        self.config = config
        self.name = config.name
        self._session = None
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.cleanup()
    
    @abstractmethod
    async def initialize(self) -> None:
        """
        初始化数据提供者
        
        设置HTTP客户端、认证信息等。
        """
        pass
    
    @abstractmethod
    async def cleanup(self) -> None:
        """
        清理资源
        
        关闭HTTP连接等。
        """
        pass
    
    @abstractmethod
    async def get_historical_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d"
    ) -> List[MarketDataCreate]:
        """
        获取历史数据
        
        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            interval: 数据间隔 (1m, 5m, 15m, 30m, 1h, 1d, 1wk, 1mo)
            
        Returns:
            历史市场数据列表
        """
        pass
    
    @abstractmethod
    async def get_real_time_data(self, symbol: str) -> Optional[MarketDataCreate]:
        """
        获取实时数据
        
        Args:
            symbol: 股票代码
            
        Returns:
            实时市场数据
        """
        pass
    
    @abstractmethod
    async def get_multiple_symbols_data(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d"
    ) -> Dict[str, List[MarketDataCreate]]:
        """
        批量获取多个股票的历史数据
        
        Args:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            interval: 数据间隔
            
        Returns:
            股票代码到数据列表的映射
        """
        pass
    
    @abstractmethod
    async def search_symbols(self, query: str) -> List[Dict[str, Any]]:
        """
        搜索股票代码
        
        Args:
            query: 搜索关键词
            
        Returns:
            搜索结果列表
        """
        pass
    
    @abstractmethod
    async def get_company_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取公司信息
        
        Args:
            symbol: 股票代码
            
        Returns:
            公司信息
        """
        pass
    
    async def stream_real_time_data(
        self,
        symbols: List[str]
    ) -> AsyncGenerator[MarketDataCreate, None]:
        """
        流式获取实时数据
        
        Args:
            symbols: 股票代码列表
            
        Yields:
            实时市场数据
        """
        # 默认实现：定期轮询
        import asyncio
        
        while True:
            for symbol in symbols:
                try:
                    data = await self.get_real_time_data(symbol)
                    if data:
                        yield data
                except Exception as e:
                    self.log_error(f"获取实时数据失败", symbol=symbol, error=str(e))
            
            await asyncio.sleep(1)  # 1秒间隔
    
    def validate_symbol(self, symbol: str) -> bool:
        """
        验证股票代码格式
        
        Args:
            symbol: 股票代码
            
        Returns:
            是否有效
        """
        if not symbol or not isinstance(symbol, str):
            return False
        
        # 基本验证：不为空，长度合理
        symbol = symbol.strip().upper()
        return len(symbol) >= 1 and len(symbol) <= 20 and symbol.isalnum()
    
    def validate_date_range(self, start_date: datetime, end_date: datetime) -> bool:
        """
        验证日期范围
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            是否有效
        """
        if not start_date or not end_date:
            return False
        
        return start_date < end_date and end_date <= datetime.now()
    
    def convert_dataframe_to_market_data(
        self,
        df: pd.DataFrame,
        symbol: str
    ) -> List[MarketDataCreate]:
        """
        将DataFrame转换为MarketDataCreate列表
        
        Args:
            df: 包含市场数据的DataFrame
            symbol: 股票代码
            
        Returns:
            MarketDataCreate列表
        """
        market_data_list = []
        
        for index, row in df.iterrows():
            try:
                market_data = MarketDataCreate(
                    symbol=symbol,
                    timestamp=index if isinstance(index, datetime) else datetime.fromisoformat(str(index)),
                    open_price=float(row.get('Open', row.get('open', 0))),
                    high_price=float(row.get('High', row.get('high', 0))),
                    low_price=float(row.get('Low', row.get('low', 0))),
                    close_price=float(row.get('Close', row.get('close', 0))),
                    volume=int(row.get('Volume', row.get('volume', 0))),
                    adjusted_close=float(row.get('Adj Close', row.get('adjusted_close', 0))) or None,
                )
                market_data_list.append(market_data)
            except Exception as e:
                self.log_error(f"转换数据失败", symbol=symbol, index=str(index), error=str(e))
                continue
        
        return market_data_list
    
    async def health_check(self) -> bool:
        """
        健康检查
        
        Returns:
            数据提供者是否正常工作
        """
        try:
            # 尝试获取一个简单的数据来测试连接
            test_symbol = "AAPL"  # 使用苹果股票作为测试
            data = await self.get_real_time_data(test_symbol)
            return data is not None
        except Exception as e:
            self.log_error(f"健康检查失败", error=str(e))
            return False
