"""
FastAPI 应用程序入口点

这个模块定义了 FastAPI 应用程序的主要配置，包括中间件、路由、
异常处理和生命周期事件。
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.exceptions import TradingException
from app.core.logging import setup_logging
from app.core.redis import close_redis, init_redis

# 设置日志
setup_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    应用程序生命周期管理
    
    在应用启动时初始化数据库连接、Redis连接等资源，
    在应用关闭时清理这些资源。
    """
    logger.info("应用程序启动中...")
    
    # 初始化数据库
    await init_db()
    logger.info("数据库连接已初始化")
    
    # 初始化Redis
    await init_redis()
    logger.info("Redis连接已初始化")
    
    # 启动后台任务
    # await start_background_tasks()
    logger.info("应用程序启动完成")
    
    yield
    
    logger.info("应用程序关闭中...")
    
    # 关闭数据库连接
    await close_db()
    logger.info("数据库连接已关闭")
    
    # 关闭Redis连接
    await close_redis()
    logger.info("Redis连接已关闭")
    
    logger.info("应用程序已关闭")


# 创建FastAPI应用实例
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="现代化量化交易系统API",
    version="0.1.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 添加Gzip压缩中间件
app.add_middleware(GZipMiddleware, minimum_size=1000)


# 异常处理器
@app.exception_handler(TradingException)
async def trading_exception_handler(request: Request, exc: TradingException):
    """处理自定义交易异常"""
    logger.error(
        "交易异常",
        error=str(exc),
        error_code=exc.error_code,
        path=request.url.path,
    )
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "trading_error",
            "message": str(exc),
            "error_code": exc.error_code,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理请求验证异常"""
    logger.error("请求验证失败", errors=exc.errors(), path=request.url.path)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "validation_error",
            "message": "请求数据验证失败",
            "details": exc.errors(),
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """处理HTTP异常"""
    logger.error("HTTP异常", status_code=exc.status_code, detail=exc.detail, path=request.url.path)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "message": exc.detail,
            "status_code": exc.status_code,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """处理未捕获的异常"""
    logger.exception("未处理的异常", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "internal_error",
            "message": "服务器内部错误",
        },
    )


# 中间件：请求日志
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录所有HTTP请求"""
    start_time = time.time()
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    logger.info(
        "HTTP请求",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        process_time=f"{process_time:.3f}s",
    )
    
    response.headers["X-Process-Time"] = str(process_time)
    return response


# 健康检查端点
@app.get("/health", tags=["健康检查"])
async def health_check():
    """
    系统健康检查
    
    检查各个组件的运行状态，包括数据库、Redis、外部API等。
    """
    from app.core.database import engine
    from app.core.redis import redis_client
    
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "0.1.0",
        "checks": {},
    }
    
    try:
        # 检查数据库连接
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        health_status["checks"]["database"] = "healthy"
    except Exception as e:
        health_status["checks"]["database"] = f"unhealthy: {str(e)}"
        health_status["status"] = "unhealthy"
    
    try:
        # 检查Redis连接
        await redis_client.ping()
        health_status["checks"]["redis"] = "healthy"
    except Exception as e:
        health_status["checks"]["redis"] = f"unhealthy: {str(e)}"
        health_status["status"] = "unhealthy"
    
    # 根据健康状态返回适当的HTTP状态码
    status_code = (
        status.HTTP_200_OK
        if health_status["status"] == "healthy"
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    
    return JSONResponse(content=health_status, status_code=status_code)


# 包含API路由
app.include_router(api_router, prefix="/api/v1")

# 添加Prometheus指标端点
if settings.ENABLE_METRICS:
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)


# 导入必要的模块
import time
from datetime import datetime
from sqlalchemy import text

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_config=None,  # 使用我们自定义的日志配置
    )
