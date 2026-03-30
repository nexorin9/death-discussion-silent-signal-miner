"""
LLM 集成层模块

封装 LLM API 调用，支持 OpenAI 兼容接口。
提供流式/非流式输出、错误处理、重试机制和 mock/dry-run 模式。
"""

import os
import time
import logging
from typing import Optional, Dict, Any, List, Iterator, Union
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class LLMProvider(Enum):
    """LLM 提供商枚举"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    DUMMY = "dummy"  # mock 模式


@dataclass
class LLMResponse:
    """LLM 响应数据类"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    raw_response: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "model": self.model,
            "usage": self.usage,
            "finish_reason": self.finish_reason
        }


@dataclass
class LLMConfig:
    """LLM 配置数据类"""
    provider: LLMProvider = LLMProvider.OPENAI
    model: str = "gpt-3.5-turbo"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    timeout: int = 60
    max_retries: int = 3
    retry_delay: float = 1.0
    temperature: float = 0.3
    max_tokens: int = 1000
    stream: bool = False

    @classmethod
    def from_env(cls) -> "LLMConfig":
        """从环境变量创建配置"""
        config = cls()

        # 读取 API key
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")

        config.api_key = api_key or None
        config.base_url = os.environ.get("OPENAI_BASE_URL", None)

        # 读取模型
        model = os.environ.get("LLM_MODEL", "")
        if model:
            config.model = model

        # 读取提供商
        provider = os.environ.get("LLM_PROVIDER", "openai").lower()
        if provider == "anthropic":
            config.provider = LLMProvider.ANTHROPIC
        elif provider == "dummy" or not config.api_key:
            config.provider = LLMProvider.DUMMY

        # 读取其他配置
        try:
            config.timeout = int(os.environ.get("LLM_TIMEOUT", "60"))
            config.max_retries = int(os.environ.get("LLM_MAX_RETRIES", "3"))
            config.retry_delay = float(os.environ.get("LLM_RETRY_DELAY", "1.0"))
            config.temperature = float(os.environ.get("LLM_TEMPERATURE", "0.3"))
            config.max_tokens = int(os.environ.get("LLM_MAX_TOKENS", "1000"))
        except ValueError:
            pass

        return config


class LLMClient:
    """
    LLM 客户端封装类

    支持 OpenAI 兼容 API、错误处理、重试机制和 mock/dry-run 模式。
    """

    def __init__(self, config: Optional[LLMConfig] = None):
        """
        初始化 LLM 客户端

        Args:
            config: LLM 配置，默认从环境变量加载
        """
        self.config = config or LLMConfig.from_env()
        self._client = None
        self._initialize_client()

    def _initialize_client(self) -> None:
        """初始化底层客户端"""
        if self.config.provider == LLMProvider.DUMMY:
            logger.info("LLM 配置为 mock 模式，将使用模拟响应")
            return

        if self.config.provider == LLMProvider.OPENAI:
            try:
                from openai import OpenAI
                kwargs = {
                    "api_key": self.config.api_key,
                    "timeout": self.config.timeout,
                    "max_retries": self.config.max_retries,
                }
                if self.config.base_url:
                    kwargs["base_url"] = self.config.base_url
                self._client = OpenAI(**kwargs)
                logger.info(f"LLM 客户端初始化成功，使用模型: {self.config.model}")
            except ImportError:
                logger.warning("openai 包未安装，降级到 mock 模式")
                self.config.provider = LLMProvider.DUMMY

        elif self.config.provider == LLMProvider.ANTHROPIC:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(
                    api_key=self.config.api_key,
                    timeout=self.config.timeout,
                )
                logger.info(f"Anthropic 客户端初始化成功，使用模型: {self.config.model}")
            except ImportError:
                logger.warning("anthropic 包未安装，降级到 mock 模式")
                self.config.provider = LLMProvider.DUMMY

    def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[LLMResponse, Iterator[LLMResponse]]:
        """
        发送聊天请求

        Args:
            messages: 消息列表，格式为 [{"role": "user", "content": "..."}]
            model: 模型名称（可选，默认使用配置中的模型）
            temperature: 温度参数（可选）
            max_tokens: 最大 token 数（可选）
            stream: 是否流式输出（可选）
            **kwargs: 其他参数

        Returns:
            LLMResponse 或流式迭代器
        """
        if stream:
            return self._chat_stream(
                messages, model, temperature, max_tokens, **kwargs
            )
        return self._chat_sync(
            messages, model, temperature, max_tokens, **kwargs
        )

    def _chat_sync(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> LLMResponse:
        """同步聊天请求"""
        model = model or self.config.model
        temperature = temperature if temperature is not None else self.config.temperature
        max_tokens = max_tokens or self.config.max_tokens

        # Mock 模式
        if self.config.provider == LLMProvider.DUMMY:
            return self._generate_mock_response(messages, model, **kwargs)

        # OpenAI 格式
        if self.config.provider == LLMProvider.OPENAI:
            return self._call_openai(messages, model, temperature, max_tokens, **kwargs)

        # Anthropic 格式
        if self.config.provider == LLMProvider.ANTHROPIC:
            return self._call_anthropic(messages, model, temperature, max_tokens, **kwargs)

        raise ValueError(f"不支持的 LLM 提供商: {self.config.provider}")

    def _chat_stream(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> Iterator[LLMResponse]:
        """流式聊天请求"""
        model = model or self.config.model
        temperature = temperature if temperature is not None else self.config.temperature
        max_tokens = max_tokens or self.config.max_tokens

        if self.config.provider == LLMProvider.DUMMY:
            # Mock 流式输出
            response = self._generate_mock_response(messages, model, **kwargs)
            yield response
            return

        if self.config.provider == LLMProvider.OPENAI:
            try:
                stream = self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                    **kwargs
                )
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        yield LLMResponse(
                            content=content,
                            model=model,
                            usage={},
                            finish_reason="length",
                            raw_response=chunk.model_dump() if hasattr(chunk, 'model_dump') else None
                        )
                return
            except Exception as e:
                logger.error(f"OpenAI 流式调用失败: {e}")
                # 降级到 mock
                response = self._generate_mock_response(messages, model, **kwargs)
                yield response

    def _call_openai(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs
    ) -> LLMResponse:
        """调用 OpenAI API"""
        last_error = None
        for attempt in range(self.config.max_retries):
            try:
                response = self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )

                return LLMResponse(
                    content=response.choices[0].message.content or "",
                    model=response.model,
                    usage={
                        "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                        "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                        "total_tokens": response.usage.total_tokens if response.usage else 0,
                    },
                    finish_reason=response.choices[0].finish_reason or "stop",
                    raw_response=response.model_dump() if hasattr(response, 'model_dump') else None
                )

            except Exception as e:
                last_error = e
                logger.warning(f"OpenAI API 调用失败 (尝试 {attempt + 1}/{self.config.max_retries}): {e}")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay * (attempt + 1))

        # 所有重试都失败，返回 mock 响应
        logger.error(f"OpenAI API 调用最终失败: {last_error}")
        return self._generate_mock_response(messages, model, error=str(last_error))

    def _call_anthropic(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs
    ) -> LLMResponse:
        """调用 Anthropic API"""
        last_error = None

        # 将 messages 转换为 Anthropic 格式
        system_message = ""
        anthropic_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_message = msg.get("content", "")
            else:
                anthropic_messages.append({
                    "role": "user" if msg.get("role") == "user" else "assistant",
                    "content": msg.get("content", "")
                })

        for attempt in range(self.config.max_retries):
            try:
                response = self._client.messages.create(
                    model=model,
                    system=system_message,
                    messages=anthropic_messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )

                return LLMResponse(
                    content=response.content[0].text if response.content else "",
                    model=response.model,
                    usage={
                        "input_tokens": response.usage.input_tokens if hasattr(response.usage, 'input_tokens') else 0,
                        "output_tokens": response.usage.output_tokens if hasattr(response.usage, 'output_tokens') else 0,
                    },
                    finish_reason=response.stop_reason or "stop",
                    raw_response=response.model_dump() if hasattr(response, 'model_dump') else None
                )

            except Exception as e:
                last_error = e
                logger.warning(f"Anthropic API 调用失败 (尝试 {attempt + 1}/{self.config.max_retries}): {e}")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay * (attempt + 1))

        # 所有重试都失败
        logger.error(f"Anthropic API 调用最终失败: {last_error}")
        return self._generate_mock_response(messages, model, error=str(last_error))

    def _generate_mock_response(
        self,
        messages: List[Dict[str, str]],
        model: str,
        error: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """
        生成 mock 响应（用于 dry-run 模式或 API 不可用时）

        Args:
            messages: 消息列表
            model: 模型名称
            error: 错误信息（如果有）

        Returns:
            模拟的 LLM 响应
        """
        if error:
            logger.info(f"[Mock 模式] 模拟错误响应: {error[:50]}...")

        # 获取用户消息
        user_message = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                user_message = msg.get("content", "")
                break

        # 生成模拟响应
        mock_content = self._build_mock_content(user_message)

        return LLMResponse(
            content=mock_content,
            model=model,
            usage={
                "prompt_tokens": len(user_message) // 4,
                "completion_tokens": len(mock_content) // 4,
                "total_tokens": (len(user_message) + len(mock_content)) // 4,
            },
            finish_reason="stop",
            raw_response={"mock": True, "error": error}
        )

    def _build_mock_content(self, user_message: str) -> str:
        """
        根据用户消息构建 mock 响应内容

        Args:
            user_message: 用户消息

        Returns:
            模拟的响应内容
        """
        # 简单的关键词匹配生成相关响应
        message_lower = user_message.lower()

        if "沉默" in user_message or "风险" in user_message:
            return """主要原因：该风险因素可能未被纳入科室死亡讨论的标准检查清单
次要原因：讨论记录可能存在选择性记录，倾向于讨论「可解释」的死因；该风险因素可能与其他死因合并讨论，未单独列出
改进建议：建议在死亡讨论模板中强制加入该风险因素的检查项
置信度：0.65"""
        elif "分析" in user_message or "原因" in user_message:
            return """主要原因：医疗技术进步使该风险的实际发生率下降
次要原因：科室引入了新的预防措施，但未在讨论中记录这一变化；可能存在「近因偏差」，只讨论最近的教训
改进建议：建议在科室培训中强调该风险因素的识别和讨论
置信度：0.60"""
        else:
            return """主要原因：该风险因素可能未被纳入科室常规讨论模板
次要原因：讨论记录可能存在选择性记录
改进建议：建议将该风险因素纳入死亡讨论的常规检查范围
置信度：0.55"""

    def is_dry_run(self) -> bool:
        """检查是否处于 dry-run 模式"""
        return self.config.provider == LLMProvider.DUMMY or not self.config.api_key

    def get_config(self) -> LLMConfig:
        """获取当前配置"""
        return self.config


def get_default_client() -> LLMClient:
    """获取默认的 LLM 客户端（单例模式）"""
    if not hasattr(get_default_client, "_client"):
        get_default_client._client = LLMClient()
    return get_default_client._client


# 便捷函数
def chat(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 1000,
    **kwargs
) -> LLMResponse:
    """
    便捷的聊天函数

    Args:
        messages: 消息列表
        model: 模型名称
        temperature: 温度参数
        max_tokens: 最大 token 数
        **kwargs: 其他参数

    Returns:
        LLM 响应
    """
    client = get_default_client()
    return client.chat(
        messages=messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs
    )


if __name__ == "__main__":
    # 测试代码
    print("=" * 60)
    print("LLM 客户端测试")
    print("=" * 60)

    # 测试配置加载
    config = LLMConfig.from_env()
    print(f"\n当前配置:")
    print(f"  提供商: {config.provider.value}")
    print(f"  模型: {config.model}")
    print(f"  API Key: {'已设置' if config.api_key else '未设置'}")
    print(f"  超时: {config.timeout}s")
    print(f"  重试次数: {config.max_retries}")

    # 测试客户端初始化
    client = LLMClient(config)
    print(f"\n客户端状态:")
    print(f"  Dry-run 模式: {client.is_dry_run()}")

    # 测试聊天功能
    test_messages = [
        {"role": "system", "content": "你是一位医院质控科专家，擅长分析死亡病例讨论记录中的系统性盲区。"},
        {"role": "user", "content": "分析以下风险因素被系统性忽略的可能原因：肺部感染。重要性等级为高。"}
    ]

    print(f"\n发送测试请求...")
    response = client.chat(
        messages=test_messages,
        temperature=0.3,
        max_tokens=500
    )

    print(f"\n收到响应:")
    print(f"  模型: {response.model}")
    print(f"  内容长度: {len(response.content)} 字符")
    print(f"  使用量: {response.usage}")
    print(f"  完成原因: {response.finish_reason}")
    print(f"\n内容预览:")
    print(response.content[:200] + "..." if len(response.content) > 200 else response.content)

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
