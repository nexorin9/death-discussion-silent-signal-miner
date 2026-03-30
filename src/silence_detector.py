"""
沉默信号检测引擎模块

对比应讨论vs实际提到，检测系统性沉默模式。
"""

from typing import Dict, List, Set, Tuple, Optional, Any
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from models import (
    DeathDiscussion,
    ClinicalKnowledge,
    SilentSignal,
    DepartmentSilence,
    RiskCategory,
    ImportanceLevel,
    RISK_CATEGORY_MAP,
    get_risk_category,
    calculate_silence_score
)
from knowledge_base import ClinicalKnowledgeBase, get_importance_level


@dataclass
class SilenceDetectionConfig:
    """沉默检测配置"""
    min_silence_years: int = 2  # 认定为"长期沉默"的年数阈值
    importance_weight_critical: float = 1.0  # 关键因素权重
    importance_weight_high: float = 0.7  # 重要因素权重
    importance_weight_moderate: float = 0.4  # 中等因素权重
    silence_threshold: float = 30.0  # 沉默风险阈值（超过此分数才报告）


class SilenceDetector:
    """
    沉默信号检测器

    分析死亡讨论记录和临床知识库，检测被系统性忽略的高危因素。
    """

    def __init__(
        self,
        discussions: List[DeathDiscussion],
        knowledge_base: ClinicalKnowledgeBase,
        config: Optional[SilenceDetectionConfig] = None
    ):
        """
        初始化沉默检测器

        Args:
            discussions: 死亡讨论记录列表
            knowledge_base: 临床知识库
            config: 检测配置
        """
        self.discussions = discussions
        self.knowledge_base = knowledge_base
        self.config = config or SilenceDetectionConfig()

        # 按科室索引的讨论记录
        self._discussions_by_dept: Dict[str, List[DeathDiscussion]] = defaultdict(list)
        for d in discussions:
            self._discussions_by_dept[d.department].append(d)

        # 按年份索引的讨论记录
        self._discussions_by_year: Dict[int, List[DeathDiscussion]] = defaultdict(list)
        for d in discussions:
            self._discussions_by_year[d.year].append(d)

        # 预计算的统计数据
        self._all_mentioned_risks: Set[str] = set()
        self._dept_mentioned_risks: Dict[str, Set[str]] = defaultdict(set)
        self._year_mentioned_risks: Dict[int, Set[str]] = defaultdict(set)
        self._disease_mentioned_risks: Dict[str, Set[str]] = defaultdict(set)

        self._compute_mentioned_risks()

    def _compute_mentioned_risks(self):
        """预计算各维度的提及风险集合"""
        for d in self.discussions:
            # 全局
            self._all_mentioned_risks.update(d.mentioned_risks)
            # 按科室
            self._dept_mentioned_risks[d.department].update(d.mentioned_risks)
            # 按年份
            self._year_mentioned_risks[d.year].update(d.mentioned_risks)
            # 按病种（从知识库推断）
            for entry in self.knowledge_base.entries:
                if entry.department == d.department:
                    self._disease_mentioned_risks[entry.disease].update(d.mentioned_risks)

    def compare_mentioned_vs_expected(self) -> List[SilentSignal]:
        """
        对比应讨论vs实际提到，检测沉默的高危因素

        Returns:
            沉默信号列表，按沉默程度降序排列
        """
        # 获取所有预期应讨论的高危因素
        all_expected = self.knowledge_base.get_all_expected_risks()

        # 全局层面的沉默检测
        silent_signals: Dict[str, SilentSignal] = {}

        for risk in all_expected:
            if risk not in self._all_mentioned_risks:
                # 统计该风险因素在知识库中出现的病种数
                affected_diseases = []
                affected_departments = []
                total_occurrence = 0

                for entry in self.knowledge_base.entries:
                    if risk in entry.risk_factors:
                        affected_diseases.append(entry.disease)
                        if entry.department:
                            affected_departments.append(entry.department)
                        total_occurrence += 1

                importance = self._get_importance_level(risk)

                # 计算沉默年数
                silence_years = self._calculate_silence_years(risk)

                signal = SilentSignal(
                    risk_factor=risk,
                    occurrence_count=total_occurrence,
                    importance_level=importance,
                    affected_diseases=affected_diseases,
                    affected_departments=list(set(affected_departments)),
                    silence_years=silence_years,
                    silence_score=0.0  # 稍后计算
                )

                # 计算沉默分数
                total_expected = len(all_expected)
                total_mentioned = len(self._all_mentioned_risks)
                signal.silence_score = calculate_silence_score(
                    signal, total_expected, total_mentioned
                )

                silent_signals[risk] = signal

        # 按沉默分数排序
        return sorted(
            silent_signals.values(),
            key=lambda s: s.silence_score,
            reverse=True
        )

    def temporal_silence_pattern(self) -> Dict[int, List[str]]:
        """
        检测多年未提及的高危因素的时间模式

        Returns:
            {年份: [沉默的风险因素列表]}，按年份降序
        """
        all_expected = self.knowledge_base.get_all_expected_risks()
        years = sorted(self._discussions_by_year.keys(), reverse=True)

        if len(years) < 2:
            return {}

        # 最早年份作为基准
        earliest_year = min(years)
        latest_year = max(years)

        temporal_pattern: Dict[int, List[str]] = {}

        for year in range(earliest_year, latest_year + 1):
            # 该年份及之前已提及的风险
            mentioned_by_year: Set[str] = set()
            for y in range(earliest_year, year + 1):
                mentioned_by_year.update(self._year_mentioned_risks.get(y, set()))

            # 该年份应讨论但从未被提及的风险
            silent_this_year = []
            for risk in all_expected:
                if risk not in mentioned_by_year:
                    # 检查知识库中该风险是否在更早的年份就应该被讨论
                    if self._risk_should_be_discussed_before_year(risk, year):
                        silent_this_year.append(risk)

            if silent_this_year:
                temporal_pattern[year] = silent_this_year

        return temporal_pattern

    def category_silence_analysis(self) -> Dict[RiskCategory, Dict[str, Any]]:
        """
        按风险类别分析沉默比例

        Returns:
            {风险类别: {
                "total_expected": int,
                "total_mentioned": int,
                "silent_count": int,
                "silence_rate": float,
                "silent_risks": List[str]
            }}
        """
        all_expected = self.knowledge_base.get_all_expected_risks()
        category_analysis: Dict[RiskCategory, Dict[str, Any]] = {}

        for category in RiskCategory:
            category_expected = [
                r for r in all_expected
                if get_risk_category(r) == category
            ]
            category_mentioned = [
                r for r in category_expected
                if r in self._all_mentioned_risks
            ]
            category_silent = [
                r for r in category_expected
                if r not in self._all_mentioned_risks
            ]

            total = len(category_expected)
            mentioned = len(category_mentioned)
            silent = len(category_silent)
            silence_rate = (silent / total * 100) if total > 0 else 0.0

            category_analysis[category] = {
                "total_expected": total,
                "total_mentioned": mentioned,
                "silent_count": silent,
                "silence_rate": round(silence_rate, 2),
                "silent_risks": category_silent
            }

        return category_analysis

    def department_silence_analysis(self) -> List[DepartmentSilence]:
        """
        按科室分析沉默情况

        Returns:
            科室沉默分析列表，按沉默率降序
        """
        dept_analyses: List[DepartmentSilence] = []

        for dept, dept_discussions in self._discussions_by_dept.items():
            # 该科室应讨论的高危因素
            expected_risks = set(self.knowledge_base.get_all_risks_for_department(dept))

            # 该科室实际提到的风险
            mentioned_risks = self._dept_mentioned_risks.get(dept, set())

            # 沉默的风险
            silent_risks_set = expected_risks - mentioned_risks

            # 构建沉默信号
            silent_signals = []
            for risk in silent_risks_set:
                # 统计该风险在此科室出现的讨论次数
                occurrence = sum(
                    1 for d in dept_discussions
                    if risk in d.mentioned_risks
                )

                importance = self._get_importance_level(risk)
                silence_years = self._calculate_silence_years(risk)

                signal = SilentSignal(
                    risk_factor=risk,
                    occurrence_count=occurrence,
                    importance_level=importance,
                    affected_diseases=[],
                    affected_departments=[dept],
                    silence_years=silence_years,
                    silence_score=0.0
                )
                signal.silence_score = calculate_silence_score(
                    signal, len(expected_risks), len(mentioned_risks)
                )
                silent_signals.append(signal)

            # 按沉默分数排序
            silent_signals.sort(key=lambda s: s.silence_score, reverse=True)

            # 计算最沉默的类别
            most_silent_categories = self._get_most_silent_categories(
                silent_signals, expected_risks
            )

            silence_rate = (
                len(silent_risks_set) / len(expected_risks) * 100
                if expected_risks else 0.0
            )

            analysis = DepartmentSilence(
                department=dept,
                total_discussions=len(dept_discussions),
                total_expected_risks=len(expected_risks),
                total_mentioned_risks=len(mentioned_risks),
                silent_risks=silent_signals,
                silence_rate=silence_rate,
                most_silent_categories=most_silent_categories
            )

            dept_analyses.append(analysis)

        # 按沉默率降序排序
        dept_analyses.sort(key=lambda a: a.silence_rate, reverse=True)

        return dept_analyses

    def get_silence_score(self, risk_factor: str) -> float:
        """
        获取特定风险因素的沉默分数

        Args:
            risk_factor: 风险因素名称

        Returns:
            沉默程度评分 (0-100)
        """
        if risk_factor in self._all_mentioned_risks:
            return 0.0

        # 计算沉默年数
        silence_years = self._calculate_silence_years(risk_factor)

        # 统计出现次数
        occurrence_count = 0
        for entry in self.knowledge_base.entries:
            if risk_factor in entry.risk_factors:
                occurrence_count += 1

        importance = self._get_importance_level(risk_factor)

        signal = SilentSignal(
            risk_factor=risk_factor,
            occurrence_count=occurrence_count,
            importance_level=importance,
            silence_years=silence_years
        )

        total_expected = len(self.knowledge_base.get_all_expected_risks())
        total_mentioned = len(self._all_mentioned_risks)

        return calculate_silence_score(signal, total_expected, total_mentioned)

    def get_overall_silence_summary(self) -> Dict[str, Any]:
        """
        获取整体沉默情况摘要

        Returns:
            包含整体统计信息的字典
        """
        all_expected = self.knowledge_base.get_all_expected_risks()
        silent_signals = self.compare_mentioned_vs_expected()

        # 按重要性等级分组
        by_importance = defaultdict(list)
        for signal in silent_signals:
            by_importance[signal.importance_level].append(signal)

        # 沉默率
        silence_rate = (
            len(silent_signals) / len(all_expected) * 100
            if all_expected else 0.0
        )

        # 关键沉默因素
        critical_silent = by_importance.get(ImportanceLevel.CRITICAL, [])
        high_silent = by_importance.get(ImportanceLevel.HIGH, [])
        moderate_silent = by_importance.get(ImportanceLevel.MODERATE, [])

        return {
            "total_expected_risks": len(all_expected),
            "total_mentioned_risks": len(self._all_mentioned_risks),
            "total_silent_risks": len(silent_signals),
            "overall_silence_rate": round(silence_rate, 2),
            "critical_silent_count": len(critical_silent),
            "high_silent_count": len(high_silent),
            "moderate_silent_count": len(moderate_silent),
            "top_silent_risks": [
                s.risk_factor for s in silent_signals[:10]
            ],
            "departments_analyzed": len(self._discussions_by_dept),
            "years_analyzed": sorted(self._discussions_by_year.keys()),
            "category_analysis": self.category_silence_analysis()
        }

    def _get_importance_level(self, risk_factor: str) -> ImportanceLevel:
        """获取风险因素的重要性等级"""
        level_str = get_importance_level(risk_factor, "")
        level_map = {
            "关键": ImportanceLevel.CRITICAL,
            "重要": ImportanceLevel.HIGH,
            "中等": ImportanceLevel.MODERATE,
            "一般": ImportanceLevel.LOW
        }
        return level_map.get(level_str, ImportanceLevel.MODERATE)

    def _calculate_silence_years(self, risk_factor: str) -> Optional[int]:
        """计算风险因素沉默的年数"""
        years = sorted(self._discussions_by_year.keys())

        if not years:
            return None

        # 从最早讨论记录年份到现在
        earliest_year = min(years)
        latest_year = max(years)

        # 检查该风险是否在任何年份被提及过
        mentioned_years = []
        for year, risks in self._year_mentioned_risks.items():
            if risk_factor in risks:
                mentioned_years.append(year)

        if not mentioned_years:
            # 从未被提及
            return latest_year - earliest_year + 1

        # 返回最近一次提及之后的年数
        most_recent = max(mentioned_years)
        return latest_year - most_recent

    def _risk_should_be_discussed_before_year(
        self, risk_factor: str, target_year: int
    ) -> bool:
        """判断某风险是否在目标年份前就应该是讨论对象"""
        for entry in self.knowledge_base.entries:
            if risk_factor in entry.risk_factors:
                # 如果知识库中有该风险，且科室讨论在目标年份之前存在
                if entry.department in self._discussions_by_dept:
                    dept_years = [
                        d.year for d in self._discussions_by_dept[entry.department]
                    ]
                    if any(y < target_year for y in dept_years):
                        return True
        return False

    def _get_most_silent_categories(
        self,
        silent_signals: List[SilentSignal],
        expected_risks: Set[str]
    ) -> List[RiskCategory]:
        """获取沉默最严重的风险类别"""
        category_silence_count: Dict[RiskCategory, int] = defaultdict(int)

        for signal in silent_signals:
            category = get_risk_category(signal.risk_factor)
            category_silence_count[category] += 1

        if not category_silence_count:
            return []

        # 按沉默数量降序
        sorted_categories = sorted(
            category_silence_count.items(),
            key=lambda x: x[1],
            reverse=True
        )

        return [cat for cat, _ in sorted_categories[:3]]


def detect_silence_patterns(
    discussions: List[DeathDiscussion],
    knowledge_base: ClinicalKnowledgeBase,
    config: Optional[SilenceDetectionConfig] = None
) -> Dict[str, Any]:
    """
    快捷函数：检测沉默模式

    Args:
        discussions: 死亡讨论记录列表
        knowledge_base: 临床知识库
        config: 检测配置

    Returns:
        包含各类分析结果的字典
    """
    detector = SilenceDetector(discussions, knowledge_base, config)

    return {
        "silent_signals": detector.compare_mentioned_vs_expected(),
        "temporal_patterns": detector.temporal_silence_pattern(),
        "category_analysis": detector.category_silence_analysis(),
        "department_analysis": detector.department_silence_analysis(),
        "overall_summary": detector.get_overall_silence_summary()
    }


if __name__ == "__main__":
    # 测试代码
    from datetime import date
    from knowledge_base import ClinicalKnowledgeBase

    # 创建模拟讨论数据
    test_discussions = [
        DeathDiscussion(
            date=date(2021, 3, 15),
            department="心内科",
            discussion_text="老年男性患者，急性心肌梗死入院，出现肺部感染、呼吸衰竭，抢救无效死亡。讨论认为肺部感染与免疫力低下有关。",
            mentioned_risks=["肺部感染", "呼吸衰竭"]
        ),
        DeathDiscussion(
            date=date(2022, 6, 20),
            department="心内科",
            discussion_text="患者急性心衰入院，治疗过程中出现心源性休克，最终死亡。讨论指出需加强监测。",
            mentioned_risks=["急性心衰", "心源性休克", "监测缺失"]
        ),
        DeathDiscussion(
            date=date(2023, 1, 10),
            department="ICU",
            discussion_text="多器官功能障碍患者，合并感染性休克、凝血功能障碍。",
            mentioned_risks=["感染性休克", "凝血功能障碍", "多器官功能障碍"]
        ),
    ]

    # 加载知识库
    kb = ClinicalKnowledgeBase()

    print("=" * 60)
    print("沉默信号检测引擎测试")
    print("=" * 60)

    detector = SilenceDetector(test_discussions, kb)

    # 整体摘要
    summary = detector.get_overall_silence_summary()
    print(f"\n【整体沉默摘要】")
    print(f"应讨论高危因素总数: {summary['total_expected_risks']}")
    print(f"实际提到总数: {summary['total_mentioned_risks']}")
    print(f"沉默因素总数: {summary['total_silent_risks']}")
    print(f"整体沉默率: {summary['overall_silence_rate']}%")
    print(f"关键沉默因素数: {summary['critical_silent_count']}")
    print(f"重要沉默因素数: {summary['high_silent_count']}")

    # 沉默信号
    print(f"\n【沉默风险因素 TOP 10】")
    silent_signals = detector.compare_mentioned_vs_expected()
    for i, signal in enumerate(silent_signals[:10], 1):
        print(f"{i}. {signal.risk_factor} "
              f"[{signal.importance_level.value}] "
              f"分数: {signal.silence_score:.1f} "
              f"沉默年数: {signal.silence_years}")

    # 科室分析
    print(f"\n【科室沉默分析】")
    dept_analyses = detector.department_silence_analysis()
    for analysis in dept_analyses:
        print(f"\n{analysis.department}:")
        print(f"  讨论数: {analysis.total_discussions}")
        print(f"  应讨论: {analysis.total_expected_risks}")
        print(f"  实际提: {analysis.total_mentioned_risks}")
        print(f"  沉默率: {analysis.silence_rate}%")
        print(f"  沉默高危因素 TOP3: {[s.risk_factor for s in analysis.silent_risks[:3]]}")

    # 类别分析
    print(f"\n【类别沉默分析】")
    category_analysis = detector.category_silence_analysis()
    for category, data in category_analysis.items():
        if data["silent_count"] > 0:
            print(f"{category.value}: "
                  f"沉默率 {data['silence_rate']}% "
                  f"({data['silent_count']}/{data['total_expected']})")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
