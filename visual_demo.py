#!/usr/bin/env python3
"""
量化交易系统可视化演示
提供图形化界面展示交易信号、策略表现和技术分析
"""

import asyncio
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import seaborn as sns

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
plt.style.use('seaborn-v0_8')

class MockDataProvider:
    """模拟数据提供者"""
    
    @staticmethod
    def generate_mock_data(symbol: str, days: int = 60) -> list:
        """生成模拟股票数据"""
        np.random.seed(hash(symbol) % 2**32)  # 每个股票使用不同的随机种子
        
        base_price = {"AAPL": 150, "MSFT": 300, "GOOGL": 2500, "TSLA": 250}.get(symbol, 100)
        
        data = []
        current_price = base_price
        
        for i in range(days):
            date = datetime.now() - timedelta(days=days-i)
            
            # 模拟价格波动，添加一些趋势
            trend = 0.0005 * np.sin(i * 0.1)  # 添加周期性趋势
            change_percent = np.random.normal(trend, 0.02)
            current_price *= (1 + change_percent)
            
            # 生成OHLC数据
            daily_volatility = abs(np.random.normal(0, 0.015))
            high = current_price * (1 + daily_volatility)
            low = current_price * (1 - daily_volatility)
            open_price = current_price * (1 + np.random.normal(0, 0.005))
            close_price = current_price
            volume = int(np.random.normal(1000000, 300000))
            
            data.append({
                "symbol": symbol,
                "timestamp": date,
                "open_price": round(open_price, 2),
                "high_price": round(high, 2),
                "low_price": round(low, 2),
                "close_price": round(close_price, 2),
                "volume": max(volume, 100000)
            })
        
        return data

class AdvancedStrategy:
    """增强版交易策略"""
    
    def __init__(self, short_window=5, long_window=20, rsi_period=14):
        self.short_window = short_window
        self.long_window = long_window
        self.rsi_period = rsi_period
        self.name = f"增强策略(MA{short_window}/{long_window}, RSI{rsi_period})"
    
    def calculate_rsi(self, prices, period=14):
        """计算RSI指标"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def calculate_bollinger_bands(self, prices, window=20, num_std=2):
        """计算布林带"""
        rolling_mean = prices.rolling(window=window).mean()
        rolling_std = prices.rolling(window=window).std()
        upper_band = rolling_mean + (rolling_std * num_std)
        lower_band = rolling_mean - (rolling_std * num_std)
        return upper_band, rolling_mean, lower_band
    
    def calculate_signals(self, data):
        """计算交易信号"""
        df = pd.DataFrame(data)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 计算技术指标
        df['ma_short'] = df['close_price'].rolling(window=self.short_window).mean()
        df['ma_long'] = df['close_price'].rolling(window=self.long_window).mean()
        df['rsi'] = self.calculate_rsi(df['close_price'], self.rsi_period)
        
        # 计算布林带
        df['bb_upper'], df['bb_middle'], df['bb_lower'] = self.calculate_bollinger_bands(df['close_price'])
        
        # 计算MACD
        exp1 = df['close_price'].ewm(span=12).mean()
        exp2 = df['close_price'].ewm(span=26).mean()
        df['macd'] = exp1 - exp2
        df['macd_signal'] = df['macd'].ewm(span=9).mean()
        df['macd_hist'] = df['macd'] - df['macd_signal']
        
        # 生成综合交易信号
        df['signal'] = 0
        
        # 买入条件：短期均线上穿长期均线 AND RSI < 70 AND 价格接近布林带下轨
        buy_condition = (
            (df['ma_short'] > df['ma_long']) & 
            (df['ma_short'].shift(1) <= df['ma_long'].shift(1)) &  # 金叉
            (df['rsi'] < 70) &  # RSI不超买
            (df['close_price'] < df['bb_upper'])  # 不在布林带上轨
        )
        
        # 卖出条件：短期均线下穿长期均线 OR RSI > 80 OR 价格突破布林带上轨
        sell_condition = (
            ((df['ma_short'] < df['ma_long']) & 
             (df['ma_short'].shift(1) >= df['ma_long'].shift(1))) |  # 死叉
            (df['rsi'] > 80) |  # RSI超买
            (df['close_price'] > df['bb_upper'])  # 突破布林带上轨
        )
        
        df.loc[buy_condition, 'signal'] = 1
        df.loc[sell_condition, 'signal'] = -1
        
        # 计算信号变化
        df['position_change'] = df['signal'].diff()
        
        return df

class TradingVisualizer:
    """交易可视化类"""
    
    def __init__(self):
        plt.style.use('dark_background')  # 使用深色主题
        
    def create_comprehensive_chart(self, df, symbol):
        """创建综合交易图表"""
        fig = plt.figure(figsize=(16, 12))
        fig.suptitle(f'{symbol} 量化交易分析面板', fontsize=16, fontweight='bold')
        
        # 创建子图网格
        gs = fig.add_gridspec(4, 2, height_ratios=[3, 1, 1, 1], hspace=0.3, wspace=0.3)
        
        # 1. 主价格图表和移动平均线
        ax1 = fig.add_subplot(gs[0, :])
        self._plot_price_and_signals(ax1, df, symbol)
        
        # 2. 成交量
        ax2 = fig.add_subplot(gs[1, 0])
        self._plot_volume(ax2, df)
        
        # 3. RSI指标
        ax3 = fig.add_subplot(gs[1, 1])
        self._plot_rsi(ax3, df)
        
        # 4. MACD指标
        ax4 = fig.add_subplot(gs[2, :])
        self._plot_macd(ax4, df)
        
        # 5. 收益曲线
        ax5 = fig.add_subplot(gs[3, :])
        self._plot_returns(ax5, df)
        
        plt.tight_layout()
        return fig
    
    def _plot_price_and_signals(self, ax, df, symbol):
        """绘制价格图表和交易信号"""
        # 绘制K线图（简化版）
        ax.plot(df['timestamp'], df['close_price'], label='收盘价', linewidth=2, color='white')
        
        # 绘制移动平均线
        ax.plot(df['timestamp'], df['ma_short'], label=f'MA{5}', color='orange', alpha=0.8)
        ax.plot(df['timestamp'], df['ma_long'], label=f'MA{20}', color='blue', alpha=0.8)
        
        # 绘制布林带
        ax.fill_between(df['timestamp'], df['bb_upper'], df['bb_lower'], 
                       alpha=0.2, color='gray', label='布林带')
        ax.plot(df['timestamp'], df['bb_middle'], color='gray', linestyle='--', alpha=0.7)
        
        # 标记买入信号
        buy_signals = df[df['position_change'] > 0]
        if len(buy_signals) > 0:
            ax.scatter(buy_signals['timestamp'], buy_signals['close_price'], 
                      color='lime', marker='^', s=100, label='买入信号', zorder=5)
            
            # 添加买入信号文字标注
            for _, signal in buy_signals.iterrows():
                ax.annotate('买入', 
                           xy=(signal['timestamp'], signal['close_price']),
                           xytext=(10, 10), textcoords='offset points',
                           bbox=dict(boxstyle='round,pad=0.3', facecolor='lime', alpha=0.7),
                           fontsize=8, color='black')
        
        # 标记卖出信号
        sell_signals = df[df['position_change'] < 0]
        if len(sell_signals) > 0:
            ax.scatter(sell_signals['timestamp'], sell_signals['close_price'], 
                      color='red', marker='v', s=100, label='卖出信号', zorder=5)
            
            # 添加卖出信号文字标注
            for _, signal in sell_signals.iterrows():
                ax.annotate('卖出', 
                           xy=(signal['timestamp'], signal['close_price']),
                           xytext=(10, -15), textcoords='offset points',
                           bbox=dict(boxstyle='round,pad=0.3', facecolor='red', alpha=0.7),
                           fontsize=8, color='white')
        
        ax.set_title(f'{symbol} 价格走势与交易信号', fontweight='bold')
        ax.set_ylabel('价格 ($)')
        ax.legend(loc='upper left')
        ax.grid(True, alpha=0.3)
        
        # 格式化x轴日期
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=7))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)
    
    def _plot_volume(self, ax, df):
        """绘制成交量"""
        colors = ['red' if close < open_price else 'green' 
                 for close, open_price in zip(df['close_price'], df['open_price'])]
        
        ax.bar(df['timestamp'], df['volume'], color=colors, alpha=0.6)
        ax.set_title('成交量')
        ax.set_ylabel('成交量')
        ax.grid(True, alpha=0.3)
        
        # 格式化y轴为千万
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
    
    def _plot_rsi(self, ax, df):
        """绘制RSI指标"""
        ax.plot(df['timestamp'], df['rsi'], color='purple', linewidth=2)
        ax.axhline(y=70, color='red', linestyle='--', alpha=0.7, label='超买线(70)')
        ax.axhline(y=30, color='green', linestyle='--', alpha=0.7, label='超卖线(30)')
        ax.fill_between(df['timestamp'], 30, 70, alpha=0.1, color='yellow')
        
        ax.set_title('RSI 相对强弱指数')
        ax.set_ylabel('RSI')
        ax.set_ylim(0, 100)
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def _plot_macd(self, ax, df):
        """绘制MACD指标"""
        ax.plot(df['timestamp'], df['macd'], color='blue', label='MACD', linewidth=2)
        ax.plot(df['timestamp'], df['macd_signal'], color='red', label='信号线', linewidth=2)
        
        # MACD柱状图
        colors = ['green' if h > 0 else 'red' for h in df['macd_hist']]
        ax.bar(df['timestamp'], df['macd_hist'], color=colors, alpha=0.6, label='MACD柱')
        
        ax.axhline(y=0, color='white', linestyle='-', alpha=0.5)
        ax.set_title('MACD 指标')
        ax.set_ylabel('MACD')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    def _plot_returns(self, ax, df):
        """绘制收益曲线"""
        # 计算收益率
        df_copy = df.copy()
        df_copy['returns'] = df_copy['close_price'].pct_change()
        df_copy['strategy_returns'] = df_copy['returns'] * df_copy['signal'].shift(1)
        
        # 计算累计收益
        df_copy['cumulative_market'] = (1 + df_copy['returns']).cumprod()
        df_copy['cumulative_strategy'] = (1 + df_copy['strategy_returns']).cumprod()
        
        ax.plot(df_copy['timestamp'], (df_copy['cumulative_market'] - 1) * 100, 
                label='买入持有', color='blue', linewidth=2)
        ax.plot(df_copy['timestamp'], (df_copy['cumulative_strategy'] - 1) * 100, 
                label='策略收益', color='orange', linewidth=2)
        
        ax.axhline(y=0, color='white', linestyle='-', alpha=0.5)
        ax.set_title('累计收益率对比')
        ax.set_ylabel('收益率 (%)')
        ax.set_xlabel('日期')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # 格式化x轴
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)
    
    def create_portfolio_dashboard(self, symbols_data):
        """创建投资组合仪表板"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle('投资组合分析仪表板', fontsize=16, fontweight='bold')
        
        # 1. 各股票收益率对比
        ax1 = axes[0, 0]
        returns = []
        labels = []
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4']
        
        for i, (symbol, data) in enumerate(symbols_data.items()):
            first_price = data[0]['close_price']
            last_price = data[-1]['close_price']
            return_pct = (last_price - first_price) / first_price * 100
            returns.append(return_pct)
            labels.append(symbol)
        
        bars = ax1.bar(labels, returns, color=colors)
        ax1.set_title('各股票收益率对比')
        ax1.set_ylabel('收益率 (%)')
        ax1.axhline(y=0, color='white', linestyle='-', alpha=0.5)
        
        # 在柱子上添加数值标签
        for bar, return_val in zip(bars, returns):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height + (0.5 if height > 0 else -1),
                    f'{return_val:.1f}%', ha='center', va='bottom' if height > 0 else 'top')
        
        # 2. 波动率对比
        ax2 = axes[0, 1]
        volatilities = []
        
        for symbol, data in symbols_data.items():
            prices = [d['close_price'] for d in data]
            volatility = np.std(prices) / np.mean(prices) * 100
            volatilities.append(volatility)
        
        ax2.bar(labels, volatilities, color=colors)
        ax2.set_title('各股票波动率对比')
        ax2.set_ylabel('波动率 (%)')
        
        # 3. 价格相关性热力图
        ax3 = axes[1, 0]
        price_data = {}
        for symbol, data in symbols_data.items():
            price_data[symbol] = [d['close_price'] for d in data]
        
        price_df = pd.DataFrame(price_data)
        correlation_matrix = price_df.corr()
        
        im = ax3.imshow(correlation_matrix, cmap='RdYlBu_r', aspect='auto')
        ax3.set_xticks(range(len(labels)))
        ax3.set_yticks(range(len(labels)))
        ax3.set_xticklabels(labels)
        ax3.set_yticklabels(labels)
        ax3.set_title('股票价格相关性')
        
        # 添加相关性数值
        for i in range(len(labels)):
            for j in range(len(labels)):
                text = ax3.text(j, i, f'{correlation_matrix.iloc[i, j]:.2f}',
                               ha="center", va="center", color="black")
        
        # 4. 风险收益散点图
        ax4 = axes[1, 1]
        ax4.scatter(volatilities, returns, c=colors, s=100, alpha=0.7)
        
        for i, symbol in enumerate(labels):
            ax4.annotate(symbol, (volatilities[i], returns[i]), 
                        xytext=(5, 5), textcoords='offset points')
        
        ax4.set_xlabel('波动率 (%)')
        ax4.set_ylabel('收益率 (%)')
        ax4.set_title('风险收益分析')
        ax4.grid(True, alpha=0.3)
        ax4.axhline(y=0, color='white', linestyle='-', alpha=0.5)
        ax4.axvline(x=np.mean(volatilities), color='white', linestyle='--', alpha=0.5)
        
        plt.tight_layout()
        return fig

async def main():
    """主演示函数"""
    print("🎨 启动量化交易可视化系统...")
    print("=" * 60)
    
    # 生成数据
    provider = MockDataProvider()
    symbols = ["AAPL", "MSFT", "GOOGL", "TSLA"]
    
    print("📊 生成数据和计算指标...")
    all_data = {}
    all_analysis = {}
    
    strategy = AdvancedStrategy()
    
    for symbol in symbols:
        data = provider.generate_mock_data(symbol, days=60)
        analysis = strategy.calculate_signals(data)
        all_data[symbol] = data
        all_analysis[symbol] = analysis
        print(f"✅ {symbol} 数据生成完成")
    
    # 创建可视化
    visualizer = TradingVisualizer()
    
    print("\n🎨 生成可视化图表...")
    
    # 1. 为每个股票创建详细图表
    for symbol in symbols[:2]:  # 只展示前两个股票的详细图表
        print(f"📈 生成 {symbol} 详细分析图表...")
        fig = visualizer.create_comprehensive_chart(all_analysis[symbol], symbol)
        
        # 保存图表
        filename = f"data/local/{symbol}_trading_analysis.png"
        fig.savefig(filename, dpi=300, bbox_inches='tight', 
                   facecolor='black', edgecolor='none')
        print(f"✅ {symbol} 图表已保存到: {filename}")
        plt.show(block=False)  # 非阻塞显示
    
    # 2. 创建投资组合仪表板
    print("📊 生成投资组合仪表板...")
    portfolio_fig = visualizer.create_portfolio_dashboard(all_data)
    portfolio_filename = "data/local/portfolio_dashboard.png"
    portfolio_fig.savefig(portfolio_filename, dpi=300, bbox_inches='tight',
                         facecolor='black', edgecolor='none')
    print(f"✅ 投资组合仪表板已保存到: {portfolio_filename}")
    plt.show(block=False)
    
    # 3. 显示交易统计
    print("\n📈 交易信号统计:")
    print("-" * 40)
    
    for symbol in symbols:
        df = all_analysis[symbol]
        buy_signals = len(df[df['position_change'] > 0])
        sell_signals = len(df[df['position_change'] < 0])
        
        # 计算收益率
        df_copy = df.copy()
        df_copy['returns'] = df_copy['close_price'].pct_change()
        df_copy['strategy_returns'] = df_copy['returns'] * df_copy['signal'].shift(1)
        total_return = (1 + df_copy['strategy_returns']).prod() - 1
        
        print(f"{symbol}:")
        print(f"  买入信号: {buy_signals} 次")
        print(f"  卖出信号: {sell_signals} 次") 
        print(f"  策略收益: {total_return:.2%}")
        print(f"  当前价格: ${df['close_price'].iloc[-1]:.2f}")
    
    print("\n🎨 可视化系统功能:")
    print("✅ K线图与技术指标")
    print("✅ 买入卖出信号标注") 
    print("✅ 移动平均线和布林带")
    print("✅ RSI和MACD指标")
    print("✅ 成交量分析")
    print("✅ 收益率曲线对比")
    print("✅ 投资组合相关性分析")
    print("✅ 风险收益散点图")
    
    print(f"\n💾 图表已保存到 data/local/ 目录")
    print("🖼️  图表窗口已打开，您可以:")
    print("   - 放大缩小查看细节")
    print("   - 保存为不同格式")
    print("   - 关闭窗口继续")
    
    # 保持图表窗口打开
    print("\n按 Enter 键关闭所有图表窗口...")
    input()
    plt.close('all')

if __name__ == "__main__":
    asyncio.run(main())
