"""
日志和错误追踪模块
提供结构化日志记录和统一异常处理
"""
import logging
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional, Any
from functools import wraps
import os

# 日志级别映射
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 全局日志器字典，避免重复创建
_loggers = {}


class StructuredLogger:
    """结构化日志记录器"""

    def __init__(
        self,
        name: str,
        level: int = logging.INFO,
        log_file: Optional[str] = None,
        format_string: Optional[str] = None,
    ):
        self.name = name
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        self.logger.handlers.clear()

        # 设置格式
        fmt = format_string or DEFAULT_FORMAT
        formatter = logging.Formatter(fmt, datefmt=DATE_FORMAT)

        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # 文件处理器（可选）
        if log_file:
            self._setup_file_handler(log_file, level, formatter)

    def _setup_file_handler(
        self, log_file: str, level: int, formatter: logging.Formatter
    ):
        """设置文件处理器"""
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def debug(self, message: str, **kwargs):
        """调试级别日志"""
        self.logger.debug(message, extra=kwargs)

    def info(self, message: str, **kwargs):
        """信息级别日志"""
        self.logger.info(message, extra=kwargs)

    def warning(self, message: str, **kwargs):
        """警告级别日志"""
        self.logger.warning(message, extra=kwargs)

    def error(self, message: str, exc_info: bool = False, **kwargs):
        """错误级别日志"""
        self.logger.error(message, exc_info=exc_info, extra=kwargs)

    def critical(self, message: str, exc_info: bool = False, **kwargs):
        """严重错误级别日志"""
        self.logger.critical(message, exc_info=exc_info, extra=kwargs)

    def exception(self, message: str, **kwargs):
        """异常日志（自动包含堆栈信息）"""
        self.logger.exception(message, extra=kwargs)

    def log_step(self, step: int, total: int, message: str):
        """记录分析步骤进度"""
        self.info(f"[{step}/{total}] {message}")

    def log_data_stats(self, label: str, count: int, **kwargs):
        """记录数据统计信息"""
        self.info(f"{label}: {count} 条" + (f" | {', '.join(f'{k}={v}' for k, v in kwargs.items())}" if kwargs else ""))


def get_logger(
    name: str = "death_discussion",
    level: Optional[str] = None,
    log_file: Optional[str] = None,
    create_file_handler: bool = False,
) -> StructuredLogger:
    """
    获取日志记录器（单例模式，同一name只返回同一实例）

    Args:
        name: 日志记录器名称
        level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL），默认从环境变量LOG_LEVEL读取
        log_file: 日志文件路径（可选）
        create_file_handler: 是否在logs/目录下创建日志文件（自动命名）

    Returns:
        StructuredLogger实例
    """
    global _loggers

    # 检查是否已存在（使用name作为缓存键，确保同一name返回同一实例）
    if name in _loggers:
        # 如果已存在但传入了新的log_file，不影响，返回已有实例
        return _loggers[name]

    # 确定日志级别
    if level is None:
        level = os.environ.get("LOG_LEVEL", "INFO")
    log_level = LOG_LEVELS.get(level.upper(), logging.INFO)

    # 确定日志文件路径
    actual_log_file = log_file
    if create_file_handler and log_file is None:
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        actual_log_file = str(log_dir / f"{name}_{timestamp}.log")

    # 创建日志记录器
    logger = StructuredLogger(
        name=name,
        level=log_level,
        log_file=actual_log_file,
    )

    _loggers[name] = logger
    return logger


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    create_file_handler: bool = False,
) -> StructuredLogger:
    """
    设置全局日志记录器

    Args:
        level: 日志级别
        log_file: 日志文件路径
        create_file_handler: 是否创建文件处理器
    """
    return get_logger(
        name="death_discussion",
        level=level,
        log_file=log_file,
        create_file_handler=create_file_handler,
    )


class AppException(Exception):
    """应用异常基类"""

    def __init__(
        self,
        message: str,
        code: Optional[str] = None,
        details: Optional[dict] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}
        self.cause = cause
        self.timestamp = datetime.now()

    def __str__(self):
        parts = [self.message]
        if self.code:
            parts.insert(0, f"[{self.code}]")
        if self.details:
            parts.append(f"详情: {self.details}")
        return " ".join(parts)

    def to_dict(self):
        """转换为字典格式"""
        return {
            "message": self.message,
            "code": self.code,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
            "cause": str(self.cause) if self.cause else None,
        }


class DataLoadError(AppException):
    """数据加载异常"""

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(
            message=message,
            code="DATA_LOAD_ERROR",
            details={"file_path": file_path} if file_path else {},
            cause=cause,
        )


class NLPProcessError(AppException):
    """NLP处理异常"""

    def __init__(
        self,
        message: str,
        stage: Optional[str] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(
            message=message,
            code="NLP_PROCESS_ERROR",
            details={"stage": stage} if stage else {},
            cause=cause,
        )


class LLMError(AppException):
    """LLM调用异常"""

    def __init__(
        self,
        message: str,
        provider: Optional[str] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(
            message=message,
            code="LLM_ERROR",
            details={"provider": provider} if provider else {},
            cause=cause,
        )


class ReportGenerationError(AppException):
    """报告生成异常"""

    def __init__(
        self,
        message: str,
        format: Optional[str] = None,
        cause: Optional[Exception] = None,
    ):
        super().__init__(
            message=message,
            code="REPORT_GENERATION_ERROR",
            details={"format": format} if format else {},
            cause=cause,
        )


def with_logging(logger: StructuredLogger, step: Optional[int] = None):
    """
    装饰器：为函数添加日志记录

    Args:
        logger: 日志记录器
        step: 步骤编号（可选，用于显示进度）
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            func_name = func.__name__
            logger.debug(f"调用函数: {func_name}")

            try:
                result = func(*args, **kwargs)
                logger.debug(f"函数完成: {func_name}")
                return result
            except AppException as e:
                logger.error(f"应用异常: {e}", exc_info=True)
                raise
            except Exception as e:
                logger.error(f"函数执行失败: {func_name} | 错误: {e}", exc_info=True)
                raise

        return wrapper

    return decorator


def log_function_calls(logger: StructuredLogger):
    """
    装饰器：记录函数调用详情（参数和返回值）
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger.debug(
                f"函数调用: {func.__name__} | args={args!r} | kwargs={kwargs!r}"
            )
            try:
                result = func(*args, **kwargs)
                logger.debug(f"函数返回: {func.__name__} | result={result!r}")
                return result
            except Exception as e:
                logger.exception(f"函数异常: {func.__name__} | {e}")
                raise

        return wrapper

    return decorator


def get_default_logger() -> StructuredLogger:
    """获取默认日志记录器"""
    return get_logger("death_discussion")
