"""
ECharts 可视化模块

生成交互式图表的 JavaScript/HTML 代码，用于在 HTML 报告中展示分析结果。
支持热力图、折线图、柱状图、雷达图等多种图表类型。
"""

from typing import List, Dict, Any, Optional
from models import (
    SilentSignal,
    DepartmentSilence,
    RiskCategory,
    ImportanceLevel,
    get_risk_category
)


class Visualizer:
    """
    ECharts 可视化生成器

    根据分析结果生成 ECharts 兼容的 HTML/JavaScript 代码。
    """

    def __init__(self, theme: str = "light"):
        """
        初始化可视化生成器

        Args:
            theme: 图表主题，"light" 或 "dark"
        """
        self.theme = theme
        # 主题配色方案
        self.colors = {
            "light": {
                "primary": "#5470c6",
                "secondary": "#91cc75",
                "accent": "#ee6666",
                "warning": "#fac858",
                "danger": "#fc846b",
                "info": "#73c0de",
                "text": "#333333",
                "background": "#ffffff",
                "grid": "#e8e8e8"
            },
            "dark": {
                "primary": "#5470c6",
                "secondary": "#95d475",
                "accent": "#f76c6c",
                "warning": "#fcb620",
                "danger": "#f86c6b",
                "info": "#48c2f0",
                "text": "#e8e8e8",
                "background": "#1f1f1f",
                "grid": "#3a3a3a"
            }
        }
        self.colorScheme = self.colors.get(theme, self.colors["light"])

    def _get_color_for_score(self, score: float) -> str:
        """根据沉默分数返回对应颜色"""
        if score >= 80:
            return self.colorScheme["danger"]
        elif score >= 60:
            return self.colorScheme["warning"]
        elif score >= 40:
            return self.colorScheme["accent"]
        else:
            return self.colorScheme["secondary"]

    def _get_importance_color(self, level: ImportanceLevel) -> str:
        """根据重要性等级返回对应颜色"""
        color_map = {
            ImportanceLevel.CRITICAL: self.colorScheme["danger"],
            ImportanceLevel.HIGH: self.colorScheme["warning"],
            ImportanceLevel.MODERATE: self.colorScheme["primary"],
            ImportanceLevel.LOW: self.colorScheme["secondary"]
        }
        return color_map.get(level, self.colorScheme["primary"])

    def _js_escape(self, s: Any) -> str:
        """转义 JavaScript 字符串"""
        if s is None:
            return ""
        return str(s).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "")

    def generate_silence_heatmap(
        self,
        department_analysis: List[DepartmentSilence],
        silent_signals: List[SilentSignal],
        categories: Optional[List[RiskCategory]] = None
    ) -> str:
        """
        生成沉默热力图 HTML

        展示各科室各风险类别的沉默情况。

        Args:
            department_analysis: 科室分析列表
            silent_signals: 沉默信号列表
            categories: 风险类别列表（可选，默认包含所有类别）

        Returns:
            ECharts 热力图配置的 JavaScript/HTML 代码字符串
        """
        if categories is None:
            categories = list(RiskCategory)

        # 提取科室名称（去重并保持顺序）
        departments = []
        for dept_analysis in department_analysis:
            if dept_analysis.department not in departments:
                departments.append(dept_analysis.department)

        # 提取类别名称
        category_names = [cat.value for cat in categories]

        # 构建热力图数据矩阵
        heatmap_data = []

        # 创建科室-风险类别的沉默分数映射
        dept_category_scores: Dict[str, Dict[str, List[float]]] = {}
        for dept in departments:
            dept_category_scores[dept] = {}

        for dept_analysis in department_analysis:
            dept_name = dept_analysis.department
            for silent_signal in dept_analysis.silent_risks:
                category = get_risk_category(silent_signal.risk_factor)
                if category not in categories:
                    continue
                cat_name = category.value
                if cat_name not in dept_category_scores[dept_name]:
                    dept_category_scores[dept_name][cat_name] = []
                dept_category_scores[dept_name][cat_name].append(silent_signal.silence_score)

        # 转换为热力图数据格式
        for i, dept in enumerate(departments):
            for j, cat in enumerate(category_names):
                scores = dept_category_scores.get(dept, {}).get(cat, [])
                if scores:
                    value = max(scores)
                else:
                    value = 0
                heatmap_data.append([j, i, round(value, 1)])

        # 生成 JavaScript
        js_code = f'''
// 沉默热力图
function renderSilenceHeatmap() {{
    var chartDom = document.getElementById('silence_heatmap');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var categories = {self._js_escape(category_names)};
    var departments = {self._js_escape(departments)};
    var data = {self._js_escape(heatmap_data)};

    var option = {{
        title: {{
            text: '科室-风险类别沉默热力图',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{
            position: 'top',
            formatter: function(params) {{
                return categories[params.value[0]] + '<br/>' + departments[params.value[1]] + ': ' + params.value[2] + '分';
            }}
        }},
        grid: {{ left: '15%', right: '5%', top: '15%', bottom: '15%' }},
        xAxis: {{
            type: 'category',
            data: categories,
            splitArea: {{ show: true }},
            axisLabel: {{ interval: 0, rotate: 45, textStyle: {{ color: '{self.colorScheme["text"]}' }} }}
        }},
        yAxis: {{
            type: 'category',
            data: departments,
            splitArea: {{ show: true }},
            axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }}
        }},
        visualMap: {{
            min: 0,
            max: 100,
            calculable: true,
            orient: 'horizontal',
            left: 'center',
            bottom: '5%',
            inRange: {{ color: ['#50a3ba', '#eac736', '#d94e5d'] }},
            textStyle: {{ color: '{self.colorScheme["text"]}' }}
        }},
        series: [{{
            name: '沉默分数',
            type: 'heatmap',
            data: data,
            label: {{ show: true, formatter: function(p) {{ return p.value[2] > 0 ? p.value[2] : ''; }} }},
            emphasis: {{ itemStyle: {{ shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }} }}
        }}]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_trend_chart(
        self,
        yearly_stats: List[Dict[str, Any]],
        temporal_patterns: Optional[Dict[str, List[str]]] = None
    ) -> str:
        """
        生成时间趋势折线图 HTML

        展示年度讨论数量和提及风险数量的变化趋势。

        Args:
            yearly_stats: 年度统计数据列表
            temporal_patterns: 时间沉默模式（可选）

        Returns:
            ECharts 折线图配置的 JavaScript/HTML 代码字符串
        """
        years = [stat["year"] for stat in yearly_stats]
        discussion_counts = [stat["discussion_count"] for stat in yearly_stats]
        risk_counts = [stat["unique_risks_mentioned"] for stat in yearly_stats]

        js_code = f'''
// 年度讨论趋势图
function renderTrendChart() {{
    var chartDom = document.getElementById('trend_chart');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var option = {{
        title: {{
            text: '年度讨论趋势',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
        legend: {{
            data: ['讨论数量', '提及风险数'],
            top: '10%',
            textStyle: {{ color: '{self.colorScheme["text"]}' }}
        }},
        grid: {{ left: '10%', right: '10%', top: '20%', bottom: '15%' }},
        xAxis: {{
            type: 'category',
            data: {self._js_escape(years)},
            axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            axisLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        yAxis: [
            {{
                type: 'value',
                name: '讨论数量',
                position: 'left',
                axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
                axisLine: {{ lineStyle: {{ color: '{self.colorScheme["primary"]}' }} }},
                splitLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
            }},
            {{
                type: 'value',
                name: '提及风险数',
                position: 'right',
                axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
                axisLine: {{ lineStyle: {{ color: '{self.colorScheme["secondary"]}' }} }},
                splitLine: {{ show: false }}
            }}
        ],
        series: [
            {{
                name: '讨论数量',
                type: 'line',
                data: {self._js_escape(discussion_counts)},
                itemStyle: {{ color: '{self.colorScheme["primary"]}' }},
                lineStyle: {{ width: 2 }},
                smooth: true,
                areaStyle: {{
                    color: {{
                        type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
                        colorStops: [
                            {{ offset: 0, color: '{self.colorScheme["primary"]}80' }},
                            {{ offset: 1, color: '{self.colorScheme["primary"]}10' }}
                        ]
                    }}
                }}
            }},
            {{
                name: '提及风险数',
                type: 'line',
                yAxisIndex: 1,
                data: {self._js_escape(risk_counts)},
                itemStyle: {{ color: '{self.colorScheme["secondary"]}' }},
                lineStyle: {{ width: 2 }},
                smooth: true
            }}
        ]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_category_bar(
        self,
        category_analysis: Dict[RiskCategory, Dict[str, Any]],
        top_n: int = 10
    ) -> str:
        """
        生成风险类别柱状图 HTML

        展示各风险类别的沉默率分布。

        Args:
            category_analysis: 类别分析字典
            top_n: 显示前N个类别

        Returns:
            ECharts 柱状图配置的 JavaScript/HTML 代码字符串
        """
        # 提取并排序类别数据
        category_data = []
        for category, data in category_analysis.items():
            silence_rate = data.get("silence_rate", 0)
            silent_count = data.get("silent_count", 0)
            category_data.append({
                "category": category.value,
                "silence_rate": round(silence_rate, 1),
                "silent_count": silent_count
            })

        # 按沉默率降序排序
        category_data.sort(key=lambda x: x["silence_rate"], reverse=True)
        category_data = category_data[:top_n]

        categories = [item["category"] for item in category_data]
        silence_rates = [item["silence_rate"] for item in category_data]
        colors = [self._get_color_for_score(rate) for rate in silence_rates]

        js_code = f'''
// 风险类别沉默率排名
function renderCategoryBar() {{
    var chartDom = document.getElementById('category_bar');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var categories = {self._js_escape(categories)};
    var silenceRates = {self._js_escape(silence_rates)};
    var colors = {self._js_escape(colors)};

    var option = {{
        title: {{
            text: '风险类别沉默率排名',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{
            trigger: 'axis',
            axisPointer: {{ type: 'shadow' }},
            formatter: function(params) {{
                var idx = params[0].dataIndex;
                return categories[idx] + '<br/>沉默率: ' + params[0].value + '%';
            }}
        }},
        grid: {{ left: '20%', right: '10%', top: '15%', bottom: '20%' }},
        xAxis: {{
            type: 'value',
            max: 100,
            axisLabel: {{ formatter: '{{value}}%', textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            splitLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        yAxis: {{
            type: 'category',
            data: categories.reverse(),
            axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            axisLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        series: [{{
            name: '沉默率',
            type: 'bar',
            data: silenceRates.reverse(),
            itemStyle: {{
                color: function(params) {{ return colors[params.dataIndex]; }}
            }},
            label: {{ show: true, position: 'right', formatter: '{{c}}%', textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            emphasis: {{ itemStyle: {{ shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.3)' }} }}
        }}]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_radar_chart(
        self,
        department_analysis: List[DepartmentSilence],
        silent_signals: List[SilentSignal],
        target_department: Optional[str] = None
    ) -> str:
        """
        生成多维雷达图 HTML

        展示特定科室在各个风险维度上的沉默情况。

        Args:
            department_analysis: 科室分析列表
            silent_signals: 沉默信号列表
            target_department: 目标科室（可选，默认选择沉默率最高的科室）

        Returns:
            ECharts 雷达图配置的 JavaScript/HTML 代码字符串
        """
        # 如果未指定科室，选择沉默率最高的科室
        if target_department is None:
            sorted_depts = sorted(
                department_analysis,
                key=lambda x: x.silence_rate,
                reverse=True
            )
            if sorted_depts:
                target_department = sorted_depts[0].department

        # 找到目标科室的分析数据
        target_data = None
        for dept_analysis in department_analysis:
            if dept_analysis.department == target_department:
                target_data = dept_analysis
                break

        # 定义风险维度
        risk_dimensions = [
            "手术并发症", "感染相关", "用药错误", "诊断延误",
            "监测缺失", "营养支持", "凝血功能", "呼吸系统",
            "心血管系统", "神经系统", "肾功能", "血液系统",
            "消化系统", "代谢紊乱", "其他"
        ]

        # 计算各维度的沉默分数
        dimension_scores = []
        if target_data:
            for dimension in risk_dimensions:
                matching_signals = [
                    s for s in target_data.silent_risks
                    if get_risk_category(s.risk_factor).value == dimension
                ]
                if matching_signals:
                    max_score = max(s.silence_score for s in matching_signals)
                    dimension_scores.append(round(max_score, 1))
                else:
                    dimension_scores.append(0)
        else:
            dimension_scores = [0] * len(risk_dimensions)

        # 指标配置
        indicator = [{"name": dim, "max": 100} for dim in risk_dimensions]

        js_code = f'''
// 科室风险维度雷达图
function renderRadarChart() {{
    var chartDom = document.getElementById('radar_chart');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var targetDept = '{self._js_escape(target_department)}';
    var dimensionScores = {self._js_escape(dimension_scores)};

    var option = {{
        title: {{
            text: '科室风险维度分析: ' + targetDept,
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{ trigger: 'item' }},
        legend: {{
            data: ['沉默分数'],
            top: '10%',
            textStyle: {{ color: '{self.colorScheme["text"]}' }}
        }},
        radar: {{
            indicator: {self._js_escape(indicator)},
            center: ['50%', '55%'],
            radius: '60%',
            axisName: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            splitArea: {{ areaStyle: {{ color: ['{self.colorScheme["background"]}', '{self.colorScheme["background"]}'] }} }},
            axisLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }},
            splitLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        series: [{{
            type: 'radar',
            data: [{{
                value: dimensionScores,
                name: '沉默分数',
                lineStyle: {{ color: '{self.colorScheme["accent"]}', width: 2 }},
                areaStyle: {{ color: '{self.colorScheme["accent"]}40' }},
                itemStyle: {{ color: '{self.colorScheme["accent"]}' }}
            }}],
            label: {{ show: true, formatter: '{{c}}', textStyle: {{ color: '{self.colorScheme["text"]}' }} }}
        }}]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_department_comparison_chart(
        self,
        department_analysis: List[DepartmentSilence],
        top_n: int = 10
    ) -> str:
        """
        生成科室对比柱状图 HTML

        展示各科室的沉默率对比。

        Args:
            department_analysis: 科室分析列表
            top_n: 显示前N个科室

        Returns:
            ECharts 柱状图配置的 JavaScript/HTML 代码字符串
        """
        # 按沉默率降序排序
        sorted_depts = sorted(
            department_analysis,
            key=lambda x: x.silence_rate,
            reverse=True
        )[:top_n]

        departments = [d.department for d in sorted_depts]
        silence_rates = [round(d.silence_rate, 1) for d in sorted_depts]
        discussion_counts = [d.total_discussions for d in sorted_depts]
        colors = [self._get_color_for_score(rate) for rate in silence_rates]

        js_code = f'''
// 科室沉默率对比
function renderDepartmentComparison() {{
    var chartDom = document.getElementById('department_comparison');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var departments = {self._js_escape(departments)};
    var silenceRates = {self._js_escape(silence_rates)};
    var discussionCounts = {self._js_escape(discussion_counts)};
    var colors = {self._js_escape(colors)};

    var option = {{
        title: {{
            text: '科室沉默率对比',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{
            trigger: 'axis',
            axisPointer: {{ type: 'shadow' }},
            formatter: function(params) {{
                var idx = params[0].dataIndex;
                return departments[idx] + '<br/>沉默率: ' + params[0].value + '%<br/>讨论数: ' + discussionCounts[idx] + '例';
            }}
        }},
        grid: {{ left: '15%', right: '10%', top: '15%', bottom: '20%' }},
        xAxis: {{
            type: 'category',
            data: departments,
            axisLabel: {{ rotate: 45, textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            axisLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        yAxis: {{
            type: 'value',
            max: 100,
            axisLabel: {{ formatter: '{{value}}%', textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            splitLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        series: [{{
            type: 'bar',
            data: silenceRates,
            itemStyle: {{
                color: function(params) {{ return colors[params.dataIndex]; }}
            }},
            label: {{ show: true, position: 'top', formatter: '{{c}}%', textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 10 }} }},
            emphasis: {{ itemStyle: {{ shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.3)' }} }}
        }}]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_silence_ranking_chart(
        self,
        silent_signals: List[SilentSignal],
        top_n: int = 15
    ) -> str:
        """
        生成沉默因素排名横向柱状图 HTML

        Args:
            silent_signals: 沉默信号列表
            top_n: 显示前N项

        Returns:
            ECharts 横向柱状图配置的 JavaScript/HTML 代码字符串
        """
        # 按沉默分数降序排序
        sorted_signals = sorted(
            silent_signals,
            key=lambda x: x.silence_score,
            reverse=True
        )[:top_n]

        risk_factors = [s.risk_factor for s in sorted_signals]
        silence_scores = [round(s.silence_score, 1) for s in sorted_signals]
        importance_levels = [s.importance_level.value for s in sorted_signals]
        colors = [self._get_color_for_score(score) for score in silence_scores]

        js_code = f'''
// 沉默风险因素TOP排名
function renderSilenceRanking() {{
    var chartDom = document.getElementById('silence_ranking');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var riskFactors = {self._js_escape(risk_factors)};
    var silenceScores = {self._js_escape(silence_scores)};
    var importanceLevels = {self._js_escape(importance_levels)};
    var colors = {self._js_escape(colors)};

    var option = {{
        title: {{
            text: '沉默风险因素 TOP排名',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{
            trigger: 'axis',
            axisPointer: {{ type: 'shadow' }},
            formatter: function(params) {{
                var idx = params[0].dataIndex;
                return riskFactors[idx] + '<br/>沉默分数: ' + params[0].value + '<br/>重要性: ' + importanceLevels[idx];
            }}
        }},
        grid: {{ left: '25%', right: '10%', top: '15%', bottom: '15%' }},
        xAxis: {{
            type: 'value',
            max: 100,
            axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            splitLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        yAxis: {{
            type: 'category',
            data: riskFactors.reverse(),
            axisLabel: {{ textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            axisLine: {{ lineStyle: {{ color: '{self.colorScheme["grid"]}' }} }}
        }},
        series: [{{
            type: 'bar',
            data: silenceScores.reverse(),
            itemStyle: {{
                color: function(params) {{ return colors[params.dataIndex]; }}
            }},
            label: {{ show: true, position: 'right', formatter: '{{c}}', textStyle: {{ color: '{self.colorScheme["text"]}' }} }},
            emphasis: {{ itemStyle: {{ shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.3)' }} }}
        }}]
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_importance_distribution_pie(
        self,
        silent_signals: List[SilentSignal]
    ) -> str:
        """
        生成重要性等级分布饼图 HTML

        Args:
            silent_signals: 沉默信号列表

        Returns:
            ECharts 饼图配置的 JavaScript/HTML 代码字符串
        """
        # 统计各重要性等级的数量
        level_counts = {
            ImportanceLevel.CRITICAL: 0,
            ImportanceLevel.HIGH: 0,
            ImportanceLevel.MODERATE: 0,
            ImportanceLevel.LOW: 0
        }

        for signal in silent_signals:
            level_counts[signal.importance_level] += 1

        pie_data = [
            {"name": f"关键 ({level_counts[ImportanceLevel.CRITICAL]}项)", "value": level_counts[ImportanceLevel.CRITICAL]},
            {"name": f"重要 ({level_counts[ImportanceLevel.HIGH]}项)", "value": level_counts[ImportanceLevel.HIGH]},
            {"name": f"中等 ({level_counts[ImportanceLevel.MODERATE]}项)", "value": level_counts[ImportanceLevel.MODERATE]},
            {"name": f"一般 ({level_counts[ImportanceLevel.LOW]}项)", "value": level_counts[ImportanceLevel.LOW]}
        ]

        pie_colors = [
            self.colorScheme["danger"],
            self.colorScheme["warning"],
            self.colorScheme["primary"],
            self.colorScheme["secondary"]
        ]

        js_code = f'''
// 沉默因素重要性分布饼图
function renderImportancePie() {{
    var chartDom = document.getElementById('importance_pie');
    if (!chartDom) {{ console.warn('Chart container not found'); return; }}
    var myChart = echarts.init(chartDom, '{self.theme}');

    var pieData = {self._js_escape(pie_data)};

    var option = {{
        title: {{
            text: '沉默因素重要性分布',
            left: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}', fontSize: 16 }}
        }},
        tooltip: {{ trigger: 'item', formatter: '{{b}}: {{c}}项 ({{d}}%)' }},
        legend: {{
            orient: 'vertical',
            right: '10%',
            top: 'center',
            textStyle: {{ color: '{self.colorScheme["text"]}' }}
        }},
        series: [{{
            type: 'pie',
            center: ['40%', '50%'],
            radius: ['30%', '60%'],
            data: pieData,
            itemStyle: {{ borderRadius: 5 }},
            emphasis: {{ itemStyle: {{ shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }} }},
            label: {{
                show: true,
                formatter: '{{b}}\\n{{c}}项',
                textStyle: {{ color: '{self.colorScheme["text"]}' }}
            }}
        }}],
        color: {self._js_escape(pie_colors)}
    }};

    myChart.setOption(option);
    window.addEventListener('resize', function() {{ myChart.resize(); }});
}}
'''
        return js_code

    def generate_all_charts(
        self,
        department_analysis: List[DepartmentSilence],
        silent_signals: List[SilentSignal],
        yearly_stats: Optional[List[Dict[str, Any]]] = None,
        category_analysis: Optional[Dict[RiskCategory, Dict[str, Any]]] = None
    ) -> Dict[str, str]:
        """
        生成所有图表配置

        Args:
            department_analysis: 科室分析列表
            silent_signals: 沉默信号列表
            yearly_stats: 年度统计数据（可选）
            category_analysis: 类别分析字典（可选）

        Returns:
            包含所有图表配置的字典，键为图表名称，值为JavaScript代码字符串
        """
        charts = {}

        # 沉默排名图
        charts["silence_ranking"] = self.generate_silence_ranking_chart(silent_signals)

        # 科室对比图
        charts["department_comparison"] = self.generate_department_comparison_chart(department_analysis)

        # 重要性分布饼图
        charts["importance_distribution"] = self.generate_importance_distribution_pie(silent_signals)

        # 雷达图
        charts["radar"] = self.generate_radar_chart(department_analysis, silent_signals)

        # 热力图
        charts["heatmap"] = self.generate_silence_heatmap(department_analysis, silent_signals)

        # 时间趋势图（如果有数据）
        if yearly_stats:
            charts["trend"] = self.generate_trend_chart(yearly_stats)

        # 类别柱状图（如果有数据）
        if category_analysis:
            charts["category_bar"] = self.generate_category_bar(category_analysis)

        return charts

    def generate_init_code(self, charts_dict: Dict[str, str]) -> str:
        """
        生成初始化所有图表的代码

        Args:
            charts_dict: 图表名称到JavaScript代码的映射

        Returns:
            完整的JavaScript初始化代码
        """
        chart_render_funcs = {
            "silence_ranking": "renderSilenceRanking",
            "department_comparison": "renderDepartmentComparison",
            "importance_distribution": "renderImportancePie",
            "radar": "renderRadarChart",
            "heatmap": "renderSilenceHeatmap",
            "trend": "renderTrendChart",
            "category_bar": "renderCategoryBar"
        }

        calls = []
        for chart_id in charts_dict.keys():
            func_name = chart_render_funcs.get(chart_id, chart_id.replace('_', '').title())
            calls.append(f"{func_name}();")

        init_code = '''// ECharts 图表初始化
document.addEventListener('DOMContentLoaded', function() {
    if (typeof echarts === 'undefined') {
        console.error('ECharts library not loaded');
        return;
    }
    ''' + '\n    '.join(calls) + '''
});
'''
        return init_code

    def get_echarts_cdn(self) -> str:
        """
        获取 ECharts CDN 链接

        Returns:
            ECharts CDN script 标签
        """
        return '<script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>'


def generate_visualization_scripts(
    department_analysis: List[DepartmentSilence],
    silent_signals: List[SilentSignal],
    yearly_stats: Optional[List[Dict[str, Any]]] = None,
    category_analysis: Optional[Dict[RiskCategory, Dict[str, Any]]] = None,
    theme: str = "light"
) -> Dict[str, str]:
    """
    快捷函数：生成可视化脚本

    Args:
        department_analysis: 科室分析列表
        silent_signals: 沉默信号列表
        yearly_stats: 年度统计数据（可选）
        category_analysis: 类别分析字典（可选）
        theme: 图表主题

    Returns:
        包含 'cdn'、'charts'、'init' 的字典
    """
    visualizer = Visualizer(theme=theme)
    charts = visualizer.generate_all_charts(
        department_analysis,
        silent_signals,
        yearly_stats,
        category_analysis
    )

    all_chart_js = '\n\n'.join(charts.values())
    init_js = visualizer.generate_init_code(charts)
    cdn = visualizer.get_echarts_cdn()

    return {
        "cdn": cdn,
        "charts": charts,
        "all_charts_js": all_chart_js + '\n\n' + init_js,
        "init_js": init_js
    }


if __name__ == "__main__":
    # 测试代码
    from models import DepartmentSilence, SilentSignal, ImportanceLevel

    print("=" * 60)
    print("ECharts 可视化模块测试")
    print("=" * 60)

    # 创建测试数据
    test_signals = [
        SilentSignal(
            risk_factor="呼吸衰竭加重",
            occurrence_count=5,
            importance_level=ImportanceLevel.CRITICAL,
            silence_score=95.0,
            affected_departments=["心内科", "神经内科"]
        ),
        SilentSignal(
            risk_factor="急性肾损伤",
            occurrence_count=4,
            importance_level=ImportanceLevel.HIGH,
            silence_score=85.0,
            affected_departments=["肾内科"]
        ),
        SilentSignal(
            risk_factor="脑疝",
            occurrence_count=3,
            importance_level=ImportanceLevel.CRITICAL,
            silence_score=90.0,
            affected_departments=["神经内科"]
        )
    ]

    test_dept_analysis = [
        DepartmentSilence(
            department="心内科",
            total_discussions=10,
            total_expected_risks=20,
            total_mentioned_risks=5,
            silent_risks=test_signals[:2],
            silence_rate=75.0
        ),
        DepartmentSilence(
            department="神经内科",
            total_discussions=8,
            total_expected_risks=18,
            total_mentioned_risks=3,
            silent_risks=test_signals[2:],
            silence_rate=83.3
        )
    ]

    # 生成可视化
    visualizer = Visualizer(theme="light")

    print("\n【沉默排名图表生成测试】")
    ranking_chart = visualizer.generate_silence_ranking_chart(test_signals, top_n=3)
    print(ranking_chart[:500] + "..." if len(ranking_chart) > 500 else ranking_chart)

    print("\n【科室对比图表生成测试】")
    dept_chart = visualizer.generate_department_comparison_chart(test_dept_analysis)
    print(dept_chart[:500] + "..." if len(dept_chart) > 500 else dept_chart)

    print("\n【重要性分布饼图生成测试】")
    pie_chart = visualizer.generate_importance_distribution_pie(test_signals)
    print(pie_chart[:500] + "..." if len(pie_chart) > 500 else pie_chart)

    print("\n【雷达图生成测试】")
    radar_chart = visualizer.generate_radar_chart(test_dept_analysis, test_signals)
    print(radar_chart[:500] + "..." if len(radar_chart) > 500 else radar_chart)

    print("\n【热力图生成测试】")
    heatmap = visualizer.generate_silence_heatmap(test_dept_analysis, test_signals)
    print(heatmap[:500] + "..." if len(heatmap) > 500 else heatmap)

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)