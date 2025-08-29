"""
自定义异常类

定义应用程序中使用的各种自定义异常，提供更好的错误处理和调试信息。
"""

from typing import Any, Dict, Optional


class TradingException(Exception):
    """
    交易系统基础异常类
    
    所有交易相关异常的基类，包含错误代码和详细信息。
    """
    
    def __init__(
        self,
        message: str,
        error_code: str = "TRADING_ERROR",
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)
    
    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"


class DataSourceException(TradingException):
    """数据源异常"""
    
    def __init__(
        self,
        message: str,
        source: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="DATA_SOURCE_ERROR",
            details={"source": source, **(details or {})}
        )


class DataValidationException(TradingException):
    """数据验证异常"""
    
    def __init__(
        self,
        message: str,
        field: str,
        value: Any,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="DATA_VALIDATION_ERROR",
            details={"field": field, "value": value, **(details or {})}
        )


class StrategyException(TradingException):
    """策略异常"""
    
    def __init__(
        self,
        message: str,
        strategy_name: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="STRATEGY_ERROR",
            details={"strategy": strategy_name, **(details or {})}
        )


class RiskManagementException(TradingException):
    """风险管理异常"""
    
    def __init__(
        self,
        message: str,
        risk_type: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="RISK_MANAGEMENT_ERROR",
            details={"risk_type": risk_type, **(details or {})}
        )


class OrderExecutionException(TradingException):
    """订单执行异常"""
    
    def __init__(
        self,
        message: str,
        order_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="ORDER_EXECUTION_ERROR",
            details={"order_id": order_id, **(details or {})}
        )


class BrokerException(TradingException):
    """券商接口异常"""
    
    def __init__(
        self,
        message: str,
        broker: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="BROKER_ERROR",
            details={"broker": broker, **(details or {})}
        )


class BacktestException(TradingException):
    """回测异常"""
    
    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="BACKTEST_ERROR",
            details=details
        )


class ConfigurationException(TradingException):
    """配置异常"""
    
    def __init__(
        self,
        message: str,
        config_key: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="CONFIGURATION_ERROR",
            details={"config_key": config_key, **(details or {})}
        )


class AuthenticationException(TradingException):
    """认证异常"""
    
    def __init__(
        self,
        message: str = "认证失败",
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="AUTHENTICATION_ERROR",
            details=details
        )


class AuthorizationException(TradingException):
    """授权异常"""
    
    def __init__(
        self,
        message: str = "权限不足",
        required_permission: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="AUTHORIZATION_ERROR",
            details={"required_permission": required_permission, **(details or {})}
        )


class RateLimitException(TradingException):
    """限流异常"""
    
    def __init__(
        self,
        message: str = "请求频率超限",
        limit: Optional[int] = None,
        reset_time: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="RATE_LIMIT_ERROR",
            details={
                "limit": limit,
                "reset_time": reset_time,
                **(details or {})
            }
        )


class DatabaseException(TradingException):
    """数据库异常"""
    
    def __init__(
        self,
        message: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="DATABASE_ERROR",
            details={"operation": operation, **(details or {})}
        )
