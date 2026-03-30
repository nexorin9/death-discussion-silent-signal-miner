"""
数据模型定义模块

定义死亡讨论分析系统使用的数据结构和类型注解。
"""

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Dict, Any
from enum import Enum


class RiskCategory(Enum):
    """高危因素类别枚举"""
    SURGICAL = "手术并发症"
    INFECTION = "感染相关"
    MEDICATION = "用药错误"
    DIAGNOSTIC = "诊断延误"
    MONITORING = "监测缺失"
    NUTRITION = "营养支持"
    COAGULATION = "凝血功能"
    RESPIRATORY = "呼吸系统"
    CARDIOVASCULAR = "心血管系统"
    NEUROLOGICAL = "神经系统"
    RENAL = "肾功能"
    HEMATOLOGICAL = "血液系统"
    GASTROINTESTINAL = "消化系统"
    METABOLIC = "代谢紊乱"
    OTHER = "其他"


class ImportanceLevel(Enum):
    """重要性等级枚举"""
    CRITICAL = "关键"
    HIGH = "重要"
    MODERATE = "中等"
    LOW = "一般"


@dataclass
class DeathDiscussion:
    """
    死亡病例讨论记录数据类

    Attributes:
        date: 讨论日期
        department: 科室名称
        discussion_text: 讨论文本内容
        mentioned_risks: 提到的高危因素列表
        raw_risks: 原始提到的高危因素字符串
    """
    date: date
    department: str
    discussion_text: str
    mentioned_risks: List[str] = field(default_factory=list)
    raw_risks: str = ""

    def __post_init__(self):
        """初始化后处理，确保 mentioned_risks 被正确解析"""
        if not self.mentioned_risks and self.raw_risks:
            self.mentioned_risks = [r.strip() for r in self.raw_risks.split(";") if r.strip()]

    @property
    def year(self) -> int:
        """获取讨论年份"""
        return self.date.year

    @property
    def discussion_length(self) -> int:
        """获取讨论文本长度"""
        return len(self.discussion_text)


@dataclass
class ClinicalKnowledge:
    """
    临床知识库数据类

    Attributes:
        disease: 病种名称
        department: 科室名称
        expected_risks: 应讨论的高危因素列表
        source: 来源依据
        raw_risks: 原始高危因素字符串
    """
    disease: str
    department: str
    expected_risks: List[str] = field(default_factory=list)
    source: str = ""
    raw_risks: str = ""

    def __post_init__(self):
        """初始化后处理，确保 expected_risks 被正确解析"""
        if not self.expected_risks and self.raw_risks:
            self.expected_risks = [r.strip() for r in self.raw_risks.split(";") if r.strip()]

    def get_risk_categories(self, risk_category_map: Dict[str, RiskCategory]) -> List[RiskCategory]:
        """获取该病种对应的风险类别列表"""
        categories = set()
        for risk in self.expected_risks:
            if risk in risk_category_map:
                categories.add(risk_category_map[risk])
        return list(categories)


@dataclass
class SilentSignal:
    """
    沉默信号数据类

    表示一个被系统性忽略的高危因素

    Attributes:
        risk_factor: 沉默的风险因素名称
        occurrence_count: 在知识库中出现但讨论中从未提及的次数
        importance_level: 重要性等级
        probable_silence_reason: 推测的沉默原因
        affected_diseases: 受影响的病种列表
        affected_departments: 受影响的科室列表
        silence_years: 沉默的年数（如果能计算的话）
        silence_score: 沉默程度评分 (0-100)
    """
    risk_factor: str
    occurrence_count: int = 0
    importance_level: ImportanceLevel = ImportanceLevel.MODERATE
    probable_silence_reason: str = ""
    affected_diseases: List[str] = field(default_factory=list)
    affected_departments: List[str] = field(default_factory=list)
    silence_years: Optional[int] = None
    silence_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "risk_factor": self.risk_factor,
            "occurrence_count": self.occurrence_count,
            "importance_level": self.importance_level.value,
            "probable_silence_reason": self.probable_silence_reason,
            "affected_diseases": self.affected_diseases,
            "affected_departments": self.affected_departments,
            "silence_years": self.silence_years,
            "silence_score": self.silence_score
        }


@dataclass
class DepartmentSilence:
    """
    科室沉默分析数据类

    Attributes:
        department: 科室名称
        total_discussions: 总讨论数
        total_expected_risks: 应讨论高危因素总数
        total_mentioned_risks: 实际提到的高危因素总数
        silent_risks: 沉默的高危因素列表
        silence_rate: 沉默率
        most_silent_categories: 最沉默的风险类别
    """
    department: str
    total_discussions: int = 0
    total_expected_risks: int = 0
    total_mentioned_risks: int = 0
    silent_risks: List[SilentSignal] = field(default_factory=list)
    silence_rate: float = 0.0
    most_silent_categories: List[RiskCategory] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "department": self.department,
            "total_discussions": self.total_discussions,
            "total_expected_risks": self.total_expected_risks,
            "total_mentioned_risks": self.total_mentioned_risks,
            "silence_rate": round(self.silence_rate, 2),
            "most_silent_categories": [c.value for c in self.most_silent_categories]
        }


@dataclass
class ReportSection:
    """
    报告章节数据类

    Attributes:
        title: 章节标题
        content: 章节内容（富文本或纯文本）
        section_type: 章节类型
        data: 章节关联的数据
        order: 显示顺序
    """
    title: str
    content: str = ""
    section_type: str = "text"
    data: Optional[Dict[str, Any]] = None
    order: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "title": self.title,
            "content": self.content,
            "section_type": self.section_type,
            "data": self.data,
            "order": self.order
        }


@dataclass
class AnalysisReport:
    """
    完整分析报告数据类

    Attributes:
        generated_date: 报告生成日期
        data_period: 数据时间范围
        total_discussions: 总讨论数
        total_diseases: 覆盖病种数
        total_departments: 覆盖科室数
        executive_summary: 执行摘要
        silence_rankings: 沉默风险因素排名
        department_comparisons: 科室对比
        temporal_trends: 时间趋势
        recommendations: 改进建议
        sections: 报告章节列表
    """
    generated_date: date = field(default_factory=date.today)
    data_period: str = ""
    total_discussions: int = 0
    total_diseases: int = 0
    total_departments: int = 0
    executive_summary: str = ""
    silence_rankings: List[SilentSignal] = field(default_factory=list)
    department_comparisons: List[DepartmentSilence] = field(default_factory=list)
    temporal_trends: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)
    sections: List[ReportSection] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "generated_date": self.generated_date.isoformat(),
            "data_period": self.data_period,
            "total_discussions": self.total_discussions,
            "total_diseases": self.total_diseases,
            "total_departments": self.total_departments,
            "executive_summary": self.executive_summary,
            "silence_rankings": [s.to_dict() for s in self.silence_rankings],
            "department_comparisons": [d.to_dict() for d in self.department_comparisons],
            "temporal_trends": self.temporal_trends,
            "recommendations": self.recommendations,
            "sections": [s.to_dict() for s in self.sections]
        }


@dataclass
class RiskExtractionResult:
    """
    风险因素提取结果数据类

    Attributes:
        original_text: 原始讨论文本
        extracted_risks: 提取到的高危因素列表
        categories: 对应的风险类别
        confidence_scores: 各因素的置信度
    """
    original_text: str
    extracted_risks: List[str] = field(default_factory=list)
    categories: List[RiskCategory] = field(default_factory=list)
    confidence_scores: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "original_text": self.original_text,
            "extracted_risks": self.extracted_risks,
            "categories": [c.value for c in self.categories],
            "confidence_scores": self.confidence_scores
        }


# 风险因素到类别的映射表
RISK_CATEGORY_MAP: Dict[str, RiskCategory] = {
    # 手术并发症
    "手术并发症": RiskCategory.SURGICAL,
    "支架内血栓": RiskCategory.SURGICAL,
    "支架内血栓形成": RiskCategory.SURGICAL,
    "冠脉穿孔": RiskCategory.SURGICAL,
    "无复流现象": RiskCategory.SURGICAL,
    "心脏压塞": RiskCategory.SURGICAL,

    # 感染相关
    "肺部感染": RiskCategory.INFECTION,
    "多重耐药菌感染": RiskCategory.INFECTION,
    "重症感染": RiskCategory.INFECTION,
    "感染性休克": RiskCategory.INFECTION,
    "预防性用药缺失": RiskCategory.INFECTION,
    "预防性抗真菌治疗缺失": RiskCategory.INFECTION,
    "预防性抗真菌治疗": RiskCategory.INFECTION,
    "胰周感染": RiskCategory.INFECTION,

    # 用药错误
    "用药错误": RiskCategory.MEDICATION,
    "抗凝监测缺失": RiskCategory.MEDICATION,
    "抗凝出血风险": RiskCategory.MEDICATION,
    "血小板反应性检测缺失": RiskCategory.MEDICATION,

    # 诊断延误
    "诊断延误": RiskCategory.DIAGNOSTIC,
    "出血转化预测缺失": RiskCategory.DIAGNOSTIC,
    "出血转化预测因素": RiskCategory.DIAGNOSTIC,

    # 监测缺失
    "监测缺失": RiskCategory.MONITORING,
    "术后监测缺失": RiskCategory.MONITORING,
    "术后监测": RiskCategory.MONITORING,
    "持续血糖监测缺失": RiskCategory.MONITORING,
    "持续血糖监测": RiskCategory.MONITORING,
    "无创呼吸机使用时长": RiskCategory.MONITORING,
    "血小板反应性检测": RiskCategory.MONITORING,

    # 营养支持
    "营养支持缺失": RiskCategory.NUTRITION,
    "营养支持": RiskCategory.NUTRITION,
    "营养评估缺失": RiskCategory.NUTRITION,
    "化疗前营养评估": RiskCategory.NUTRITION,
    "肠内营养启动时机": RiskCategory.NUTRITION,
    "透析间期饮食管理": RiskCategory.NUTRITION,
    "透析间期饮食管理缺失": RiskCategory.NUTRITION,

    # 凝血功能
    "凝血功能障碍": RiskCategory.COAGULATION,
    "CRRT管路凝血": RiskCategory.COAGULATION,
    "抗凝方案缺失": RiskCategory.COAGULATION,
    "抗凝方案选择": RiskCategory.COAGULATION,

    # 呼吸系统
    "呼吸衰竭": RiskCategory.RESPIRATORY,
    "呼吸衰竭加重": RiskCategory.RESPIRATORY,
    "肺性脑病": RiskCategory.RESPIRATORY,
    "ARDS": RiskCategory.RESPIRATORY,
    "俯卧位通气": RiskCategory.RESPIRATORY,
    "俯卧位通气操作规范": RiskCategory.RESPIRATORY,
    "呼吸机脱机困难": RiskCategory.RESPIRATORY,
    "镇静镇痛方案缺失": RiskCategory.OTHER,

    # 心血管系统
    "急性心衰": RiskCategory.CARDIOVASCULAR,
    "心源性休克": RiskCategory.CARDIOVASCULAR,
    "冠脉病变": RiskCategory.CARDIOVASCULAR,
    "冠脉病变严重程度": RiskCategory.CARDIOVASCULAR,
    "脑出血转化": RiskCategory.CARDIOVASCULAR,
    "心律失常": RiskCategory.CARDIOVASCULAR,
    "血栓栓塞": RiskCategory.CARDIOVASCULAR,

    # 神经系统
    "脑疝": RiskCategory.NEUROLOGICAL,
    "脑出血": RiskCategory.NEUROLOGICAL,
    "症状性颅内出血": RiskCategory.NEUROLOGICAL,
    "低血糖脑病": RiskCategory.NEUROLOGICAL,

    # 肾功能
    "急性肾损伤": RiskCategory.RENAL,
    "透析低血压": RiskCategory.RENAL,
    "透析液温度异常": RiskCategory.RENAL,

    # 血液系统
    "骨髓抑制": RiskCategory.HEMATOLOGICAL,
    "粒细胞缺乏": RiskCategory.HEMATOLOGICAL,
    "发热性中性粒细胞减少": RiskCategory.HEMATOLOGICAL,
    "出血风险": RiskCategory.HEMATOLOGICAL,
    "血栓事件": RiskCategory.HEMATOLOGICAL,

    # 消化系统
    "上消化道大出血": RiskCategory.GASTROINTESTINAL,
    "食管胃底静脉曲张": RiskCategory.GASTROINTESTINAL,
    "肝性脑病": RiskCategory.GASTROINTESTINAL,

    # 代谢紊乱
    "高钾血症": RiskCategory.METABOLIC,
    "电解质紊乱": RiskCategory.METABOLIC,
}


def get_risk_category(risk_factor: str) -> RiskCategory:
    """
    根据风险因素名称获取其类别

    Args:
        risk_factor: 风险因素名称

    Returns:
        对应的风险类别，未知则返回 OTHER
    """
    return RISK_CATEGORY_MAP.get(risk_factor, RiskCategory.OTHER)


def calculate_silence_score(silence: "SilentSignal", total_expected: int, total_mentioned: int) -> float:
    """
    计算沉默程度评分

    Args:
        silence: 沉默信号
        total_expected: 应讨论的高危因素总数
        total_mentioned: 实际提到的高危因素总数

    Returns:
        沉默程度评分 (0-100)
    """
    if total_expected == 0:
        return 0.0

    # 基础分数 = (未提及数 / 应讨论总数) * 50
    base_score = (silence.occurrence_count / total_expected) * 50

    # 重要性权重
    importance_weight = {
        ImportanceLevel.CRITICAL: 30,
        ImportanceLevel.HIGH: 20,
        ImportanceLevel.MODERATE: 10,
        ImportanceLevel.LOW: 5
    }.get(silence.importance_level, 10)

    # 沉默年数权重（如果有数据）
    years_weight = 0.0
    if silence.silence_years is not None and silence.silence_years > 0:
        years_weight = min(silence.silence_years * 2, 20)  # 最多加20分

    return min(base_score + importance_weight + years_weight, 100.0)
