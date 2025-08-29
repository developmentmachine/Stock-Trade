#!/usr/bin/env python3
"""
简化版演示脚本
直接展示量化交易系统的核心功能，无需外部数据源
"""

import asyncio
import json
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

class MockDataProvider:
    """模拟数据提供者，生成示例数据"""
    
    @staticmethod
    def generate_mock_data(symbol: str, days: int = 30) -> list:
        """生成模拟股票数据"""
        np.random.seed(42)  # 固定随机种子，确保结果可重复
        
        # 基础价格
        base_price = {"AAPL": 150, "MSFT": 300, "GOOGL": 2500, "TSLA": 250}.get(symbol, 100)
        
        data = []
        current_price = base_price
        
        for i in range(days):
            date = datetime.now() - timedelta(days=days-i)
            
            # 模拟价格波动
            change_percent = np.random.normal(0, 0.02)  # 平均0%，标准差2%的正态分布
            current_price *= (1 + change_percent)
            
            # 生成OHLC数据
            high = current_price * (1 + abs(np.random.normal(0, 0.01)))
            low = current_price * (1 - abs(np.random.normal(0, 0.01)))
            open_price = current_price * (1 + np.random.normal(0, 0.005))
            close_price = current_price
            volume = int(np.random.normal(1000000, 200000))
            
            data.append({
                "symbol": symbol,
                "timestamp": date,
                "open_price": round(open_price, 2),
                "high_price": round(high, 2),
                "low_price": round(low, 2),
                "close_price": round(close_price, 2),
                "volume": max(volume, 100000)  # 确保成交量为正
            })
        
        return data

class SimpleStrategy:
    """简单的移动平均交叉策略"""
    
    def __init__(self, short_window=5, long_window=20):
        self.short_window = short_window
        self.long_window = long_window
        self.name = f"移动平均策略({short_window}/{long_window})"
    
    def calculate_signals(self, data):
        """计算交易信号"""
        df = pd.DataFrame(data)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 计算移动平均线
        df['ma_short'] = df['close_price'].rolling(window=self.short_window).mean()
        df['ma_long'] = df['close_price'].rolling(window=self.long_window).mean()
        
        # 生成交易信号
        df['signal'] = 0
        df['signal'][df['ma_short'] > df['ma_long']] = 1  # 买入信号
        df['signal'][df['ma_short'] < df['ma_long']] = -1  # 卖出信号
        
        # 计算信号变化（实际交易点）
        df['position_change'] = df['signal'].diff()
        
        return df
    
    def analyze_performance(self, df):
        """分析策略表现"""
        # 计算收益率
        df['returns'] = df['close_price'].pct_change()
        df['strategy_returns'] = df['returns'] * df['signal'].shift(1)
        
        # 计算累计收益
        df['cumulative_market'] = (1 + df['returns']).cumprod()
        df['cumulative_strategy'] = (1 + df['strategy_returns']).cumprod()
        
        # 计算性能指标
        total_return = df['cumulative_strategy'].iloc[-1] - 1
        market_return = df['cumulative_market'].iloc[-1] - 1
        
        # 年化收益率和波动率
        trading_days = len(df)
        annual_return = (1 + total_return) ** (252 / trading_days) - 1
        annual_volatility = df['strategy_returns'].std() * np.sqrt(252)
        
        # 夏普比率
        sharpe_ratio = annual_return / annual_volatility if annual_volatility > 0 else 0
        
        # 最大回撤
        rolling_max = df['cumulative_strategy'].expanding().max()
        drawdown = (df['cumulative_strategy'] - rolling_max) / rolling_max
        max_drawdown = drawdown.min()
        
        # 交易次数
        trades = len(df[df['position_change'] != 0])
        
        return {
            "总收益率": total_return,
            "市场收益率": market_return,
            "超额收益": total_return - market_return,
            "年化收益率": annual_return,
            "年化波动率": annual_volatility,
            "夏普比率": sharpe_ratio,
            "最大回撤": max_drawdown,
            "交易次数": trades,
            "胜率": self._calculate_win_rate(df)
        }
    
    def _calculate_win_rate(self, df):
        """计算胜率"""
        # 找出所有完整的交易
        trades = []
        position = 0
        entry_price = 0
        
        for _, row in df.iterrows():
            if row['position_change'] > 0:  # 买入
                position = 1
                entry_price = row['close_price']
            elif row['position_change'] < 0 and position > 0:  # 卖出
                exit_price = row['close_price']
                profit = (exit_price - entry_price) / entry_price
                trades.append(profit > 0)
                position = 0
        
        return sum(trades) / len(trades) if trades else 0

def print_separator(title=""):
    """打印分隔线"""
    print("\n" + "="*60)
    if title:
        print(f"  {title}")
        print("="*60)

def print_subsection(title):
    """打印子标题"""
    print(f"\n📊 {title}")
    print("-" * 40)

async def main():
    """主演示函数"""
    print_separator("🚀 量化交易系统演示")
    print("这是一个完整的量化交易系统演示，展示核心功能")
    print("使用模拟数据，无需外部网络连接")
    
    # 测试股票列表
    symbols = ["AAPL", "MSFT", "GOOGL", "TSLA"]
    
    print_subsection("1. 数据获取演示")
    
    # 生成模拟数据
    mock_provider = MockDataProvider()
    all_data = {}
    
    for symbol in symbols:
        data = mock_provider.generate_mock_data(symbol, days=60)
        all_data[symbol] = data
        
        # 显示最新数据
        latest = data[-1]
        print(f"{symbol}: ${latest['close_price']:.2f} "
              f"(成交量: {latest['volume']:,})")
    
    print_subsection("2. 技术分析演示")
    
    # 选择一只股票进行详细分析
    target_symbol = "AAPL"
    target_data = all_data[target_symbol]
    
    print(f"分析股票: {target_symbol}")
    print(f"数据期间: {target_data[0]['timestamp'].strftime('%Y-%m-%d')} 至 "
          f"{target_data[-1]['timestamp'].strftime('%Y-%m-%d')}")
    print(f"数据点数: {len(target_data)}")
    
    # 基本统计
    prices = [d['close_price'] for d in target_data]
    print(f"价格范围: ${min(prices):.2f} - ${max(prices):.2f}")
    print(f"平均价格: ${np.mean(prices):.2f}")
    print(f"价格波动: {np.std(prices):.2f}")
    
    print_subsection("3. 策略回测演示")
    
    # 创建策略
    strategy = SimpleStrategy(short_window=5, long_window=20)
    print(f"策略名称: {strategy.name}")
    
    # 计算信号
    df_with_signals = strategy.calculate_signals(target_data)
    
    # 分析性能
    performance = strategy.analyze_performance(df_with_signals)
    
    print("\n策略表现分析:")
    for key, value in performance.items():
        if "率" in key and "交易" not in key:
            print(f"  {key}: {value:.2%}")
        elif "比率" in key:
            print(f"  {key}: {value:.3f}")
        elif "次数" in key:
            print(f"  {key}: {int(value)}")
        else:
            print(f"  {key}: {value:.4f}")
    
    print_subsection("4. 交易信号分析")
    
    # 显示最近的交易信号
    signals = df_with_signals[df_with_signals['position_change'] != 0].tail(8)
    
    if len(signals) > 0:
        print("最近的交易信号:")
        for _, row in signals.iterrows():
            signal_type = "🟢 买入" if row['position_change'] > 0 else "🔴 卖出"
            print(f"  {row['timestamp'].strftime('%m-%d')}: "
                  f"{signal_type} @ ${row['close_price']:.2f}")
    else:
        print("期间内没有交易信号")
    
    print_subsection("5. 多股票对比分析")
    
    # 对比多只股票的表现
    print("各股票30天表现对比:")
    for symbol in symbols:
        data = all_data[symbol]
        first_price = data[0]['close_price']
        last_price = data[-1]['close_price']
        return_pct = (last_price - first_price) / first_price
        
        # 计算波动率
        prices = [d['close_price'] for d in data]
        volatility = np.std(prices) / np.mean(prices)
        
        print(f"  {symbol}: {return_pct:+.2%} "
              f"(${first_price:.2f} → ${last_price:.2f}, 波动率: {volatility:.1%})")
    
    print_subsection("6. 系统功能总结")
    
    features = [
        "✅ 多数据源支持（当前演示使用模拟数据）",
        "✅ 灵活的策略开发框架",
        "✅ 完整的技术分析工具",
        "✅ 详细的回测分析",
        "✅ 风险指标计算",
        "✅ 多股票组合分析",
        "✅ 实时信号生成",
        "✅ 性能评估报告"
    ]
    
    for feature in features:
        print(f"  {feature}")
    
    print_separator("演示完成")
    print("💡 这只是系统功能的一小部分展示")
    print("📈 实际系统还包括:")
    print("   - 实时数据获取和处理")
    print("   - 多种交易策略模板") 
    print("   - 风险管理和仓位控制")
    print("   - 机器学习模型集成")
    print("   - Web界面和API接口")
    print("   - 实盘交易执行")
    print("\n🚀 开始您的量化交易之旅!")

if __name__ == "__main__":
    asyncio.run(main())
