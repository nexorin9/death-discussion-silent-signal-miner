"""
沉默原因推测模块

基于沉默特征（从未出现 vs 曾经出现又消失）推测高危因素被沉默的原因。
支持 LLM 生成和规则降级两种模式。
"""

import os
import re
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from models import SilentSignal, ImportanceLevel, RiskCategory, get_risk_category


class SilencePattern(Enum):
    """沉默模式枚举"""
    NEVER_MENTIONED = "从未提及"       # 从未在任何讨论中被提及
    ONCE_MENTIONED = "曾偶尔提及"      # 极少被提及
    DISAPPEARED = "曾经提及后消失"     # 曾经提过，后来消失了
    DECLINING = "提及频率下降"         # 提及频率逐年下降


@dataclass
class SilenceReason:
    """
    沉默原因推测结果

    Attributes:
        risk_factor: 风险因素名称
        pattern: 沉默模式
        primary_reason: 主要原因
        secondary_reasons: 次要原因列表
        confidence: 置信度 (0-1)
        evidence: 支持证据
        suggestion: 改进建议
    """
    risk_factor: str
    pattern: SilencePattern
    primary_reason: str
    secondary_reasons: List[str] = field(default_factory=list)
    confidence: float = 0.0
    evidence: List[str] = field(default_factory=list)
    suggestion: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "risk_factor": self.risk_factor,
            "pattern": self.pattern.value,
            "primary_reason": self.primary_reason,
            "secondary_reasons": self.secondary_reasons,
            "confidence": round(self.confidence, 2),
            "evidence": self.evidence,
            "suggestion": self.suggestion
        }


# 沉默原因规则库：基于风险类别和沉默模式的规则
SILENCE_REASON_RULES: Dict[str, Dict[SilencePattern, List[str]]] = {
    # 手术并发症
    RiskCategory.SURGICAL.value: {
        SilencePattern.NEVER_MENTIONED: [
            "该类并发症可能未被纳入科室常规讨论模板",
            "手术技术改进后关注度下降",
            "缺乏手术并发症的标准化上报流程"
        ],
        SilencePattern.DISAPPEARED: [
            "手术技术成熟后该并发症减少",
            "新的预防措施有效降低了发生率",
            "可能存在「报喜不报忧」的选择性记录"
        ],
    },
    # 感染相关
    RiskCategory.INFECTION.value: {
        SilencePattern.NEVER_MENTIONED: [
            "感染控制措施改进后关注度降低",
            "抗菌药物使用规范化降低了感染率",
            "感染类话题可能在多学科讨论中分散处理"
        ],
        SilencePattern.DISAPPEARED: [
            "院感防控加强后感染率显著下降",
            "感染被视为「不可避免」而不再深入讨论",
            "可能存在感染漏报或归因于其他死因"
        ],
    },
    # 用药错误
    RiskCategory.MEDICATION.value: {
        SilencePattern.NEVER_MENTIONED: [
            "用药安全意识培训后错误减少",
            "药学监护介入减少了用药错误被单独讨论",
            "用药错误敏感性强，容易被内部处理"
        ],
        SilencePattern.DISAPPEARED: [
            "处方审核系统上线后用药错误减少",
            "临床药师介入使用药问题在会诊中解决",
            "「药品不良反应」可能替代了「用药错误」的讨论"
        ],
    },
    # 诊断延误
    RiskCategory.DIAGNOSTIC.value: {
        SilencePattern.NEVER_MENTIONED: [
            "诊断技术进步后延误案例减少",
            "诊断延误涉及责任归属，讨论敏感度高",
            "科室可能倾向于讨论客观因素而非延误"
        ],
        SilencePattern.DISAPPEARED: [
            "辅助检查手段丰富后诊断准确性提高",
            "诊断工具普及减少了延误",
            "延误讨论可能被「病情复杂」叙事替代"
        ],
    },
    # 监测缺失
    RiskCategory.MONITORING.value: {
        SilencePattern.NEVER_MENTIONED: [
            "监测设备普及后监测缺失减少",
            "监测标准操作流程(SOP)完善",
            "监测缺失常被归因于「护理观察」而非讨论重点"
        ],
        SilencePattern.DISAPPEARED: [
            "监护设备升级后监测参数更完整",
            "监测数据自动记录减少了人工缺失",
            "远程监护系统上线减少了监测盲区"
        ],
    },
}

# 通用沉默原因
GENERIC_NEVER_MENTIONED_REASONS = [
    "该风险因素可能未被纳入科室死亡讨论的标准检查清单",
    "讨论记录可能存在选择性记录，倾向于讨论「可解释」的死因",
    "临床指南或教科书更新后，部分传统风险因素关注度下降",
    "该风险因素可能与其他死因合并讨论，未单独列出",
    "科室文化倾向于讨论「做了什么」而非「漏了什么」"
]

GENERIC_DISAPPEARED_REASONS = [
    "医疗技术进步使该风险的实际发生率下降",
    "科室引入了新的预防措施，但未在讨论中记录这一变化",
    "可能存在「近因偏差」，只讨论最近的教训",
    "该风险曾被强调，但后续强调其他风险后被遗忘",
    "科室人员更替后，新团队不了解该风险的历史背景"
]

# 重要性等级与沉默原因关联
IMPORTANCE_SILENCE_CORRELATION = {
    ImportanceLevel.CRITICAL: {
        "never": "关键风险因素从未被讨论，提示系统性盲区或记录缺失",
        "disappeared": "关键风险因素曾被讨论但近年消失，需警惕是否真的消失了"
    },
    ImportanceLevel.HIGH: {
        "never": "重要风险因素的长期沉默可能反映培训或流程缺口",
        "disappeared": "重要风险因素的提及减少需结合实际发生率判断"
    },
    ImportanceLevel.MODERATE: {
        "never": "中等重要风险因素的沉默可能反映关注度分配不均",
        "disappeared": "中等风险提及下降可能与预防措施有效有关"
    },
    ImportanceLevel.LOW: {
        "never": "一般风险因素的沉默通常不需要特别关注",
        "disappeared": "一般风险提及减少可能反映临床关注点的正常转移"
    }
}


def determine_silence_pattern(
    risk_factor: str,
    silent_signals: List[SilentSignal],
    yearly_mentions: Optional[Dict[int, List[str]]] = None
) -> SilencePattern:
    """
    判断沉默模式

    Args:
        risk_factor: 风险因素名称
        silent_signals: 所有沉默信号列表（包含历史提及信息）
        yearly_mentions: 年度提及记录（可选）

    Returns:
        沉默模式
    """
    # 这里简化处理：从未出现为NEVER_MENTIONED
    # 实际实现中可以通过 yearly_mentions 判断是否曾经提及
    return SilencePattern.NEVER_MENTIONED


def generate_rule_based_reason(
    risk_factor: str,
    pattern: SilencePattern,
    importance: ImportanceLevel,
    department: Optional[str] = None,
    discussion_summary: Optional[str] = None
) -> SilenceReason:
    """
    基于规则推测沉默原因（降级策略）

    Args:
        risk_factor: 风险因素名称
        pattern: 沉默模式
        importance: 重要性等级
        department: 科室名称（可选）
        discussion_summary: 讨论记录摘要（可选）

    Returns:
        沉默原因推测结果
    """
    category = get_risk_category(risk_factor)
    category_value = category.value if category else RiskCategory.OTHER.value

    # 获取该类别的特定规则
    category_rules = SILENCE_REASON_RULES.get(category_value, {})

    # 选择候选原因列表
    if pattern == SilencePattern.NEVER_MENTIONED:
        specific_reasons = category_rules.get(SilencePattern.NEVER_MENTIONED, [])
        generic_reasons = GENERIC_NEVER_MENTIONED_REASONS
        evidence_templates = [
            f"该风险因素「{risk_factor}」在所有讨论记录中从未被提及",
            f"它属于{category_value}类别，该类别在死亡讨论中的出现频率不一",
            f"该因素的重要性等级为{importance.value}级"
        ]
    else:
        specific_reasons = category_rules.get(SilencePattern.DISAPPEARED, [])
        generic_reasons = GENERIC_DISAPPEARED_REASONS
        evidence_templates = [
            f"该风险因素「{risk_factor}」在历史讨论中曾被提及，但近年消失",
            f"它属于{category_value}类别",
            f"该因素的重要性等级为{importance.value}级"
        ]

    # 选择主要原因（优先级：类别特定 > 通用）
    if specific_reasons:
        primary_reason = specific_reasons[0]
        secondary_reasons = specific_reasons[1:] + generic_reasons[:2]
    else:
        primary_reason = generic_reasons[0]
        secondary_reasons = generic_reasons[1:3]

    # 生成改进建议
    if importance == ImportanceLevel.CRITICAL:
        suggestion = f"建议在死亡讨论模板中强制加入「{risk_factor}」的检查项，确保每次讨论都覆盖该风险因素"
    elif importance == ImportanceLevel.HIGH:
        suggestion = f"建议在科室培训中强调{risk_factor}的识别和讨论，并将其纳入讨论自检表"
    else:
        suggestion = f"建议在条件允许时，将{risk_factor}纳入死亡讨论的常规检查范围"

    # 计算置信度
    confidence = 0.5 if pattern == SilencePattern.NEVER_MENTIONED else 0.4
    if specific_reasons:
        confidence += 0.2

    return SilenceReason(
        risk_factor=risk_factor,
        pattern=pattern,
        primary_reason=primary_reason,
        secondary_reasons=secondary_reasons[:3],
        confidence=min(confidence, 0.9),
        evidence=evidence_templates,
        suggestion=suggestion
    )


def generate_llm_reason(
    risk_factor: str,
    pattern: SilencePattern,
    importance: ImportanceLevel,
    department: Optional[str] = None,
    discussion_summary: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "gpt-3.5-turbo"
) -> SilenceReason:
    """
    使用 LLM 生成沉默原因（需要真实 API 调用）

    Args:
        risk_factor: 风险因素名称
        pattern: 沉默模式
        importance: 重要性等级
        department: 科室名称
        discussion_summary: 讨论记录摘要
        api_key: OpenAI API Key
        model: 模型名称

    Returns:
        沉默原因推测结果
    """
    try:
        from openai import OpenAI
    except ImportError:
        # 降级到规则推测
        return generate_rule_based_reason(
            risk_factor, pattern, importance, department, discussion_summary
        )

    if not api_key:
        api_key = os.environ.get("OPENAI_API_KEY", "")

    if not api_key:
        # 降级到规则推测
        return generate_rule_based_reason(
            risk_factor, pattern, importance, department, discussion_summary
        )

    client = OpenAI(api_key=api_key)

    # 构建 prompt
    prompt = _build_llm_prompt(
        risk_factor, pattern, importance, department, discussion_summary
    )

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一位医院质控科专家，擅长分析死亡病例讨论记录中的系统性盲区。你的分析应该客观、专业、简洁，符合中国医院实务习惯。不要使用西方式的法律/法庭隐喻。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=500
        )

        result_text = response.choices[0].message.content.strip()

        # 解析 LLM 返回结果
        return _parse_llm_result(
            risk_factor, pattern, importance, result_text
        )

    except Exception as e:
        # LLM 调用失败，降级到规则推测
        print(f"[警告] LLM 调用失败: {e}，使用规则降级策略")
        return generate_rule_based_reason(
            risk_factor, pattern, importance, department, discussion_summary
        )


def _build_llm_prompt(
    risk_factor: str,
    pattern: SilencePattern,
    importance: ImportanceLevel,
    department: Optional[str],
    discussion_summary: Optional[str]
) -> str:
    """构建 LLM prompt"""

    dept_info = f"涉及科室：{department}" if department else "涉及多科室"
    pattern_desc = "从未在任何讨论中被提及" if pattern == SilencePattern.NEVER_MENTIONED else "曾被提及但近年消失"

    prompt = f"""
死亡病例讨论记录中，风险因素「{risk_factor}」呈现沉默模式：{pattern_desc}。
重要性等级：{importance.value}级。{dept_info}。

请分析该风险因素被系统性忽略的可能原因，要求：
1. 给出 1-2 条最可能的主要原因（简洁明了，每条不超过 30 字）
2. 给出 2-3 条次要原因或可能的混淆因素
3. 最后给出一条具体的改进建议（可操作性强）

格式要求：
- 主要原因：[原因1]|[原因2]
- 次要原因：[原因1],[原因2],[原因3]
- 改进建议：[建议]
- 置信度：[0.0-1.0之间的小数]

请用中文回答。
"""
    return prompt


def _parse_llm_result(
    risk_factor: str,
    pattern: SilencePattern,
    importance: ImportanceLevel,
    result_text: str
) -> SilenceReason:
    """解析 LLM 返回结果"""

    lines = result_text.split("\n")
    primary_reasons = []
    secondary_reasons = []
    suggestion = ""
    confidence = 0.6

    for line in lines:
        line = line.strip()
        if line.startswith("主要原因"):
            content = line.split("：", 1)[-1].split("|")
            primary_reasons = [r.strip() for r in content if r.strip()]
        elif line.startswith("次要原因"):
            content = line.split("：", 1)[-1].split(",")
            secondary_reasons = [r.strip() for r in content if r.strip()]
        elif line.startswith("改进建议"):
            suggestion = line.split("：", 1)[-1].strip()
        elif line.startswith("置信度"):
            try:
                confidence = float(line.split("：", 1)[-1].strip())
            except ValueError:
                confidence = 0.6

    # 如果解析失败，使用默认原因
    if not primary_reasons:
        rule_result = generate_rule_based_reason(
            risk_factor, pattern, importance
        )
        return rule_result

    return SilenceReason(
        risk_factor=risk_factor,
        pattern=pattern,
        primary_reason=primary_reasons[0] if primary_reasons else "分析中",
        secondary_reasons=secondary_reasons[:3],
        confidence=min(confidence, 0.95),
        evidence=[f"LLM分析结果：{result_text[:100]}..."],
        suggestion=suggestion
    )


def generate_silence_reason(
    risk_factor: str,
    pattern: SilencePattern,
    importance: ImportanceLevel,
    department: Optional[str] = None,
    discussion_summary: Optional[str] = None,
    use_llm: bool = False,
    api_key: Optional[str] = None,
    model: str = "gpt-3.5-turbo"
) -> SilenceReason:
    """
    生成沉默原因的主函数

    Args:
        risk_factor: 风险因素名称
        pattern: 沉默模式
        importance: 重要性等级
        department: 科室名称
        discussion_summary: 讨论记录摘要
        use_llm: 是否使用 LLM（默认 False，使用规则）
        api_key: OpenAI API Key
        model: 模型名称

    Returns:
        沉默原因推测结果
    """
    if use_llm:
        return generate_llm_reason(
            risk_factor=risk_factor,
            pattern=pattern,
            importance=importance,
            department=department,
            discussion_summary=discussion_summary,
            api_key=api_key,
            model=model
        )
    else:
        return generate_rule_based_reason(
            risk_factor=risk_factor,
            pattern=pattern,
            importance=importance,
            department=department,
            discussion_summary=discussion_summary
        )


def batch_generate_silence_reasons(
    silent_signals: List[SilentSignal],
    use_llm: bool = False,
    api_key: Optional[str] = None,
    department_map: Optional[Dict[str, str]] = None
) -> List[SilenceReason]:
    """
    批量生成沉默原因

    Args:
        silent_signals: 沉默信号列表
        use_llm: 是否使用 LLM
        api_key: API Key
        department_map: 风险因素到科室的映射

    Returns:
        沉默原因列表
    """
    reasons = []

    for signal in silent_signals:
        # 确定沉默模式
        if signal.silence_years is not None and signal.silence_years > 0:
            # 检查是否曾经出现过（通过 occurrence_count）
            if signal.occurrence_count > 0 and signal.silence_years is not None:
                pattern = SilencePattern.DISAPPEARED
            else:
                pattern = SilencePattern.NEVER_MENTIONED
        else:
            pattern = SilencePattern.NEVER_MENTIONED

        # 获取科室信息
        dept = None
        if department_map and signal.risk_factor in department_map:
            dept = department_map[signal.risk_factor]
        elif signal.affected_departments:
            dept = signal.affected_departments[0]

        reason = generate_silence_reason(
            risk_factor=signal.risk_factor,
            pattern=pattern,
            importance=signal.importance_level,
            department=dept,
            discussion_summary=None,
            use_llm=use_llm,
            api_key=api_key
        )

        # 更新沉默信号的 probable_silence_reason
        signal.probable_silence_reason = reason.primary_reason

        reasons.append(reason)

    return reasons


if __name__ == "__main__":
    # 测试代码
    print("=" * 60)
    print("沉默原因推测模块测试")
    print("=" * 60)

    # 模拟沉默信号
    from models import SilentSignal, ImportanceLevel

    test_signals = [
        SilentSignal(
            risk_factor="肺部感染",
            occurrence_count=5,
            importance_level=ImportanceLevel.HIGH,
            affected_departments=["ICU", "心内科"],
            silence_years=2,
            silence_score=65.0
        ),
        SilentSignal(
            risk_factor="用药错误",
            occurrence_count=3,
            importance_level=ImportanceLevel.CRITICAL,
            affected_departments=["药剂科"],
            silence_years=5,
            silence_score=80.0
        ),
        SilentSignal(
            risk_factor="营养支持缺失",
            occurrence_count=2,
            importance_level=ImportanceLevel.MODERATE,
            affected_departments=["消化内科"],
            silence_years=3,
            silence_score=50.0
        ),
    ]

    # 批量生成（规则模式）
    print("\n【规则模式批量生成】")
    reasons = batch_generate_silence_reasons(test_signals, use_llm=False)

    for reason in reasons:
        print(f"\n风险因素: {reason.risk_factor}")
        print(f"  模式: {reason.pattern.value}")
        print(f"  主要原因: {reason.primary_reason}")
        print(f"  次要原因: {', '.join(reason.secondary_reasons)}")
        print(f"  置信度: {reason.confidence}")
        print(f"  建议: {reason.suggestion}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
