"""
Yahoo Finance 数据提供者

使用 yfinance 库获取免费的股票数据，支持历史数据和实时数据获取。
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import asyncio
from concurrent.futures import ThreadPoolExecutor

import yfinance as yf
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.exceptions import DataSourceException
from app.models.market_data import MarketDataCreate
from app.services.data_providers.base import BaseDataProvider, DataProviderConfig


class YahooFinanceProvider(BaseDataProvider):
    """
    Yahoo Finance 数据提供者
    
    提供免费的股票数据获取服务，包括历史数据、实时数据和公司信息。
    """
    
    def __init__(self, config: Optional[DataProviderConfig] = None):
        if config is None:
            config = DataProviderConfig(
                name="yahoo_finance",
                rate_limit=2000,  # Yahoo Finance 限制相对宽松
                timeout=30,
                retry_attempts=3,
                retry_delay=1.0,
            )
        
        super().__init__(config)
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def initialize(self) -> None:
        """初始化Yahoo Finance提供者"""
        self.log_info("初始化Yahoo Finance数据提供者")
        # Yahoo Finance不需要特殊初始化
        pass
    
    async def cleanup(self) -> None:
        """清理资源"""
        if self.executor:
            self.executor.shutdown(wait=True)
        self.log_info("Yahoo Finance数据提供者已清理")
    
    def _run_in_executor(self, func, *args, **kwargs):
        """在线程池中运行同步函数"""
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(self.executor, func, *args, **kwargs)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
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
            interval: 数据间隔 (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo)
            
        Returns:
            历史市场数据列表
        """
        if not self.validate_symbol(symbol):
            raise DataSourceException(f"无效的股票代码: {symbol}", "yahoo_finance")
        
        if not self.validate_date_range(start_date, end_date):
            raise DataSourceException(f"无效的日期范围: {start_date} - {end_date}", "yahoo_finance")
        
        try:
            self.log_info(
                "获取历史数据",
                symbol=symbol,
                start_date=start_date.isoformat(),
                end_date=end_date.isoformat(),
                interval=interval
            )
            
            # 创建yfinance Ticker对象
            ticker = yf.Ticker(symbol)
            
            # 在线程池中获取数据
            df = await self._run_in_executor(
                ticker.history,
                start=start_date.date(),
                end=end_date.date(),
                interval=interval,
                auto_adjust=True,
                prepost=True,
                threads=True
            )
            
            if df.empty:
                self.log_warning("未获取到数据", symbol=symbol)
                return []
            
            # 转换为MarketDataCreate对象
            market_data_list = []
            for timestamp, row in df.iterrows():
                try:
                    # 确保timestamp是datetime对象
                    if hasattr(timestamp, 'to_pydatetime'):
                        timestamp = timestamp.to_pydatetime()
                    elif not isinstance(timestamp, datetime):
                        timestamp = pd.to_datetime(timestamp).to_pydatetime()
                    
                    market_data = MarketDataCreate(
                        symbol=symbol.upper(),
                        timestamp=timestamp,
                        open_price=float(row['Open']),
                        high_price=float(row['High']),
                        low_price=float(row['Low']),
                        close_price=float(row['Close']),
                        volume=int(row['Volume']),
                        adjusted_close=float(row['Close']),  # Yahoo已经调整过
                        dividend_amount=float(row.get('Dividends', 0)),
                        split_coefficient=float(row.get('Stock Splits', 1)) or 1,
                    )
                    market_data_list.append(market_data)
                    
                except Exception as e:
                    self.log_error(
                        "转换数据行失败",
                        symbol=symbol,
                        timestamp=str(timestamp),
                        error=str(e)
                    )
                    continue
            
            self.log_info(f"成功获取{len(market_data_list)}条历史数据", symbol=symbol)
            return market_data_list
            
        except Exception as e:
            error_msg = f"获取历史数据失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            raise DataSourceException(error_msg, "yahoo_finance")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=5)
    )
    async def get_real_time_data(self, symbol: str) -> Optional[MarketDataCreate]:
        """
        获取实时数据
        
        Args:
            symbol: 股票代码
            
        Returns:
            实时市场数据
        """
        if not self.validate_symbol(symbol):
            raise DataSourceException(f"无效的股票代码: {symbol}", "yahoo_finance")
        
        try:
            ticker = yf.Ticker(symbol)
            
            # 获取最近1天的数据来获取实时价格
            df = await self._run_in_executor(
                ticker.history,
                period="1d",
                interval="1m"
            )
            
            if df.empty:
                self.log_warning("未获取到实时数据", symbol=symbol)
                return None
            
            # 获取最后一行数据
            last_row = df.iloc[-1]
            last_timestamp = df.index[-1]
            
            # 确保timestamp是datetime对象
            if hasattr(last_timestamp, 'to_pydatetime'):
                last_timestamp = last_timestamp.to_pydatetime()
            elif not isinstance(last_timestamp, datetime):
                last_timestamp = pd.to_datetime(last_timestamp).to_pydatetime()
            
            market_data = MarketDataCreate(
                symbol=symbol.upper(),
                timestamp=last_timestamp,
                open_price=float(last_row['Open']),
                high_price=float(last_row['High']),
                low_price=float(last_row['Low']),
                close_price=float(last_row['Close']),
                volume=int(last_row['Volume']),
                adjusted_close=float(last_row['Close']),
            )
            
            self.log_debug("获取实时数据成功", symbol=symbol)
            return market_data
            
        except Exception as e:
            error_msg = f"获取实时数据失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            return None
    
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
        if not symbols:
            return {}
        
        # 验证股票代码
        valid_symbols = [s for s in symbols if self.validate_symbol(s)]
        if not valid_symbols:
            raise DataSourceException("没有有效的股票代码", "yahoo_finance")
        
        try:
            self.log_info(
                "批量获取历史数据",
                symbols=valid_symbols,
                start_date=start_date.isoformat(),
                end_date=end_date.isoformat()
            )
            
            # 使用yfinance的批量下载功能
            symbols_str = " ".join(valid_symbols)
            df = await self._run_in_executor(
                yf.download,
                symbols_str,
                start=start_date.date(),
                end=end_date.date(),
                interval=interval,
                group_by='ticker',
                auto_adjust=True,
                prepost=True,
                threads=True
            )
            
            result = {}
            
            if len(valid_symbols) == 1:
                # 单个股票的情况
                symbol = valid_symbols[0]
                if not df.empty:
                    result[symbol] = self.convert_dataframe_to_market_data(df, symbol)
            else:
                # 多个股票的情况
                for symbol in valid_symbols:
                    try:
                        symbol_data = df[symbol] if symbol in df.columns.levels[0] else pd.DataFrame()
                        if not symbol_data.empty:
                            result[symbol] = self.convert_dataframe_to_market_data(symbol_data, symbol)
                        else:
                            result[symbol] = []
                    except Exception as e:
                        self.log_error(f"处理股票数据失败", symbol=symbol, error=str(e))
                        result[symbol] = []
            
            total_records = sum(len(data) for data in result.values())
            self.log_info(f"批量获取完成，共{total_records}条记录", symbols_count=len(result))
            
            return result
            
        except Exception as e:
            error_msg = f"批量获取数据失败: {str(e)}"
            self.log_error(error_msg, symbols=valid_symbols)
            raise DataSourceException(error_msg, "yahoo_finance")
    
    async def search_symbols(self, query: str) -> List[Dict[str, Any]]:
        """
        搜索股票代码
        
        Args:
            query: 搜索关键词
            
        Returns:
            搜索结果列表
        """
        try:
            # Yahoo Finance没有直接的搜索API，这里返回空列表
            # 实际项目中可以集成其他搜索服务
            self.log_info("搜索股票代码", query=query)
            return []
            
        except Exception as e:
            error_msg = f"搜索股票代码失败: {str(e)}"
            self.log_error(error_msg, query=query)
            return []
    
    async def get_company_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取公司信息
        
        Args:
            symbol: 股票代码
            
        Returns:
            公司信息
        """
        if not self.validate_symbol(symbol):
            return None
        
        try:
            ticker = yf.Ticker(symbol)
            info = await self._run_in_executor(lambda: ticker.info)
            
            if not info:
                return None
            
            # 提取关键信息
            company_info = {
                "symbol": symbol.upper(),
                "company_name": info.get("longName", info.get("shortName", "")),
                "sector": info.get("sector", ""),
                "industry": info.get("industry", ""),
                "market_cap": info.get("marketCap", 0),
                "enterprise_value": info.get("enterpriseValue", 0),
                "pe_ratio": info.get("trailingPE", 0),
                "pb_ratio": info.get("priceToBook", 0),
                "dividend_yield": info.get("dividendYield", 0),
                "beta": info.get("beta", 0),
                "52_week_high": info.get("fiftyTwoWeekHigh", 0),
                "52_week_low": info.get("fiftyTwoWeekLow", 0),
                "avg_volume": info.get("averageVolume", 0),
                "description": info.get("longBusinessSummary", ""),
                "website": info.get("website", ""),
                "employees": info.get("fullTimeEmployees", 0),
                "country": info.get("country", ""),
                "currency": info.get("currency", "USD"),
                "exchange": info.get("exchange", ""),
            }
            
            self.log_info("获取公司信息成功", symbol=symbol)
            return company_info
            
        except Exception as e:
            error_msg = f"获取公司信息失败: {str(e)}"
            self.log_error(error_msg, symbol=symbol)
            return None
