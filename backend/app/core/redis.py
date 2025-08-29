"""
Redis 连接和缓存管理

提供 Redis 连接管理、缓存操作、发布订阅功能。
支持连接池和异步操作。
"""

import json
import logging
from typing import Any, Optional, Union
from datetime import timedelta

import redis.asyncio as redis
from redis.asyncio.connection import ConnectionPool

from app.core.config import settings

# 日志配置
logger = logging.getLogger(__name__)

# Redis 客户端实例
redis_client: Optional[redis.Redis] = None
redis_pool: Optional[ConnectionPool] = None


async def init_redis() -> None:
    """
    初始化 Redis 连接
    
    创建 Redis 连接池和客户端实例。
    """
    global redis_client, redis_pool
    
    try:
        # 创建连接池
        redis_pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=settings.REDIS_POOL_SIZE,
            decode_responses=True,
        )
        
        # 创建 Redis 客户端
        redis_client = redis.Redis(connection_pool=redis_pool)
        
        # 测试连接
        await redis_client.ping()
        logger.info("Redis连接初始化成功")
        
    except Exception as e:
        logger.error(f"Redis连接初始化失败: {e}")
        raise


async def close_redis() -> None:
    """
    关闭 Redis 连接
    
    清理 Redis 连接池和客户端实例。
    """
    global redis_client, redis_pool
    
    try:
        if redis_client:
            await redis_client.close()
        if redis_pool:
            await redis_pool.disconnect()
        
        redis_client = None
        redis_pool = None
        
        logger.info("Redis连接已关闭")
        
    except Exception as e:
        logger.error(f"关闭Redis连接时出错: {e}")


def get_redis() -> redis.Redis:
    """
    获取 Redis 客户端实例
    
    Returns:
        redis.Redis: Redis 客户端实例
    
    Raises:
        RuntimeError: 如果 Redis 未初始化
    """
    if redis_client is None:
        raise RuntimeError("Redis未初始化，请先调用init_redis()")
    return redis_client


class RedisCache:
    """Redis 缓存操作类"""
    
    def __init__(self, client: redis.Redis):
        self.client = client
    
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在返回None
        """
        try:
            value = await self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"获取缓存失败 key={key}: {e}")
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[Union[int, timedelta]] = None
    ) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            expire: 过期时间（秒或timedelta对象）
            
        Returns:
            是否设置成功
        """
        try:
            serialized_value = json.dumps(value, ensure_ascii=False)
            return await self.client.set(key, serialized_value, ex=expire)
        except Exception as e:
            logger.error(f"设置缓存失败 key={key}: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
            
        Returns:
            是否删除成功
        """
        try:
            result = await self.client.delete(key)
            return result > 0
        except Exception as e:
            logger.error(f"删除缓存失败 key={key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
            
        Returns:
            是否存在
        """
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            logger.error(f"检查缓存存在性失败 key={key}: {e}")
            return False
    
    async def expire(self, key: str, seconds: int) -> bool:
        """
        设置缓存过期时间
        
        Args:
            key: 缓存键
            seconds: 过期时间（秒）
            
        Returns:
            是否设置成功
        """
        try:
            return await self.client.expire(key, seconds)
        except Exception as e:
            logger.error(f"设置缓存过期时间失败 key={key}: {e}")
            return False
    
    async def incr(self, key: str, amount: int = 1) -> Optional[int]:
        """
        递增计数器
        
        Args:
            key: 缓存键
            amount: 递增量
            
        Returns:
            递增后的值
        """
        try:
            return await self.client.incr(key, amount)
        except Exception as e:
            logger.error(f"递增计数器失败 key={key}: {e}")
            return None


class RedisPubSub:
    """Redis 发布订阅操作类"""
    
    def __init__(self, client: redis.Redis):
        self.client = client
        self.pubsub = client.pubsub()
    
    async def publish(self, channel: str, message: Any) -> int:
        """
        发布消息
        
        Args:
            channel: 频道名
            message: 消息内容
            
        Returns:
            接收消息的订阅者数量
        """
        try:
            serialized_message = json.dumps(message, ensure_ascii=False)
            return await self.client.publish(channel, serialized_message)
        except Exception as e:
            logger.error(f"发布消息失败 channel={channel}: {e}")
            return 0
    
    async def subscribe(self, *channels: str) -> None:
        """
        订阅频道
        
        Args:
            channels: 频道名列表
        """
        try:
            await self.pubsub.subscribe(*channels)
        except Exception as e:
            logger.error(f"订阅频道失败 channels={channels}: {e}")
    
    async def unsubscribe(self, *channels: str) -> None:
        """
        取消订阅频道
        
        Args:
            channels: 频道名列表
        """
        try:
            await self.pubsub.unsubscribe(*channels)
        except Exception as e:
            logger.error(f"取消订阅失败 channels={channels}: {e}")
    
    async def listen(self):
        """
        监听消息
        
        Yields:
            解析后的消息内容
        """
        try:
            async for message in self.pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        yield {
                            "channel": message["channel"],
                            "data": data,
                        }
                    except json.JSONDecodeError:
                        # 如果不是JSON格式，直接返回原始数据
                        yield {
                            "channel": message["channel"],
                            "data": message["data"],
                        }
        except Exception as e:
            logger.error(f"监听消息失败: {e}")
    
    async def close(self) -> None:
        """关闭发布订阅连接"""
        try:
            await self.pubsub.close()
        except Exception as e:
            logger.error(f"关闭发布订阅连接失败: {e}")


# 缓存实例
cache: Optional[RedisCache] = None
pubsub: Optional[RedisPubSub] = None


def get_cache() -> RedisCache:
    """获取缓存实例"""
    global cache
    if cache is None:
        cache = RedisCache(get_redis())
    return cache


def get_pubsub() -> RedisPubSub:
    """获取发布订阅实例"""
    global pubsub
    if pubsub is None:
        pubsub = RedisPubSub(get_redis())
    return pubsub
