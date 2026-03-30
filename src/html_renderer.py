"""
HTML报告渲染模块

将分析结果渲染到HTML模板生成最终报告。
使用Jinja2模板引擎，支持响应式布局和ECharts图表集成。
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
from datetime import date

from jinja2 import Environment, FileSystemLoader, select_autoescape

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
from report_generator import ReportGenerator, ReportConfig
from visualizer import Visualizer, generate_visualization_scripts


# 模板目录路径
TEMPLATE_DIR = Path(__file__).parent.parent / "templates"
TEMPLATE_NAME = "report_template.html"


class HTMLRenderer:
    """
    HTML报告渲染器

    使用Jinja2模板引擎将分析数据渲染为完整的HTML报告。
    """

    def __init__(
        self,
        template_dir: Optional[Union[str, Path]] = None,
        template_name: str = TEMPLATE_NAME
    ):
        """
        初始化HTML渲染器

        Args:
            template_dir: 模板目录路径（默认为templates/）
            template_name: 模板文件名
        """
        if template_dir is None:
            template_dir = TEMPLATE_DIR
        self.template_dir = Path(template_dir)
        self.template_name = template_name

        # 初始化Jinja2环境
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # 添加自定义过滤器
        self.env.filters['to_json'] = self._to_json_filter
        self.env.filters['format_number'] = self._format_number_filter

    @staticmethod
    def _to_json_filter(value: Any) -> str:
        """将Python对象转换为JSON字符串"""
        import json
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    def _format_number_filter(value: float, decimals: int = 1) -> str:
        """格式化数字"""
        if isinstance(value, float):
            return f"{value:.{decimals}f}"
        return str(value)

    def _prepare_ranking_data(
        self,
        silent_signals: List[SilentSignal],
        config: ReportConfig
    ) -> List[Dict[str, Any]]:
        """
        准备沉默排名表格数据

        Args:
            silent_signals: 沉默信号列表
            config: 报告配置

        Returns:
            排名数据列表
        """
        # 过滤低于阈值的结果
        filtered_signals = [
            s for s in silent_signals
            if s.silence_score >= config.min_silence_score_threshold
        ][:config.top_silence_count]

        ranking_data = []
        for i, signal in enumerate(filtered_signals, 1):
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
                "probable_reason": signal.probable_silence_reason
            })

        return ranking_data

    def _prepare_department_data(
        self,
        department_analysis: List[DepartmentSilence]
    ) -> List[Dict[str, Any]]:
        """
        准备科室对比数据

        Args:
            department_analysis: 科室分析列表

        Returns:
            科室数据列表
        """
        dept_data = []
        for analysis in department_analysis:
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

        return dept_data

    def _prepare_recommendations_data(
        self,
        generator: ReportGenerator
    ) -> List[Dict[str, str]]:
        """
        准备改进建议数据

        Args:
            generator: 报告生成器

        Returns:
            建议数据列表
        """
        recommendations_section = generator.generate_recommendations()
        return recommendations_section.data.get("recommendations", [])

    def _get_chart_config(
        self,
        generator: ReportGenerator,
        theme: str = "light"
    ) -> Dict[str, Any]:
        """
        获取图表配置

        Args:
            generator: 报告生成器
            theme: 图表主题

        Returns:
            图表配置字典
        """
        # 获取时间趋势数据
        temporal = generator.temporal_patterns
        yearly_stats = temporal.get("yearly_stats", [])
        if isinstance(yearly_stats, dict):
            # 如果是{year: [risks]}格式，转换为列表格式
            years = sorted(temporal.get("years_analyzed", []))
            yearly_stats = [
                {"year": y, "discussion_count": len(temporal.get("yearly_stats", {}).get(y, []))}
                for y in years
            ]

        # 获取类别分析数据
        category_analysis = generator.category_analysis

        # 生成可视化脚本
        viz_scripts = generate_visualization_scripts(
            department_analysis=generator.department_analysis,
            silent_signals=generator.silent_signals,
            yearly_stats=yearly_stats if yearly_stats else None,
            category_analysis=category_analysis if category_analysis else None,
            theme=theme
        )

        return {
            "charts": viz_scripts.get("charts", {}),
            "chart_scripts": viz_scripts.get("all_charts_js", ""),
            "cdn": viz_scripts.get("cdn", "")
        }

    def render(
        self,
        discussions: List[DeathDiscussion],
        knowledge_base: ClinicalKnowledgeBase,
        output_path: Optional[Union[str, Path]] = None,
        use_llm_reason: bool = False,
        api_key: Optional[str] = None,
        config: Optional[ReportConfig] = None,
        theme: str = "light"
    ) -> str:
        """
        渲染HTML报告

        Args:
            discussions: 死亡讨论记录列表
            knowledge_base: 临床知识库
            output_path: 输出文件路径（可选）
            use_llm_reason: 是否使用LLM生成沉默原因
            api_key: OpenAI API Key
            config: 报告配置
            theme: 图表主题（"light" 或 "dark"）

        Returns:
            渲染后的HTML字符串；如果指定output_path则保存到文件
        """
        config = config or ReportConfig()

        # 创建报告生成器
        generator = ReportGenerator(
            discussions=discussions,
            knowledge_base=knowledge_base,
            config=config
        )

        # 生成完整报告
        report = generator.generate_full_report(
            use_llm_reason=use_llm_reason,
            api_key=api_key
        )

        # 获取整体摘要
        summary = generator.overall_summary

        # 准备各区块数据
        ranking_data = self._prepare_ranking_data(
            generator.silent_signals,
            config
        )
        department_data = self._prepare_department_data(
            generator.department_analysis
        )
        recommendations_data = self._prepare_recommendations_data(generator)

        # 获取图表配置
        chart_config = self._get_chart_config(generator, theme)

        # 获取数据时间范围
        years = summary.get("years_analyzed", [])
        year_range = f"{min(years)}-{max(years)}" if years else "未知"

        # 获取涉及科室数
        departments = list(generator.detector._discussions_by_dept.keys())

        # 构建模板上下文
        context = {
            # 报告头部信息
            "generated_date": report.generated_date.isoformat()
                if isinstance(report.generated_date, date)
                else str(report.generated_date),
            "data_period": year_range,
            "total_discussions": len(discussions),
            "total_departments": len(departments),

            # 摘要数据
            "total_silent_risks": summary.get("total_silent_risks", 0),
            "overall_silence_rate": summary.get("overall_silence_rate", 0),
            "total_expected_risks": summary.get("total_expected_risks", 0),
            "total_mentioned_risks": summary.get("total_mentioned_risks", 0),
            "critical_silent_count": summary.get("critical_silent_count", 0),
            "high_silent_count": summary.get("high_silent_count", 0),
            "moderate_silent_count": summary.get("moderate_silent_count", 0),

            # 执行摘要
            "executive_summary": report.executive_summary,

            # 沉默排名数据
            "silence_rankings": ranking_data,

            # 科室对比数据
            "department_data": department_data,

            # 改进建议数据
            "recommendations": recommendations_data,

            # 图表配置
            "charts": chart_config["charts"],
            "chart_scripts": chart_config["chart_scripts"],

            # 额外数据
            "temporal_trends": report.temporal_trends,
            "category_analysis": generator.category_analysis
        }

        # 渲染模板
        template = self.env.get_template(self.template_name)
        html_content = template.render(**context)

        # 如果指定输出路径，保存文件
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)

        return html_content

    def render_from_report(
        self,
        report: AnalysisReport,
        output_path: Optional[Union[str, Path]] = None,
        theme: str = "light"
    ) -> str:
        """
        从已生成的报告对象渲染HTML

        Args:
            report: 预先生成的分析报告对象
            output_path: 输出文件路径（可选）
            theme: 图表主题

        Returns:
            渲染后的HTML字符串
        """
        # 从报告对象提取数据
        summary = {
            "total_silent_risks": len(report.silence_rankings),
            "overall_silence_rate": 0,  # 需要计算
            "years_analyzed": []
        }

        # 获取涉及科室数
        departments = set()
        for dept in report.department_comparisons:
            departments.add(dept.department)

        # 准备排名数据
        ranking_data = []
        for i, signal in enumerate(report.silence_rankings[:20], 1):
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
                "probable_reason": signal.probable_silence_reason
            })

        # 准备科室数据
        department_data = []
        for dept in report.department_comparisons:
            department_data.append({
                "department": dept.department,
                "total_discussions": dept.total_discussions,
                "expected_risks": dept.total_expected_risks,
                "mentioned_risks": dept.total_mentioned_risks,
                "silent_risks_count": len(dept.silent_risks),
                "silence_rate": round(dept.silence_rate, 2),
                "most_silent_categories": [c.value for c in dept.most_silent_categories],
                "top_silent_risks": [s.risk_factor for s in dept.silent_risks[:3]]
            })

        # 构建模板上下文
        context = {
            "generated_date": report.generated_date.isoformat()
                if isinstance(report.generated_date, date)
                else str(report.generated_date),
            "data_period": report.data_period,
            "total_discussions": report.total_discussions,
            "total_departments": len(departments),
            "total_silent_risks": len(report.silence_rankings),
            "overall_silence_rate": 0,
            "total_expected_risks": 0,
            "total_mentioned_risks": 0,
            "critical_silent_count": 0,
            "high_silent_count": 0,
            "moderate_silent_count": 0,
            "executive_summary": report.executive_summary,
            "silence_rankings": ranking_data,
            "department_data": department_data,
            "recommendations": [
                {"priority": "高", "category": "建议", "suggestion": r}
                for r in report.recommendations
            ],
            "charts": {},
            "chart_scripts": "",
            "temporal_trends": report.temporal_trends,
            "category_analysis": {}
        }

        # 渲染模板
        template = self.env.get_template(self.template_name)
        html_content = template.render(**context)

        # 如果指定输出路径，保存文件
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)

        return html_content


def render_report(
    discussions: List[DeathDiscussion],
    knowledge_base: ClinicalKnowledgeBase,
    output_path: Union[str, Path],
    use_llm_reason: bool = False,
    api_key: Optional[str] = None,
    config: Optional[ReportConfig] = None,
    theme: str = "light"
) -> str:
    """
    快捷函数：渲染HTML报告

    Args:
        discussions: 死亡讨论记录列表
        knowledge_base: 临床知识库
        output_path: 输出文件路径
        use_llm_reason: 是否使用LLM生成沉默原因
        api_key: OpenAI API Key
        config: 报告配置
        theme: 图表主题

    Returns:
        渲染后的HTML字符串
    """
    renderer = HTMLRenderer()
    return renderer.render(
        discussions=discussions,
        knowledge_base=knowledge_base,
        output_path=output_path,
        use_llm_reason=use_llm_reason,
        api_key=api_key,
        config=config,
        theme=theme
    )


if __name__ == "__main__":
    # 测试代码
    from data_loader import load_death_discussions, load_clinical_knowledge

    print("=" * 60)
    print("HTML报告渲染测试")
    print("=" * 60)

    # 加载数据
    discussions = load_death_discussions(
        "data/sample_death_discussion.csv",
        skip_validation=True
    )
    knowledge_base = ClinicalKnowledgeBase()

    print(f"\n加载了 {len(discussions)} 条讨论记录")

    # 创建渲染器
    renderer = HTMLRenderer()

    # 生成HTML报告
    print("\n【生成HTML报告】")
    output_path = "output/test_report.html"
    html_content = renderer.render(
        discussions=discussions,
        knowledge_base=knowledge_base,
        output_path=output_path,
        use_llm_reason=False,
        theme="light"
    )

    print(f"HTML报告已生成：{output_path}")
    print(f"报告长度：{len(html_content)} 字符")

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)