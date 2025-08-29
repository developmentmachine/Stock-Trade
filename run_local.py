#!/usr/bin/env python3
"""
量化交易系统 - 本地开发模式
无需 Docker，直接在本地环境运行

使用内存数据库和简化的架构，适合快速体验和学习。
"""

import asyncio
import uvicorn
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import json
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import yfinance as yf
import pandas as pd

# 创建数据目录
data_dir = Path("data/local")
data_dir.mkdir(parents=True, exist_ok=True)

# 初始化SQLite数据库
db_path = data_dir / "market_data.db"

def init_database():
    """初始化本地数据库"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS market_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            timestamp DATETIME NOT NULL,
            open_price REAL NOT NULL,
            high_price REAL NOT NULL,
            low_price REAL NOT NULL,
            close_price REAL NOT NULL,
            volume INTEGER NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_symbol_timestamp 
        ON market_data(symbol, timestamp)
    """)
    
    conn.commit()
    conn.close()
    print("✅ 本地数据库初始化完成")

# Pydantic 模型
class MarketDataResponse(BaseModel):
    id: int
    symbol: str
    timestamp: datetime
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: int
    created_at: datetime

class RealTimeDataResponse(BaseModel):
    symbol: str
    timestamp: datetime
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: int

# 简化的数据提供者
class LocalYahooProvider:
    """本地Yahoo Finance数据提供者"""
    
    @staticmethod
    def get_real_time_data(symbol: str) -> Optional[RealTimeDataResponse]:
        """获取实时数据"""
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="1d", interval="1m")
            
            if hist.empty:
                return None
            
            latest = hist.iloc[-1]
            latest_time = hist.index[-1].to_pydatetime()
            
            return RealTimeDataResponse(
                symbol=symbol.upper(),
                timestamp=latest_time,
                open_price=float(latest['Open']),
                high_price=float(latest['High']),
                low_price=float(latest['Low']),
                close_price=float(latest['Close']),
                volume=int(latest['Volume'])
            )
        except Exception as e:
            print(f"获取{symbol}实时数据失败: {e}")
            return None
    
    @staticmethod
    def get_historical_data(symbol: str, start_date: datetime, end_date: datetime) -> List[Dict]:
        """获取历史数据"""
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(start=start_date.date(), end=end_date.date())
            
            if hist.empty:
                return []
            
            data = []
            for timestamp, row in hist.iterrows():
                data.append({
                    "symbol": symbol.upper(),
                    "timestamp": timestamp.to_pydatetime(),
                    "open_price": float(row['Open']),
                    "high_price": float(row['High']),
                    "low_price": float(row['Low']),
                    "close_price": float(row['Close']),
                    "volume": int(row['Volume'])
                })
            
            return data
        except Exception as e:
            print(f"获取{symbol}历史数据失败: {e}")
            return []

# 数据库操作
def save_historical_data(data: List[Dict]):
    """保存历史数据到本地数据库"""
    if not data:
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    for item in data:
        cursor.execute("""
            INSERT OR REPLACE INTO market_data 
            (symbol, timestamp, open_price, high_price, low_price, close_price, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            item["symbol"],
            item["timestamp"],
            item["open_price"],
            item["high_price"],
            item["low_price"],
            item["close_price"],
            item["volume"]
        ))
    
    conn.commit()
    conn.close()

def get_data_from_db(symbol: str, start_date: datetime, end_date: datetime) -> List[MarketDataResponse]:
    """从数据库获取数据"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, symbol, timestamp, open_price, high_price, low_price, close_price, volume, created_at
        FROM market_data
        WHERE symbol = ? AND timestamp BETWEEN ? AND ?
        ORDER BY timestamp
    """, (symbol.upper(), start_date, end_date))
    
    rows = cursor.fetchall()
    conn.close()
    
    return [
        MarketDataResponse(
            id=row[0],
            symbol=row[1],
            timestamp=datetime.fromisoformat(row[2]),
            open_price=row[3],
            high_price=row[4],
            low_price=row[5],
            close_price=row[6],
            volume=row[7],
            created_at=datetime.fromisoformat(row[8])
        )
        for row in rows
    ]

# 创建 FastAPI 应用
app = FastAPI(
    title="量化交易系统 - 本地开发版",
    description="简化版量化交易系统，无需Docker即可运行",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 端点
@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "0.1.0-local",
        "mode": "local_development"
    }

@app.get("/api/v1/market-data/realtime/{symbol}")
async def get_real_time_data(symbol: str) -> Optional[RealTimeDataResponse]:
    """获取实时数据"""
    try:
        data = LocalYahooProvider.get_real_time_data(symbol)
        if not data:
            raise HTTPException(status_code=404, detail=f"无法获取{symbol}的实时数据")
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/market-data/historical/{symbol}")
async def get_historical_data(
    symbol: str,
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None)
) -> List[MarketDataResponse]:
    """获取历史数据"""
    try:
        # 设置默认日期
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        # 先从数据库查询
        db_data = get_data_from_db(symbol, start_date, end_date)
        
        # 如果数据库没有数据，从Yahoo获取并保存
        if not db_data:
            print(f"从Yahoo Finance获取{symbol}的历史数据...")
            yahoo_data = LocalYahooProvider.get_historical_data(symbol, start_date, end_date)
            if yahoo_data:
                save_historical_data(yahoo_data)
                db_data = get_data_from_db(symbol, start_date, end_date)
        
        return db_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/market-data/batch/historical")
async def get_batch_historical_data(
    symbols: List[str],
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None
) -> Dict[str, List[MarketDataResponse]]:
    """批量获取历史数据"""
    try:
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        result = {}
        for symbol in symbols:
            try:
                data = await get_historical_data(symbol, start_date, end_date)
                result[symbol] = data
            except Exception as e:
                print(f"获取{symbol}数据失败: {e}")
                result[symbol] = []
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/market-data/providers")
async def get_providers():
    """获取数据提供者信息"""
    return {
        "providers": {
            "yahoo_local": {
                "name": "Yahoo Finance (本地版)",
                "status": "healthy",
                "features": {
                    "historical_data": True,
                    "real_time_data": True,
                    "batch_request": True
                }
            }
        },
        "default_provider": "yahoo_local",
        "total_count": 1
    }

if __name__ == "__main__":
    print("🚀 启动量化交易系统 - 本地开发版")
    print("=" * 50)
    
    # 初始化数据库
    init_database()
    
    print("📊 服务信息:")
    print("  - API文档: http://localhost:8000/docs")
    print("  - 健康检查: http://localhost:8000/health")
    print("  - 数据库: SQLite (本地文件)")
    print("  - 数据源: Yahoo Finance")
    print("")
    print("💡 使用提示:")
    print("  - 首次获取数据可能较慢，后续会使用本地缓存")
    print("  - 按 Ctrl+C 停止服务")
    print("")
    print("🎯 快速测试:")
    print("  curl http://localhost:8000/api/v1/market-data/realtime/AAPL")
    print("")
    
    # 启动服务
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
