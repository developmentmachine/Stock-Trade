#!/usr/bin/env python3
"""
量化交易系统基本使用示例

这个示例展示了如何使用量化交易系统的核心功能：
1. 获取市场数据
2. 计算技术指标
3. 生成交易信号
4. 分析投资组合表现

运行前请确保后端服务已启动：
./scripts/start.sh
"""

import asyncio
import httpx
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any

class QuantTradingClient:
    """量化交易系统客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.api_base = f"{base_url}/api/v1"
        
    async def get_historical_data(
        self,
        symbol: str,
        days: int = 30,
        interval: str = "1d"
    ) -> List[Dict[str, Any]]:
        """获取历史数据"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_base}/market-data/historical/{symbol}",
                params={
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "interval": interval
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def get_real_time_data(self, symbol: str) -> Dict[str, Any]:
        """获取实时数据"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_base}/market-data/realtime/{symbol}"
            )
            response.raise_for_status()
            return response.json()
    
    async def get_multiple_stocks_data(
        self,
        symbols: List[str],
        days: int = 30
    ) -> Dict[str, List[Dict[str, Any]]]:
        """批量获取多只股票数据"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_base}/market-data/batch/historical",
                json={
                    "symbols": symbols,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                }
            )
            response.raise_for_status()
            return response.json()


class SimpleStrategy:
    """简单的移动平均交叉策略"""
    
    def __init__(self, short_window: int = 5, long_window: int = 20):
        self.short_window = short_window
        self.long_window = long_window
    
    def calculate_signals(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """计算交易信号"""
        # 转换为DataFrame
        df = pd.DataFrame(data)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp')
        
        # 计算移动平均线
        df['ma_short'] = df['close_price'].rolling(window=self.short_window).mean()
        df['ma_long'] = df['close_price'].rolling(window=self.long_window).mean()
        
        # 生成交易信号
        df['signal'] = 0
        df.loc[df['ma_short'] > df['ma_long'], 'signal'] = 1  # 买入信号
        df.loc[df['ma_short'] < df['ma_long'], 'signal'] = -1  # 卖出信号
        
        # 计算信号变化
        df['position'] = df['signal'].diff()
        
        return df
    
    def analyze_performance(self, df: pd.DataFrame) -> Dict[str, float]:
        """分析策略表现"""
        # 计算收益率
        df['returns'] = df['close_price'].pct_change()
        df['strategy_returns'] = df['returns'] * df['signal'].shift(1)
        
        # 计算累计收益
        df['cumulative_returns'] = (1 + df['returns']).cumprod()
        df['cumulative_strategy_returns'] = (1 + df['strategy_returns']).cumprod()
        
        # 计算性能指标
        total_return = df['cumulative_strategy_returns'].iloc[-1] - 1
        volatility = df['strategy_returns'].std() * (252 ** 0.5)  # 年化波动率
        sharpe_ratio = df['strategy_returns'].mean() / df['strategy_returns'].std() * (252 ** 0.5)
        
        # 计算最大回撤
        rolling_max = df['cumulative_strategy_returns'].expanding().max()
        drawdown = (df['cumulative_strategy_returns'] - rolling_max) / rolling_max
        max_drawdown = drawdown.min()
        
        return {
            "总收益率": total_return,
            "年化波动率": volatility,
            "夏普比率": sharpe_ratio,
            "最大回撤": max_drawdown,
            "交易次数": len(df[df['position'] != 0])
        }


async def main():
    """主函数 - 演示完整的量化交易流程"""
    
    print("🚀 量化交易系统使用示例")
    print("=" * 50)
    
    # 创建客户端
    client = QuantTradingClient()
    
    # 测试股票列表
    symbols = ["AAPL", "MSFT", "GOOGL", "TSLA"]
    
    try:
        print("\n📊 1. 获取实时数据")
        print("-" * 30)
        
        for symbol in symbols[:2]:  # 只展示前两个
            real_time_data = await client.get_real_time_data(symbol)
            if real_time_data:
                print(f"{symbol}: ${real_time_data['close_price']:.2f} "
                      f"(成交量: {real_time_data['volume']:,})")
            else:
                print(f"{symbol}: 无数据")
        
        print("\n📈 2. 获取历史数据并分析")
        print("-" * 30)
        
        # 选择一只股票进行详细分析
        target_symbol = "AAPL"
        historical_data = await client.get_historical_data(target_symbol, days=60)
        
        if not historical_data:
            print(f"❌ 无法获取 {target_symbol} 的历史数据")
            return
        
        print(f"✅ 获取到 {target_symbol} 的 {len(historical_data)} 条历史数据")
        
        # 创建策略实例
        strategy = SimpleStrategy(short_window=5, long_window=20)
        
        # 计算交易信号
        df_with_signals = strategy.calculate_signals(historical_data)
        
        # 分析策略表现
        performance = strategy.analyze_performance(df_with_signals)
        
        print(f"\n📊 3. {target_symbol} 策略分析结果")
        print("-" * 30)
        for key, value in performance.items():
            if "率" in key or "比率" in key:
                print(f"{key}: {value:.2%}")
            elif "次数" in key:
                print(f"{key}: {int(value)}")
            else:
                print(f"{key}: {value:.4f}")
        
        print("\n🔍 4. 最近的交易信号")
        print("-" * 30)
        
        # 显示最近的交易信号
        recent_signals = df_with_signals[df_with_signals['position'] != 0].tail(5)
        
        if len(recent_signals) > 0:
            for _, row in recent_signals.iterrows():
                signal_type = "买入" if row['position'] > 0 else "卖出"
                print(f"{row['timestamp'].strftime('%Y-%m-%d')}: "
                      f"{signal_type} @ ${row['close_price']:.2f}")
        else:
            print("最近没有交易信号")
        
        print("\n📊 5. 批量数据分析")
        print("-" * 30)
        
        # 批量获取多只股票数据
        batch_data = await client.get_multiple_stocks_data(symbols, days=30)
        
        print("股票表现汇总 (30天):")
        for symbol, data in batch_data.items():
            if data:
                first_price = data[0]['close_price']
                last_price = data[-1]['close_price']
                return_pct = (last_price - first_price) / first_price
                print(f"{symbol}: {return_pct:+.2%} "
                      f"(${first_price:.2f} → ${last_price:.2f})")
        
        print("\n✅ 示例运行完成！")
        print("\n💡 提示：")
        print("- 这只是一个简单的演示策略")
        print("- 实际交易前请进行充分的回测和风险评估")
        print("- 可以通过 http://localhost:8000/docs 查看完整的API文档")
        
    except httpx.HTTPError as e:
        print(f"❌ API请求错误: {e}")
        print("请确保后端服务已启动: ./scripts/start.sh")
    except Exception as e:
        print(f"❌ 运行错误: {e}")


if __name__ == "__main__":
    # 运行示例
    asyncio.run(main())
