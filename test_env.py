#!/usr/bin/env python3
"""
测试环境脚本
检查Python环境和依赖是否正常
"""

import sys
print(f"Python版本: {sys.version}")
print(f"Python路径: {sys.executable}")

# 测试导入依赖
try:
    import fastapi
    print("✅ FastAPI 已安装")
except ImportError:
    print("❌ FastAPI 未安装")

try:
    import uvicorn
    print("✅ Uvicorn 已安装")
except ImportError:
    print("❌ Uvicorn 未安装")

try:
    import yfinance
    print("✅ yfinance 已安装")
except ImportError:
    print("❌ yfinance 未安装")

try:
    import pandas
    print("✅ pandas 已安装")
except ImportError:
    print("❌ pandas 未安装")

print("\n🎯 如果所有依赖都已安装，可以运行:")
print("python.sh run_local.py")
