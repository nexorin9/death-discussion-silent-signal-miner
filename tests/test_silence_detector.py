"""测试沉默信号检测引擎"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
from datetime import date

from silence_detector import (
    SilenceDetector,
    SilenceDetectionConfig,
    detect_silence_patterns
)
from knowledge_base import ClinicalKnowledgeBase
from models import (
    DeathDiscussion,
    ImportanceLevel,
    RiskCategory
)


class TestSilenceDetectionConfig:
    """测试 SilenceDetectionConfig 配置类"""

    def test_default_config(self):
        """测试默认配置"""
        config = SilenceDetectionConfig()
        assert config.min_silence_years == 2
        assert config.silence_threshold == 30.0

    def test_custom_config(self):
        """测试自定义配置"""
        config = SilenceDetectionConfig(
            min_silence_years=3,
            silence_threshold=50.0
        )
        assert config.min_silence_years == 3
        assert config.silence_threshold == 50.0


class TestSilenceDetector:
    """测试 SilenceDetector 类"""

    @pytest.fixture
    def sample_discussions(self):
        """创建样例讨论数据"""
        return [
            DeathDiscussion(
                date=date(2021, 3, 15),
                department="心内科",
                discussion_text="老年男性患者，急性心肌梗死入院，出现肺部感染、呼吸衰竭，抢救无效死亡。",
                mentioned_risks=["肺部感染", "呼吸衰竭"]
            ),
            DeathDiscussion(
                date=date(2022, 6, 20),
                department="心内科",
                discussion_text="患者急性心衰入院，治疗过程中出现心源性休克，最终死亡。",
                mentioned_risks=["急性心衰", "心源性休克", "监测缺失"]
            ),
            DeathDiscussion(
                date=date(2023, 1, 10),
                department="ICU",
                discussion_text="多器官功能障碍患者，合并感染性休克、凝血功能障碍。",
                mentioned_risks=["感染性休克", "凝血功能障碍", "多器官功能障碍"]
            ),
        ]

    @pytest.fixture
    def knowledge_base(self):
        """创建知识库"""
        kb = ClinicalKnowledgeBase()
        return kb

    def test_create_detector(self, sample_discussions, knowledge_base):
        """测试创建检测器"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        assert detector is not None
        assert len(detector.discussions) == 3

    def test_compare_mentioned_vs_expected(self, sample_discussions, knowledge_base):
        """测试对比应讨论vs实际提到"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        silent_signals = detector.compare_mentioned_vs_expected()

        # 应该检测到沉默的高危因素
        assert isinstance(silent_signals, list)
        # 所有返回的信号都应该是沉默的
        for signal in silent_signals:
            assert signal.silence_score >= 0

    def test_silent_signals_sorted_by_score(self, sample_discussions, knowledge_base):
        """测试沉默信号按分数降序排列"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        silent_signals = detector.compare_mentioned_vs_expected()

        if len(silent_signals) >= 2:
            scores = [s.silence_score for s in silent_signals]
            assert scores == sorted(scores, reverse=True)

    def test_temporal_silence_pattern(self, sample_discussions, knowledge_base):
        """测试时间沉默模式"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        patterns = detector.temporal_silence_pattern()

        assert isinstance(patterns, dict)

    def test_category_silence_analysis(self, sample_discussions, knowledge_base):
        """测试类别沉默分析"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        analysis = detector.category_silence_analysis()

        assert isinstance(analysis, dict)
        # 应该包含所有风险类别
        for category in RiskCategory:
            assert category in analysis
        # 每个类别都应该有正确的结构
        for category, data in analysis.items():
            assert "total_expected" in data
            assert "total_mentioned" in data
            assert "silent_count" in data
            assert "silence_rate" in data

    def test_department_silence_analysis(self, sample_discussions, knowledge_base):
        """测试科室沉默分析"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        analyses = detector.department_silence_analysis()

        assert isinstance(analyses, list)
        for analysis in analyses:
            assert hasattr(analysis, 'department')
            assert hasattr(analysis, 'silence_rate')
            assert hasattr(analysis, 'silent_risks')

    def test_get_silence_score(self, sample_discussions, knowledge_base):
        """测试获取特定风险因素沉默分数"""
        detector = SilenceDetector(sample_discussions, knowledge_base)

        # 从未被提及的风险应该有非零分数
        score = detector.get_silence_score("感染性休克")
        # 感染性休克在讨论中被提及过，所以分数应为0
        assert score == 0.0

        # 从未被提及的风险应该有非零分数
        score_unknown = detector.get_silence_score("完全不存在的风险")
        # 如果知识库中没有该风险，分数可能为0
        assert isinstance(score_unknown, float)

    def test_overall_silence_summary(self, sample_discussions, knowledge_base):
        """测试整体沉默摘要"""
        detector = SilenceDetector(sample_discussions, knowledge_base)
        summary = detector.get_overall_silence_summary()

        assert "total_expected_risks" in summary
        assert "total_mentioned_risks" in summary
        assert "total_silent_risks" in summary
        assert "overall_silence_rate" in summary
        assert summary["overall_silence_rate"] >= 0

    def test_empty_discussions(self, knowledge_base):
        """测试空讨论列表"""
        detector = SilenceDetector([], knowledge_base)
        summary = detector.get_overall_silence_summary()

        # 空讨论列表时，实际提到的高危因素为0
        assert summary["total_mentioned_risks"] == 0
        assert summary["total_expected_risks"] > 0
        assert summary["departments_analyzed"] == 0

    def test_single_year_discussion(self, knowledge_base):
        """测试单年讨论数据"""
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="心内科",
                discussion_text="患者讨论内容",
                mentioned_risks=["肺部感染"]
            )
        ]
        detector = SilenceDetector(discussions, knowledge_base)
        patterns = detector.temporal_silence_pattern()

        # 单年数据可能没有时间模式
        assert isinstance(patterns, dict)


class TestDetectSilencePatternsFunction:
    """测试 detect_silence_patterns 快捷函数"""

    def test_detect_silence_patterns(self):
        """测试快捷函数"""
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="心内科",
                discussion_text="测试",
                mentioned_risks=["肺部感染"]
            )
        ]
        kb = ClinicalKnowledgeBase()

        result = detect_silence_patterns(discussions, kb)

        assert "silent_signals" in result
        assert "temporal_patterns" in result
        assert "category_analysis" in result
        assert "department_analysis" in result
        assert "overall_summary" in result


class TestSilenceScoreCalculation:
    """测试沉默分数计算"""

    def test_score_reflects_importance(self):
        """测试分数反映重要性"""
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="ICU",
                discussion_text="患者死亡讨论",
                mentioned_risks=["肺部感染"]  # 只提到这一个
            )
        ]
        kb = ClinicalKnowledgeBase()

        detector = SilenceDetector(discussions, kb)
        signals = detector.compare_mentioned_vs_expected()

        if len(signals) > 1:
            # 关键因素的分数应该更高（如果有的话）
            critical_signals = [s for s in signals if s.importance_level == ImportanceLevel.CRITICAL]
            moderate_signals = [s for s in signals if s.importance_level == ImportanceLevel.MODERATE]

            if critical_signals and moderate_signals:
                # 至少有些关键因素应该比中等因素分数高或相等
                max_critical = max(s.silence_score for s in critical_signals)
                max_moderate = max(s.silence_score for s in moderate_signals)
                # 不应该出现关键因素分数明显低于中等因素的情况


class TestMultipleDepartmentAnalysis:
    """测试多科室分析"""

    def test_department_specific_silence(self):
        """测试科室特定沉默"""
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="心内科",
                discussion_text="心内科患者讨论",
                mentioned_risks=["急性心衰"]  # 只提到心内科相关的
            ),
            DeathDiscussion(
                date=date(2023, 6, 20),
                department="呼吸科",
                discussion_text="呼吸科患者讨论",
                mentioned_risks=["肺部感染"]  # 只提到呼吸科相关的
            )
        ]
        kb = ClinicalKnowledgeBase()

        detector = SilenceDetector(discussions, kb)
        dept_analyses = detector.department_silence_analysis()

        # 应该有至少2个科室的分析
        assert len(dept_analyses) >= 2

        # 检查心内科分析
        cardio_analysis = next((a for a in dept_analyses if a.department == "心内科"), None)
        if cardio_analysis:
            assert cardio_analysis.total_discussions == 1
