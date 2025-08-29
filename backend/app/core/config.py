"""
应用程序配置

使用 Pydantic Settings 管理所有配置项，支持从环境变量读取配置。
配置项包括数据库连接、Redis连接、API密钥、安全设置等。
"""

from typing import List, Optional
from functools import lru_cache

from pydantic import Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用程序设置"""
    
    # 基本设置
    PROJECT_NAME: str = "量化交易系统"
    VERSION: str = "0.1.0"
    DEBUG: bool = Field(default=False, description="调试模式")
    ENVIRONMENT: str = Field(default="development", description="运行环境")
    
    # 服务器设置
    HOST: str = Field(default="0.0.0.0", description="服务器主机")
    PORT: int = Field(default=8000, description="服务器端口")
    ALLOWED_HOSTS: List[str] = Field(
        default=["*"], description="允许的主机列表"
    )
    
    # 数据库设置
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://quant_user:quant_password@localhost:5432/quant_trading",
        description="数据库连接URL"
    )
    DATABASE_ECHO: bool = Field(default=False, description="数据库查询日志")
    DATABASE_POOL_SIZE: int = Field(default=20, description="数据库连接池大小")
    DATABASE_MAX_OVERFLOW: int = Field(default=30, description="数据库连接池最大溢出")
    
    # Redis设置
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0", description="Redis连接URL"
    )
    REDIS_PASSWORD: Optional[str] = Field(default=None, description="Redis密码")
    REDIS_POOL_SIZE: int = Field(default=10, description="Redis连接池大小")
    
    # InfluxDB设置
    INFLUXDB_URL: str = Field(
        default="http://localhost:8086", description="InfluxDB连接URL"
    )
    INFLUXDB_TOKEN: str = Field(
        default="super-secret-auth-token", description="InfluxDB认证令牌"
    )
    INFLUXDB_ORG: str = Field(default="quant_trading", description="InfluxDB组织")
    INFLUXDB_BUCKET: str = Field(default="market_data", description="InfluxDB存储桶")
    
    # JWT设置
    SECRET_KEY: str = Field(
        default="your-super-secret-key-change-this-in-production",
        description="JWT密钥"
    )
    ALGORITHM: str = Field(default="HS256", description="JWT算法")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30, description="访问令牌过期时间（分钟）"
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(
        default=7, description="刷新令牌过期时间（天）"
    )
    
    # API密钥设置
    ALPHA_VANTAGE_API_KEY: Optional[str] = Field(
        default=None, description="Alpha Vantage API密钥"
    )
    POLYGON_API_KEY: Optional[str] = Field(
        default=None, description="Polygon.io API密钥"
    )
    IEX_CLOUD_API_KEY: Optional[str] = Field(
        default=None, description="IEX Cloud API密钥"
    )
    
    # 券商API设置
    ALPACA_API_KEY: Optional[str] = Field(default=None, description="Alpaca API密钥")
    ALPACA_SECRET_KEY: Optional[str] = Field(
        default=None, description="Alpaca密钥"
    )
    ALPACA_BASE_URL: str = Field(
        default="https://paper-api.alpaca.markets", description="Alpaca API基础URL"
    )
    
    IB_HOST: str = Field(default="127.0.0.1", description="Interactive Brokers主机")
    IB_PORT: int = Field(default=7497, description="Interactive Brokers端口")
    IB_CLIENT_ID: int = Field(default=1, description="Interactive Brokers客户端ID")
    
    # Celery设置
    CELERY_BROKER_URL: str = Field(
        default="redis://localhost:6379/1", description="Celery消息代理URL"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://localhost:6379/2", description="Celery结果后端URL"
    )
    
    # 监控设置
    ENABLE_METRICS: bool = Field(default=True, description="启用Prometheus指标")
    SENTRY_DSN: Optional[str] = Field(default=None, description="Sentry DSN")
    LOG_LEVEL: str = Field(default="INFO", description="日志级别")
    
    # 数据设置
    DATA_RETENTION_DAYS: int = Field(default=365, description="数据保留天数")
    MAX_SYMBOLS_PER_REQUEST: int = Field(
        default=100, description="每次请求最大股票代码数"
    )
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, description="每分钟请求限制")
    
    # 风险管理设置
    MAX_POSITION_SIZE: float = Field(default=0.1, description="最大仓位比例")
    MAX_DAILY_LOSS: float = Field(default=0.05, description="最大日损失比例")
    MAX_DRAWDOWN: float = Field(default=0.2, description="最大回撤比例")
    
    # 回测设置
    INITIAL_CAPITAL: float = Field(default=100000.0, description="初始资金")
    COMMISSION_RATE: float = Field(default=0.001, description="手续费率")
    SLIPPAGE_RATE: float = Field(default=0.0005, description="滑点率")
    
    @validator("ALLOWED_HOSTS", pre=True)
    def parse_allowed_hosts(cls, v):
        """解析允许的主机列表"""
        if isinstance(v, str):
            return [host.strip() for host in v.split(",")]
        return v
    
    @validator("LOG_LEVEL")
    def validate_log_level(cls, v):
        """验证日志级别"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"LOG_LEVEL must be one of {valid_levels}")
        return v.upper()
    
    @validator("ENVIRONMENT")
    def validate_environment(cls, v):
        """验证运行环境"""
        valid_environments = ["development", "testing", "staging", "production"]
        if v not in valid_environments:
            raise ValueError(f"ENVIRONMENT must be one of {valid_environments}")
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.ENVIRONMENT == "production"
    
    @property
    def is_development(self) -> bool:
        """是否为开发环境"""
        return self.ENVIRONMENT == "development"
    
    @property
    def database_url_sync(self) -> str:
        """同步数据库连接URL"""
        return self.DATABASE_URL.replace("+asyncpg", "")


@lru_cache()
def get_settings() -> Settings:
    """
    获取应用程序设置实例
    
    使用 lru_cache 确保设置只被加载一次，提高性能。
    """
    return Settings()


# 全局设置实例
settings = get_settings()
