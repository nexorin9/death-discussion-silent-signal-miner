"""
配置管理模块

提供YAML配置文件加载和环境变量覆盖功能。
"""

import os
import yaml
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, field


# 默认配置
DEFAULT_CONFIG = {
    "nlp": {
        "min_risk_factor_length": 2,
        "max_risk_factor_length": 12,
        "use_keyword_extraction": True,
        "top_k_keywords": 20,
        "enable_negation_detection": True,
        "enable_fuzzy_matching": True,
        "fuzzy_threshold": 0.85,
        "enable_abbreviation_expansion": True,
    },
    "silence": {
        "min_silence_years": 2,
        "silence_threshold": 30.0,
        "default_top_silence": 20,
    },
    "llm": {
        "provider": "openai",
        "model": "gpt-4",
        "temperature": 0.3,
        "max_tokens": 2000,
        "timeout": 60,
        "max_retries": 3,
        "retry_delay": 1,
    },
    "report": {
        "default_format": "html",
        "default_theme": "light",
        "include_charts": True,
        "include_recommendations": True,
    },
    "logging": {
        "level": "INFO",
        "file_enabled": False,
        "file_path": "logs/app.log",
    },
    "validation": {
        "skip_validation": False,
        "encoding": "utf-8",
        "fallback_encoding": "gbk",
    },
}


@dataclass
class NLPConfig:
    """NLP提取配置"""
    min_risk_factor_length: int = 2
    max_risk_factor_length: int = 12
    use_keyword_extraction: bool = True
    top_k_keywords: int = 20
    enable_negation_detection: bool = True
    enable_fuzzy_matching: bool = True
    fuzzy_threshold: float = 0.85
    enable_abbreviation_expansion: bool = True


@dataclass
class SilenceConfig:
    """沉默检测配置"""
    min_silence_years: int = 2
    silence_threshold: float = 30.0
    default_top_silence: int = 20


@dataclass
class LLMConfig:
    """LLM配置"""
    provider: str = "openai"
    model: str = "gpt-4"
    temperature: float = 0.3
    max_tokens: int = 2000
    timeout: int = 60
    max_retries: int = 3
    retry_delay: int = 1
    api_key: Optional[str] = None  # None means use environment variable


@dataclass
class ReportConfig:
    """报告配置"""
    default_format: str = "html"
    default_theme: str = "light"
    include_charts: bool = True
    include_recommendations: bool = True


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    file_enabled: bool = False
    file_path: str = "logs/app.log"


@dataclass
class ValidationConfig:
    """数据验证配置"""
    skip_validation: bool = False
    encoding: str = "utf-8"
    fallback_encoding: str = "gbk"


@dataclass
class AppConfig:
    """应用配置"""
    nlp: NLPConfig = field(default_factory=NLPConfig)
    silence: SilenceConfig = field(default_factory=SilenceConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)

    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> "AppConfig":
        """从字典创建配置对象"""
        return cls(
            nlp=NLPConfig(**config_dict.get("nlp", {})),
            silence=SilenceConfig(**config_dict.get("silence", {})),
            llm=LLMConfig(**config_dict.get("llm", {})),
            report=ReportConfig(**config_dict.get("report", {})),
            logging=LoggingConfig(**config_dict.get("logging", {})),
            validation=ValidationConfig(**config_dict.get("validation", {})),
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "nlp": {
                "min_risk_factor_length": self.nlp.min_risk_factor_length,
                "max_risk_factor_length": self.nlp.max_risk_factor_length,
                "use_keyword_extraction": self.nlp.use_keyword_extraction,
                "top_k_keywords": self.nlp.top_k_keywords,
                "enable_negation_detection": self.nlp.enable_negation_detection,
                "enable_fuzzy_matching": self.nlp.enable_fuzzy_matching,
                "fuzzy_threshold": self.nlp.fuzzy_threshold,
                "enable_abbreviation_expansion": self.nlp.enable_abbreviation_expansion,
            },
            "silence": {
                "min_silence_years": self.silence.min_silence_years,
                "silence_threshold": self.silence.silence_threshold,
                "default_top_silence": self.silence.default_top_silence,
            },
            "llm": {
                "provider": self.llm.provider,
                "model": self.llm.model,
                "temperature": self.llm.temperature,
                "max_tokens": self.llm.max_tokens,
                "timeout": self.llm.timeout,
                "max_retries": self.llm.max_retries,
                "retry_delay": self.llm.retry_delay,
            },
            "report": {
                "default_format": self.report.default_format,
                "default_theme": self.report.default_theme,
                "include_charts": self.report.include_charts,
                "include_recommendations": self.report.include_recommendations,
            },
            "logging": {
                "level": self.logging.level,
                "file_enabled": self.logging.file_enabled,
                "file_path": self.logging.file_path,
            },
            "validation": {
                "skip_validation": self.validation.skip_validation,
                "encoding": self.validation.encoding,
                "fallback_encoding": self.validation.fallback_encoding,
            },
        }


class ConfigManager:
    """
    配置管理器

    加载YAML配置文件，支持环境变量覆盖。
    """

    _instance: Optional["ConfigManager"] = None
    _config: Optional[AppConfig] = None

    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化配置管理器"""
        if ConfigManager._config is None:
            ConfigManager._config = self._load_config()

    def _load_config(self) -> AppConfig:
        """
        加载配置

        优先级（从低到高）：
        1. DEFAULT_CONFIG（默认值）
        2. config.yaml（配置文件）
        3. 环境变量

        Returns:
            AppConfig: 应用配置对象
        """
        # 从默认配置开始
        config_dict = self._deep_copy_dict(DEFAULT_CONFIG)

        # 尝试加载配置文件
        config_file = self._find_config_file()
        if config_file and config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    file_config = yaml.safe_load(f)
                    if file_config:
                        config_dict = self._merge_config(config_dict, file_config)
            except Exception as e:
                print(f"Warning: Failed to load config file: {e}")

        # 应用环境变量覆盖
        config_dict = self._apply_env_overrides(config_dict)

        return AppConfig.from_dict(config_dict)

    def _find_config_file(self) -> Optional[Path]:
        """
        查找配置文件

        查找顺序：
        1. 当前目录下的 config.yaml
        2. 项目根目录下的 config.yaml
        3. 用户目录下的 .death-discussion-silent-signal-miner/config.yaml
        """
        # 当前目录
        current_dir = Path.cwd()
        config_path = current_dir / "config.yaml"
        if config_path.exists():
            return config_path

        # 项目根目录（向上查找）
        project_root = current_dir
        for parent in current_dir.parents:
            config_path = parent / "config.yaml"
            if config_path.exists():
                return config_path
            # 检查是否是项目根目录（有 src/ 或 death-discussion-silent-signal-miner/）
            if (parent / "src").exists() or (parent.name == "death-discussion-silent-signal-miner"):
                project_root = parent
                break

        # 检查项目根目录
        config_path = project_root / "config.yaml"
        if config_path.exists():
            return config_path

        # 用户目录
        user_config = Path.home() / ".death-discussion-silent-signal-miner" / "config.yaml"
        if user_config.exists():
            return user_config

        return None

    def _merge_config(
        self,
        base: Dict[str, Any],
        override: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        递归合并配置字典

        Args:
            base: 基础配置
            override: 覆盖配置

        Returns:
            合并后的配置
        """
        result = self._deep_copy_dict(base)

        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_config(result[key], value)
            else:
                result[key] = value

        return result

    def _apply_env_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        应用环境变量覆盖

        支持的环境变量：
        - NLP_* -> nlp.*
        - SILENCE_* -> silence.*
        - LLM_* -> llm.*
        - LLM_API_KEY -> llm.api_key (特殊处理)
        - REPORT_* -> report.*
        - LOG_* -> logging.*
        - VALIDATION_* -> validation.*

        Args:
            config: 基础配置

        Returns:
            应用环境变量覆盖后的配置
        """
        result = self._deep_copy_dict(config)

        # NLP配置
        if "NLP_MIN_RISK_FACTOR_LENGTH" in os.environ:
            result.setdefault("nlp", {})["min_risk_factor_length"] = int(os.environ["NLP_MIN_RISK_FACTOR_LENGTH"])
        if "NLP_MAX_RISK_FACTOR_LENGTH" in os.environ:
            result.setdefault("nlp", {})["max_risk_factor_length"] = int(os.environ["NLP_MAX_RISK_FACTOR_LENGTH"])
        if "NLP_USE_KEYWORD_EXTRACTION" in os.environ:
            result.setdefault("nlp", {})["use_keyword_extraction"] = os.environ["NLP_USE_KEYWORD_EXTRACTION"].lower() == "true"
        if "NLP_TOP_K_KEYWORDS" in os.environ:
            result.setdefault("nlp", {})["top_k_keywords"] = int(os.environ["NLP_TOP_K_KEYWORDS"])
        if "NLP_ENABLE_NEGATION_DETECTION" in os.environ:
            result.setdefault("nlp", {})["enable_negation_detection"] = os.environ["NLP_ENABLE_NEGATION_DETECTION"].lower() == "true"
        if "NLP_ENABLE_FUZZY_MATCHING" in os.environ:
            result.setdefault("nlp", {})["enable_fuzzy_matching"] = os.environ["NLP_ENABLE_FUZZY_MATCHING"].lower() == "true"
        if "NLP_FUZZY_THRESHOLD" in os.environ:
            result.setdefault("nlp", {})["fuzzy_threshold"] = float(os.environ["NLP_FUZZY_THRESHOLD"])
        if "NLP_ENABLE_ABBREVIATION_EXPANSION" in os.environ:
            result.setdefault("nlp", {})["enable_abbreviation_expansion"] = os.environ["NLP_ENABLE_ABBREVIATION_EXPANSION"].lower() == "true"

        # 沉默检测配置
        if "SILENCE_MIN_SILENCE_YEARS" in os.environ:
            result.setdefault("silence", {})["min_silence_years"] = int(os.environ["SILENCE_MIN_SILENCE_YEARS"])
        if "SILENCE_THRESHOLD" in os.environ:
            result.setdefault("silence", {})["silence_threshold"] = float(os.environ["SILENCE_THRESHOLD"])
        if "SILENCE_DEFAULT_TOP_SILENCE" in os.environ:
            result.setdefault("silence", {})["default_top_silence"] = int(os.environ["SILENCE_DEFAULT_TOP_SILENCE"])

        # LLM配置
        if "LLM_PROVIDER" in os.environ:
            result.setdefault("llm", {})["provider"] = os.environ["LLM_PROVIDER"]
        if "LLM_MODEL" in os.environ:
            result.setdefault("llm", {})["model"] = os.environ["LLM_MODEL"]
        if "LLM_TEMPERATURE" in os.environ:
            result.setdefault("llm", {})["temperature"] = float(os.environ["LLM_TEMPERATURE"])
        if "LLM_MAX_TOKENS" in os.environ:
            result.setdefault("llm", {})["max_tokens"] = int(os.environ["LLM_MAX_TOKENS"])
        if "LLM_TIMEOUT" in os.environ:
            result.setdefault("llm", {})["timeout"] = int(os.environ["LLM_TIMEOUT"])
        if "LLM_MAX_RETRIES" in os.environ:
            result.setdefault("llm", {})["max_retries"] = int(os.environ["LLM_MAX_RETRIES"])
        if "LLM_RETRY_DELAY" in os.environ:
            result.setdefault("llm", {})["retry_delay"] = int(os.environ["LLM_RETRY_DELAY"])
        # API key 特殊处理
        if "OPENAI_API_KEY" in os.environ:
            result.setdefault("llm", {})["api_key"] = os.environ["OPENAI_API_KEY"]
            result.setdefault("llm", {})["provider"] = "openai"
        if "ANTHROPIC_API_KEY" in os.environ:
            result.setdefault("llm", {})["api_key"] = os.environ["ANTHROPIC_API_KEY"]
            result.setdefault("llm", {})["provider"] = "anthropic"

        # 报告配置
        if "REPORT_DEFAULT_FORMAT" in os.environ:
            result.setdefault("report", {})["default_format"] = os.environ["REPORT_DEFAULT_FORMAT"]
        if "REPORT_DEFAULT_THEME" in os.environ:
            result.setdefault("report", {})["default_theme"] = os.environ["REPORT_DEFAULT_THEME"]
        if "REPORT_INCLUDE_CHARTS" in os.environ:
            result.setdefault("report", {})["include_charts"] = os.environ["REPORT_INCLUDE_CHARTS"].lower() == "true"
        if "REPORT_INCLUDE_RECOMMENDATIONS" in os.environ:
            result.setdefault("report", {})["include_recommendations"] = os.environ["REPORT_INCLUDE_RECOMMENDATIONS"].lower() == "true"

        # 日志配置
        if "LOG_LEVEL" in os.environ:
            result.setdefault("logging", {})["level"] = os.environ["LOG_LEVEL"]
        if "LOG_FILE_ENABLED" in os.environ:
            result.setdefault("logging", {})["file_enabled"] = os.environ["LOG_FILE_ENABLED"].lower() == "true"
        if "LOG_FILE_PATH" in os.environ:
            result.setdefault("logging", {})["file_path"] = os.environ["LOG_FILE_PATH"]

        # 验证配置
        if "VALIDATION_SKIP_VALIDATION" in os.environ:
            result.setdefault("validation", {})["skip_validation"] = os.environ["VALIDATION_SKIP_VALIDATION"].lower() == "true"
        if "VALIDATION_ENCODING" in os.environ:
            result.setdefault("validation", {})["encoding"] = os.environ["VALIDATION_ENCODING"]
        if "VALIDATION_FALLBACK_ENCODING" in os.environ:
            result.setdefault("validation", {})["fallback_encoding"] = os.environ["VALIDATION_FALLBACK_ENCODING"]

        return result

    def _deep_copy_dict(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """深拷贝字典"""
        if isinstance(d, dict):
            return {k: self._deep_copy_dict(v) for k, v in d.items()}
        elif isinstance(d, list):
            return [self._deep_copy_dict(item) for item in d]
        else:
            return d

    def get_config(self) -> AppConfig:
        """获取配置对象"""
        return ConfigManager._config

    def reload(self) -> AppConfig:
        """重新加载配置"""
        ConfigManager._config = self._load_config()
        return ConfigManager._config

    @property
    def nlp(self) -> NLPConfig:
        """获取NLP配置"""
        return self.get_config().nlp

    @property
    def silence(self) -> SilenceConfig:
        """获取沉默检测配置"""
        return self.get_config().silence

    @property
    def llm(self) -> LLMConfig:
        """获取LLM配置"""
        return self.get_config().llm

    @property
    def report(self) -> ReportConfig:
        """获取报告配置"""
        return self.get_config().report

    @property
    def logging(self) -> LoggingConfig:
        """获取日志配置"""
        return self.get_config().logging

    @property
    def validation(self) -> ValidationConfig:
        """获取验证配置"""
        return self.get_config().validation


def get_config() -> AppConfig:
    """
    获取应用配置的快捷函数

    Returns:
        AppConfig: 应用配置对象
    """
    return ConfigManager().get_config()


def get_nlp_config() -> NLPConfig:
    """获取NLP配置"""
    return ConfigManager().nlp


def get_silence_config() -> SilenceConfig:
    """获取沉默检测配置"""
    return ConfigManager().silence


def get_llm_config() -> LLMConfig:
    """获取LLM配置"""
    return ConfigManager().llm


def get_report_config() -> ReportConfig:
    """获取报告配置"""
    return ConfigManager().report


def reload_config() -> AppConfig:
    """重新加载配置"""
    return ConfigManager().reload()


if __name__ == "__main__":
    # 测试配置加载
    print("=" * 60)
    print("配置管理测试")
    print("=" * 60)

    config = get_config()
    print(f"\nNLP配置:")
    print(f"  - min_risk_factor_length: {config.nlp.min_risk_factor_length}")
    print(f"  - enable_fuzzy_matching: {config.nlp.enable_fuzzy_matching}")
    print(f"  - fuzzy_threshold: {config.nlp.fuzzy_threshold}")

    print(f"\n沉默检测配置:")
    print(f"  - min_silence_years: {config.silence.min_silence_years}")
    print(f"  - silence_threshold: {config.silence.silence_threshold}")

    print(f"\nLLM配置:")
    print(f"  - provider: {config.llm.provider}")
    print(f"  - model: {config.llm.model}")
    print(f"  - timeout: {config.llm.timeout}")

    print(f"\n报告配置:")
    print(f"  - default_format: {config.report.default_format}")
    print(f"  - default_theme: {config.report.default_theme}")

    print(f"\n日志配置:")
    print(f"  - level: {config.logging.level}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
