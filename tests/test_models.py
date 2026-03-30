"""测试数据模型"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
from datetime import date
from models import (
    DeathDiscussion,
    ClinicalKnowledge,
    SilentSignal,
    RiskCategory,
    ImportanceLevel,
    RiskExtractionResult,
    get_risk_category,
    calculate_silence_score,
    RISK_CATEGORY_MAP
)


class TestDeathDiscussion:
    """测试 DeathDiscussion 数据类"""

    def test_create_with_mentioned_risks(self):
        """测试使用 mentioned_risks 创建对象"""
        discussion = DeathDiscussion(
            date=date(2023, 5, 15),
            department="心内科",
            discussion_text="患者出现急性心衰和肺部感染",
            mentioned_risks=["急性心衰", "肺部感染"]
        )
        assert discussion.date == date(2023, 5, 15)
        assert discussion.department == "心内科"
        assert discussion.year == 2023
        assert len(discussion.mentioned_risks) == 2
        assert "急性心衰" in discussion.mentioned_risks

    def test_create_with_raw_risks(self):
        """测试使用 raw_risks 创建对象（自动解析）"""
        discussion = DeathDiscussion(
            date=date(2023, 5, 15),
            department="心内科",
            discussion_text="患者出现急性心衰和肺部感染",
            raw_risks="急性心衰;肺部感染;凝血功能障碍"
        )
        assert len(discussion.mentioned_risks) == 3
        assert "凝血功能障碍" in discussion.mentioned_risks

    def test_discussion_length_property(self):
        """测试 discussion_length 属性"""
        text = "这是一段测试讨论文本"
        discussion = DeathDiscussion(
            date=date(2023, 5, 15),
            department="心内科",
            discussion_text=text
        )
        assert discussion.discussion_length == len(text)

    def test_year_property(self):
        """测试 year 属性"""
        discussion = DeathDiscussion(
            date=date(2023, 12, 31),
            department="心内科",
            discussion_text="测试"
        )
        assert discussion.year == 2023


class TestClinicalKnowledge:
    """测试 ClinicalKnowledge 数据类"""

    def test_create_with_expected_risks(self):
        """测试使用 expected_risks 创建对象"""
        knowledge = ClinicalKnowledge(
            disease="急性心肌梗死",
            department="心内科",
            expected_risks=["急性心衰", "冠脉病变"],
            source="中华医学会指南"
        )
        assert knowledge.disease == "急性心肌梗死"
        assert len(knowledge.expected_risks) == 2

    def test_create_with_raw_risks(self):
        """测试使用 raw_risks 创建对象（自动解析）"""
        knowledge = ClinicalKnowledge(
            disease="急性心肌梗死",
            department="心内科",
            raw_risks="急性心衰;冠脉病变;支架内血栓",
            source="指南"
        )
        assert len(knowledge.expected_risks) == 3
        assert "支架内血栓" in knowledge.expected_risks

    def test_get_risk_categories(self):
        """测试 get_risk_categories 方法"""
        knowledge = ClinicalKnowledge(
            disease="急性心肌梗死",
            department="心内科",
            expected_risks=["急性心衰", "肺部感染", "支架内血栓"]
        )
        categories = knowledge.get_risk_categories(RISK_CATEGORY_MAP)
        assert RiskCategory.CARDIOVASCULAR in categories
        assert RiskCategory.INFECTION in categories
        assert RiskCategory.SURGICAL in categories


class TestSilentSignal:
    """测试 SilentSignal 数据类"""

    def test_create_silent_signal(self):
        """测试创建沉默信号"""
        signal = SilentSignal(
            risk_factor="呼吸衰竭加重",
            occurrence_count=5,
            importance_level=ImportanceLevel.CRITICAL,
            probable_silence_reason="可能是临床重视程度不够",
            affected_diseases=["慢阻肺急性加重", "肺炎"],
            affected_departments=["呼吸科", "ICU"],
            silence_years=3,
            silence_score=85.0
        )
        assert signal.risk_factor == "呼吸衰竭加重"
        assert signal.occurrence_count == 5
        assert signal.importance_level == ImportanceLevel.CRITICAL
        assert signal.silence_years == 3

    def test_to_dict(self):
        """测试转换为字典"""
        signal = SilentSignal(
            risk_factor="感染性休克",
            occurrence_count=3,
            importance_level=ImportanceLevel.CRITICAL,
            silence_score=90.0
        )
        d = signal.to_dict()
        assert d["risk_factor"] == "感染性休克"
        assert d["importance_level"] == "关键"
        assert d["silence_score"] == 90.0


class TestRiskCategory:
    """测试 RiskCategory 枚举"""

    def test_all_categories_exist(self):
        """测试所有风险类别都存在"""
        expected_categories = [
            "手术并发症", "感染相关", "用药错误", "诊断延误",
            "监测缺失", "营养支持", "凝血功能", "呼吸系统",
            "心血管系统", "神经系统", "肾功能", "血液系统",
            "消化系统", "代谢紊乱", "其他"
        ]
        actual_values = [cat.value for cat in RiskCategory]
        for expected in expected_categories:
            assert expected in actual_values


class TestGetRiskCategory:
    """测试 get_risk_category 函数"""

    def test_known_risk_factors(self):
        """测试已知风险因素"""
        assert get_risk_category("肺部感染") == RiskCategory.INFECTION
        assert get_risk_category("用药错误") == RiskCategory.MEDICATION
        assert get_risk_category("急性心衰") == RiskCategory.CARDIOVASCULAR
        assert get_risk_category("脑疝") == RiskCategory.NEUROLOGICAL
        assert get_risk_category("凝血功能障碍") == RiskCategory.COAGULATION

    def test_unknown_risk_factor(self):
        """测试未知风险因素返回 OTHER"""
        assert get_risk_category("未知风险因素") == RiskCategory.OTHER
        assert get_risk_category("完全不相关") == RiskCategory.OTHER


class TestCalculateSilenceScore:
    """测试 calculate_silence_score 函数"""

    def test_critical_risk_high_score(self):
        """测试关键风险因素得高分"""
        signal = SilentSignal(
            risk_factor="感染性休克",
            occurrence_count=10,
            importance_level=ImportanceLevel.CRITICAL,
            silence_years=5
        )
        score = calculate_silence_score(signal, total_expected=100, total_mentioned=20)
        # 关键因素应该得较高分（基础50 + 重要性30 + 年数10 = 90，但受上限控制）
        assert score >= 40  # 关键因素应该得较高分

    def test_low_importance_zero_years(self):
        """测试低重要性且沉默年数为0"""
        signal = SilentSignal(
            risk_factor="低风险因素",
            occurrence_count=1,
            importance_level=ImportanceLevel.LOW,
            silence_years=0
        )
        score = calculate_silence_score(signal, total_expected=100, total_mentioned=20)
        # 沉默年数为0时不应有年数权重
        assert score < 30

    def test_zero_total_expected(self):
        """测试 total_expected 为0的情况"""
        signal = SilentSignal(
            risk_factor="任何因素",
            occurrence_count=0,
            importance_level=ImportanceLevel.MODERATE
        )
        score = calculate_silence_score(signal, total_expected=0, total_mentioned=0)
        assert score == 0.0

    def test_silence_years_contribution(self):
        """测试沉默年数对分数的贡献"""
        signal1 = SilentSignal(
            risk_factor="因素A",
            occurrence_count=5,
            importance_level=ImportanceLevel.MODERATE,
            silence_years=0
        )
        signal5 = SilentSignal(
            risk_factor="因素B",
            occurrence_count=5,
            importance_level=ImportanceLevel.MODERATE,
            silence_years=5
        )
        score0 = calculate_silence_score(signal1, total_expected=50, total_mentioned=10)
        score5 = calculate_silence_score(signal5, total_expected=50, total_mentioned=10)
        # 沉默5年的分数应该更高（但最多加20分）
        assert score5 > score0


class TestRiskExtractionResult:
    """测试 RiskExtractionResult 数据类"""

    def test_create_extraction_result(self):
        """测试创建提取结果"""
        result = RiskExtractionResult(
            original_text="患者出现肺部感染和急性心衰",
            extracted_risks=["肺部感染", "急性心衰"],
            categories=[RiskCategory.INFECTION, RiskCategory.CARDIOVASCULAR],
            confidence_scores={"肺部感染": 0.85, "急性心衰": 0.90}
        )
        assert len(result.extracted_risks) == 2
        assert result.confidence_scores["肺部感染"] == 0.85

    def test_to_dict(self):
        """测试转换为字典"""
        result = RiskExtractionResult(
            original_text="测试文本",
            extracted_risks=["肺部感染"],
            categories=[RiskCategory.INFECTION],
            confidence_scores={"肺部感染": 0.85}
        )
        d = result.to_dict()
        assert d["extracted_risks"] == ["肺部感染"]
        assert d["categories"] == ["感染相关"]
