"""
数据库连接和会话管理

使用 SQLAlchemy 异步引擎管理 PostgreSQL 数据库连接。
提供数据库会话的依赖注入和连接池管理。
"""

from typing import AsyncGenerator
import logging

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings

# 日志配置
logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类"""
    pass


# 创建异步数据库引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DATABASE_ECHO,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    poolclass=NullPool if settings.is_development else None,
    # 连接参数
    connect_args={
        "server_settings": {
            "application_name": f"{settings.PROJECT_NAME}_v{settings.VERSION}",
        }
    },
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=True,
    autocommit=False,
)


async def init_db() -> None:
    """
    初始化数据库连接
    
    在应用程序启动时调用，验证数据库连接是否正常。
    """
    try:
        async with engine.begin() as conn:
            # 测试数据库连接
            await conn.execute(text("SELECT 1"))
            logger.info("数据库连接初始化成功")
    except Exception as e:
        logger.error(f"数据库连接初始化失败: {e}")
        raise


async def close_db() -> None:
    """
    关闭数据库连接
    
    在应用程序关闭时调用，清理数据库连接池。
    """
    try:
        await engine.dispose()
        logger.info("数据库连接已关闭")
    except Exception as e:
        logger.error(f"关闭数据库连接时出错: {e}")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    获取数据库会话
    
    FastAPI 依赖注入函数，为每个请求提供独立的数据库会话。
    会话会在请求结束时自动关闭。
    
    Yields:
        AsyncSession: 数据库会话实例
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"数据库会话错误: {e}")
            raise
        finally:
            await session.close()


# 导入必要的模块
from sqlalchemy import text
