"""
报告生成器模块

生成结构化的分析报告，包括执行摘要、沉默排名、科室对比、时间趋势和改进建议。
"""

from typing import List, Dict, Any, Optional
from datetime import date
from dataclasses import dataclass, field

from models import (
    DeathDiscussion,
    ClinicalKnowledge,
    SilentSignal,
    DepartmentSilence,
    ReportSection,
    AnalysisReport,
    RiskCategory,
    ImportanceLevel,
    get_risk_category
)
from knowledge_base import ClinicalKnowledgeBase
from silence_detector import SilenceDetector, detect_silence_patterns
from silence_reason_generator import batch_generate_silence_reasons, SilenceReason


@dataclass
class ReportConfig:
    """报告生成配置"""
    top_silence_count: int = 20  # 沉默风险因素显示数量
    top_department_count: int = 10  # 科室显示数量
    include_temporal_trends: bool = True  # 是否包含时间趋势
    include_recommendations: bool = True  # 是否包含改进建议
    min_silence_score_threshold: float = 30.0  # 沉默分数阈值


class ReportGenerator:
    """
    分析报告生成器

    根据沉默检测结果生成结构化的分析报告。
    """

    def __init__(
        self,
        discussions: List[DeathDiscussion],
        knowledge_base: ClinicalKnowledgeBase,
        detector: Optional[SilenceDetector] = None,
        config: Optional[ReportConfig] = None
    ):
        """
        初始化报告生成器

        Args:
            discussions: 死亡讨论记录列表
            knowledge_base: 临床知识库
            detector: 沉默检测器（可选，如不提供则自动创建）
            config: 报告配置
        """
        self.discussions = discussions
        self.knowledge_base = knowledge_base
        self.config = config or ReportConfig()
        self.detector = detector or SilenceDetector(discussions, knowledge_base)

        # 预计算分析结果
        self._detection_results = detect_silence_patterns(
            discussions, knowledge_base
        )

    @property
    def silent_signals(self) -> List[SilentSignal]:
        """获取沉默信号列表"""
        return self._detection_results["silent_signals"]

    @property
    def department_analysis(self) -> List[DepartmentSilence]:
        """获取科室分析列表"""
        return self._detection_results["department_analysis"]

    @property
    def overall_summary(self) -> Dict[str, Any]:
        """获取整体沉默摘要"""
        return self._detection_results["overall_summary"]

    @property
    def temporal_patterns(self) -> Dict[int, List[str]]:
        """获取时间沉默模式"""
        return self._detection_results["temporal_patterns"]

    @property
    def category_analysis(self) -> Dict[RiskCategory, Dict[str, Any]]:
        """获取类别分析"""
        return self._detection_results["category_analysis"]

    def generate_executive_summary(self) -> ReportSection:
        """
        生成执行摘要

        Returns:
            执行摘要章节
        """
        summary = self.overall_summary

        # 获取数据时间范围
        years = summary.get("years_analyzed", [])
        year_range = f"{min(years)}-{max(years)}" if years else "未知"

        # 获取讨论涉及的科室列表
        departments = list(self.detector._discussions_by_dept.keys())

        # 生成摘要文本
        summary_text = f"""
本报告基于 {len(self.discussions)} 份死亡病例讨论记录生成，分析时间范围为 {year_range} 年，涵盖 {len(departments)} 个科室。

【整体沉默情况】
- 应讨论高危因素总数：{summary['total_expected_risks']} 项
- 实际提及高危因素数：{summary['total_mentioned_risks']} 项
- 沉默高危因素数：{summary['total_silent_risks']} 项
- 整体沉默率：{summary['overall_silence_rate']}%

【沉默因素分布】
- 关键级沉默因素：{summary['critical_silent_count']} 项
- 重要级沉默因素：{summary['high_silent_count']} 项
- 中等级沉默因素：{summary['moderate_silent_count']} 项

【重点关注】
沉默风险最高的高危因素包括：{', '.join(summary['top_silent_risks'][:5])}。

【建议】
建议质控科重点关注沉默率较高的科室和风险类别，加强相关培训和问题讨论。
""".strip()

        return ReportSection(
            title="执行摘要",
            content=summary_text,
            section_type="summary",
            data={
                "total_discussions": len(self.discussions),
                "year_range": year_range,
                "department_count": len(departments),
                "overall_silence_rate": summary["overall_silence_rate"],
                "total_silent_risks": summary["total_silent_risks"],
                "critical_silent_count": summary["critical_silent_count"],
                "high_silent_count": summary["high_silent_count"],
                "moderate_silent_count": summary["moderate_silent_count"],
                "departments": departments
            },
            order=1
        )

    def generate_silence_ranking(
        self,
        silence_reasons: Optional[List[SilenceReason]] = None,
        top_n: Optional[int] = None
    ) -> ReportSection:
        """
        生成沉默风险因素排名

        Args:
            silence_reasons: 沉默原因列表（可选，用于补充原因信息）
            top_n: 显示前N项，默认为配置中的top_silence_count

        Returns:
            沉默排名章节
        """
        top_n = top_n or self.config.top_silence_count

        # 过滤低于阈值的结果
        filtered_signals = [
            s for s in self.silent_signals
            if s.silence_score >= self.config.min_silence_score_threshold
        ][:top_n]

        # 构建排名数据
        ranking_data = []
        for i, signal in enumerate(filtered_signals, 1):
            # 获取沉默原因
            reason_text = signal.probable_silence_reason
            if silence_reasons:
                for reason in silence_reasons:
                    if reason.risk_factor == signal.risk_factor:
                        reason_text = reason.primary_reason
                        break

            # 获取风险类别
            category = get_risk_category(signal.risk_factor)

            ranking_data.append({
                "rank": i,
                "risk_factor": signal.risk_factor,
                "category": category.value if category else "其他",
                "importance_level": signal.importance_level.value,
                "silence_score": round(signal.silence_score, 1),
                "occurrence_count": signal.occurrence_count,
                "affected_departments": signal.affected_departments,
                "affected_diseases": signal.affected_diseases,
                "silence_years": signal.silence_years,
                "probable_reason": reason_text
            })

        # 生成表格内容
        table_rows = []
        for item in ranking_data:
            table_rows.append(
                f"| {item['rank']} | {item['risk_factor']} | {item['category']} | "
                f"{item['importance_level']} | {item['silence_score']} | "
                f"{item['silence_years'] or 'N/A'} | {item['probable_reason']} |"
            )

        table_header = (
            "| 排名 | 风险因素 | 类别 | 重要性 | 沉默分数 | 沉默年数 | 可能原因 |"
        )
        table_separator = (
            "|------|----------|------|--------|----------|----------|----------|"
        )

        content = f"""
以下为沉默风险最高的高危因素排名（仅显示分数≥{self.config.min_silence_score_threshold}的项）：

{table_header}
{table_separator}
{chr(10).join(table_rows)}

**说明：**
- 沉默分数：综合重要性、沉默年数等因素计算的评分（0-100分）
- 沉默年数：该因素在讨论中未被提及的年数
- 可能原因：基于规则推测的沉默原因
""".strip()

        return ReportSection(
            title="沉默风险因素排名",
            content=content,
            section_type="table",
            data={"rankings": ranking_data},
            order=2
        )

    def generate_department_comparison(
        self,
        top_n: Optional[int] = None
    ) -> ReportSection:
        """
        生成科室对比

        Args:
            top_n: 显示前N个科室，默认为配置中的top_department_count

        Returns:
            科室对比章节
        """
        top_n = top_n or self.config.top_department_count

        # 按沉默率排序
        sorted_depts = sorted(
            self.department_analysis,
            key=lambda x: x.silence_rate,
            reverse=True
        )[:top_n]

        # 构建科室对比数据
        dept_data = []
        for analysis in sorted_depts:
            # 获取沉默的风险类别
            silent_categories = [
                get_risk_category(s.risk_factor).value
                for s in analysis.silent_risks[:5]
            ]

            dept_data.append({
                "department": analysis.department,
                "total_discussions": analysis.total_discussions,
                "expected_risks": analysis.total_expected_risks,
                "mentioned_risks": analysis.total_mentioned_risks,
                "silent_risks_count": len(analysis.silent_risks),
                "silence_rate": round(analysis.silence_rate, 2),
                "most_silent_categories": silent_categories,
                "top_silent_risks": [
                    s.risk_factor for s in analysis.silent_risks[:3]
                ]
            })

        # 生成表格内容
        table_header = (
            "| 科室 | 讨论数 | 应讨论 | 实际提 | 沉默数 | 沉默率 | 最沉默类别 |"
        )
        table_separator = (
            "|------|--------|--------|--------|--------|--------|------------|"
        )

        table_rows = []
        for item in dept_data:
            categories_str = ", ".join(item["most_silent_categories"][:2])
            table_rows.append(
                f"| {item['department']} | {item['total_discussions']} | "
                f"{item['expected_risks']} | {item['mentioned_risks']} | "
                f"{item['silent_risks_count']} | {item['silence_rate']}% | "
                f"{categories_str} |"
            )

        content = f"""
各科室死亡讨论中的沉默情况对比如下（按沉默率降序排列）：

{table_header}
{table_separator}
{chr(10).join(table_rows)}

**说明：**
- 沉默率：沉默的高危因素数 / 应讨论的高危因素数 × 100%
- 最沉默类别：沉默因素数量最多的风险类别
""".strip()

        return ReportSection(
            title="科室沉默对比",
            content=content,
            section_type="table",
            data={"departments": dept_data},
            order=3
        )

    def generate_temporal_trend(self) -> ReportSection:
        """
        生成时间趋势

        Returns:
            时间趋势章节
        """
        if not self.config.include_temporal_trends:
            return ReportSection(
                title="时间趋势",
                content="时间趋势分析未启用。",
                section_type="text",
                order=4
            )

        summary = self.overall_summary
        years = sorted(summary.get("years_analyzed", []))

        if len(years) < 2:
            return ReportSection(
                title="时间趋势",
                content="数据年份不足，无法进行时间趋势分析（需要至少2年数据）。",
                section_type="text",
                order=4
            )

        # 构建年度统计
        yearly_stats = []
        for year in years:
            year_discussions = self.detector._discussions_by_year.get(year, [])
            year_mentioned = set()
            for d in year_discussions:
                year_mentioned.update(d.mentioned_risks)

            yearly_stats.append({
                "year": year,
                "discussion_count": len(year_discussions),
                "unique_risks_mentioned": len(year_mentioned)
            })

        # 构建文本内容
        content_lines = [
            "各年度死亡讨论情况如下：",
            ""
        ]

        table_header = "| 年份 | 讨论数 | 提及风险数 |"
        table_separator = "|------|--------|------------|"

        content_lines.append(table_header)
        content_lines.append(table_separator)

        for stat in yearly_stats:
            content_lines.append(
                f"| {stat['year']} | {stat['discussion_count']} | {stat['unique_risks_mentioned']} |"
            )

        # 分析趋势
        if len(yearly_stats) >= 2:
            first_year = yearly_stats[0]
            last_year = yearly_stats[-1]
            discussion_change = last_year['discussion_count'] - first_year['discussion_count']
            risk_change = last_year['unique_risks_mentioned'] - first_year['unique_risks_mentioned']

            content_lines.append("")
            content_lines.append("**趋势分析：**")
            content_lines.append(
                f"- 讨论数量变化：{first_year['discussion_count']} → {last_year['discussion_count']} "
                f"({'+' if discussion_change > 0 else ''}{discussion_change})"
            )
            content_lines.append(
                f"- 提及风险数变化：{first_year['unique_risks_mentioned']} → {last_year['unique_risks_mentioned']} "
                f"({'+' if risk_change > 0 else ''}{risk_change})"
            )

            # 计算整体沉默率趋势
            total_silent = summary['total_silent_risks']
            total_expected = summary['total_expected_risks']
            content_lines.append(
                f"- 整体沉默率：{summary['overall_silence_rate']}% "
                f"（{total_silent}/{total_expected} 项高危因素未被提及）"
            )

        # 时间沉默模式
        temporal = self.temporal_patterns
        if temporal:
            content_lines.append("")
            content_lines.append("**长期沉默因素（多年未被提及）：**")

            # 获取最早年份的沉默因素
            earliest_silent = temporal.get(min(temporal.keys()), [])
            if earliest_silent:
                content_lines.append(f"以下风险因素在所有讨论记录中从未被提及：")
                for risk in earliest_silent[:10]:
                    content_lines.append(f"- {risk}")

        content = "\n".join(content_lines)

        return ReportSection(
            title="时间趋势分析",
            content=content,
            section_type="table",
            data={
                "yearly_stats": yearly_stats,
                "years_analyzed": years,
                "temporal_patterns": {
                    str(k): v for k, v in temporal.items()
                }
            },
            order=4
        )

    def generate_recommendations(self) -> ReportSection:
        """
        生成改进建议

        Returns:
            改进建议章节
        """
        if not self.config.include_recommendations:
            return ReportSection(
                title="改进建议",
                content="改进建议未启用。",
                section_type="text",
                order=5
            )

        summary = self.overall_summary
        recommendations = []

        # 基于整体沉默率的建议
        silence_rate = summary["overall_silence_rate"]
        if silence_rate > 80:
            recommendations.append({
                "priority": "高",
                "category": "整体",
                "suggestion": f"整体沉默率达到 {silence_rate}%，建议全面审视死亡讨论制度和执行情况。"
            })
        elif silence_rate > 60:
            recommendations.append({
                "priority": "中",
                "category": "整体",
                "suggestion": f"整体沉默率为 {silence_rate}%，建议加强对高风险类别的讨论覆盖。"
            })

        # 基于关键沉默因素的建议
        critical_count = summary["critical_silent_count"]
        if critical_count > 0:
            recommendations.append({
                "priority": "高",
                "category": "关键因素",
                "suggestion": f"存在 {critical_count} 项关键级沉默因素，建议将这些因素纳入强制检查清单。"
            })

        # 基于科室沉默率的建议
        high_silence_depts = [
            d for d in self.department_analysis
            if d.silence_rate > 70
        ]
        if high_silence_depts:
            dept_names = ", ".join([d.department for d in high_silence_depts[:3]])
            recommendations.append({
                "priority": "高",
                "category": "科室重点",
                "suggestion": f"以下科室沉默率较高（>70%）：{dept_names}，建议重点督导。"
            })

        # 基于风险类别的建议
        category_data = self.category_analysis
        high_silence_categories = [
            (cat, data) for cat, data in category_data.items()
            if data["silence_rate"] > 80
        ]
        if high_silence_categories:
            cat_names = ", ".join([cat.value for cat, _ in high_silence_categories[:3]])
            recommendations.append({
                "priority": "中",
                "category": "类别重点",
                "suggestion": f"以下风险类别沉默率较高（>80%）：{cat_names}，建议针对性培训。"
            })

        # 通用建议
        recommendations.extend([
            {
                "priority": "通用",
                "category": "制度完善",
                "suggestion": "建议定期更新死亡讨论模板，确保覆盖最新的临床指南要求。"
            },
            {
                "priority": "通用",
                "category": "培训加强",
                "suggestion": "建议开展死亡讨论质控培训，重点关注系统性遗漏的风险因素。"
            },
            {
                "priority": "通用",
                "category": "记录规范",
                "suggestion": "建议统一死亡讨论记录格式，便于后续统计分析和持续改进。"
            }
        ])

        # 生成文本内容
        content_lines = ["基于以上分析，提出以下改进建议：", ""]

        priority_order = ["高", "中", "通用"]
        for priority in priority_order:
            priority_recs = [r for r in recommendations if r["priority"] == priority]
            if priority_recs:
                content_lines.append(f"**【{priority}优先级】**")
                for i, rec in enumerate(priority_recs, 1):
                    content_lines.append(f"{i}. [{rec['category']}] {rec['suggestion']}")
                content_lines.append("")

        content = "\n".join(content_lines)

        return ReportSection(
            title="改进建议",
            content=content,
            section_type="list",
            data={"recommendations": recommendations},
            order=5
        )

    def generate_full_report(
        self,
        use_llm_reason: bool = False,
        api_key: Optional[str] = None
    ) -> AnalysisReport:
        """
        生成完整分析报告

        Args:
            use_llm_reason: 是否使用LLM生成沉默原因
            api_key: OpenAI API Key

        Returns:
            完整分析报告
        """
        # 获取数据时间范围
        summary = self.overall_summary
        years = summary.get("years_analyzed", [])
        year_range = f"{min(years)}-{max(years)}" if years else "未知"

        # 批量生成沉默原因
        silence_reasons = batch_generate_silence_reasons(
            self.silent_signals,
            use_llm=use_llm_reason,
            api_key=api_key
        )

        # 生成各章节
        sections = [
            self.generate_executive_summary(),
            self.generate_silence_ranking(silence_reasons),
            self.generate_department_comparison(),
            self.generate_temporal_trend(),
            self.generate_recommendations()
        ]

        # 构建完整报告
        report = AnalysisReport(
            generated_date=date.today(),
            data_period=year_range,
            total_discussions=len(self.discussions),
            total_diseases=len(self.knowledge_base.entries),
            total_departments=len(self.detector._discussions_by_dept),
            executive_summary=self.generate_executive_summary().content,
            silence_rankings=self.silent_signals,
            department_comparisons=self.department_analysis,
            temporal_trends={
                "yearly_stats": self.temporal_patterns,
                "years_analyzed": years
            },
            recommendations=[
                r["suggestion"]
                for r in self.generate_recommendations().data.get("recommendations", [])
            ],
            sections=sections
        )

        return report

    def generate_markdown_report(
        self,
        use_llm_reason: bool = False,
        api_key: Optional[str] = None
    ) -> str:
        """
        生成Markdown格式的报告

        Args:
            use_llm_reason: 是否使用LLM生成沉默原因
            api_key: OpenAI API Key

        Returns:
            Markdown格式的报告字符串
        """
        report = self.generate_full_report(use_llm_reason, api_key)

        md_lines = [
            f"# 死亡讨论沉默信号分析报告",
            "",
            f"**生成日期**：{report.generated_date}",
            f"**数据时间范围**：{report.data_period}",
            "",
            "---",
            ""
        ]

        for section in report.sections:
            md_lines.append(f"## {section.title}")
            md_lines.append("")
            md_lines.append(section.content)
            md_lines.append("")
            md_lines.append("---")
            md_lines.append("")

        return "\n".join(md_lines)

    def generate_json_report(
        self,
        use_llm_reason: bool = False,
        api_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        生成JSON格式的报告

        Args:
            use_llm_reason: 是否使用LLM生成沉默原因
            api_key: OpenAI API Key

        Returns:
            JSON格式的报告字典
        """
        report = self.generate_full_report(use_llm_reason, api_key)
        return report.to_dict()


def generate_report(
    discussions: List[DeathDiscussion],
    knowledge_base: ClinicalKnowledgeBase,
    output_format: str = "dict",
    use_llm_reason: bool = False,
    api_key: Optional[str] = None,
    config: Optional[ReportConfig] = None
) -> Any:
    """
    快捷函数：生成分析报告

    Args:
        discussions: 死亡讨论记录列表
        knowledge_base: 临床知识库
        output_format: 输出格式（"dict", "markdown", "report"）
        use_llm_reason: 是否使用LLM生成沉默原因
        api_key: OpenAI API Key
        config: 报告配置

    Returns:
        报告（根据output_format返回不同类型）
    """
    generator = ReportGenerator(
        discussions=discussions,
        knowledge_base=knowledge_base,
        config=config
    )

    if output_format == "dict":
        return generator.generate_json_report(use_llm_reason, api_key)
    elif output_format == "markdown":
        return generator.generate_markdown_report(use_llm_reason, api_key)
    else:
        return generator.generate_full_report(use_llm_reason, api_key)


if __name__ == "__main__":
    # 测试代码
    from datetime import date
    from knowledge_base import ClinicalKnowledgeBase
    from data_loader import load_death_discussions, load_clinical_knowledge

    print("=" * 60)
    print("报告生成器测试")
    print("=" * 60)

    # 加载数据
    discussions = load_death_discussions(
        "data/sample_death_discussion.csv",
        skip_validation=True
    )
    knowledge_base = ClinicalKnowledgeBase()

    print(f"\n加载了 {len(discussions)} 条讨论记录")

    # 创建报告生成器
    generator = ReportGenerator(discussions, knowledge_base)

    # 生成Markdown报告
    print("\n【生成Markdown报告预览】")
    md_report = generator.generate_markdown_report()
    print(md_report[:2000])
    print("\n... (报告继续) ...")

    # 生成JSON报告
    print("\n\n【JSON报告摘要】")
    json_report = generator.generate_json_report()
    print(f"报告日期: {json_report['generated_date']}")
    print(f"数据范围: {json_report['data_period']}")
    print(f"讨论总数: {json_report['total_discussions']}")
    print(f"沉默因素总数: {len(json_report['silence_rankings'])}")
    print(f"科室分析数: {len(json_report['department_comparisons'])}")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)