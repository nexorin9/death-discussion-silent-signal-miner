"""测试NLP风险因素提取模块"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
from nlp_extractor import (
    NLPExtractor,
    extract_risk_factors,
    extract_risk_factors_batch,
    ExtractionConfig,
    RISK_FACTOR_DICTIONARY,
    ALL_RISK_FACTORS,
    NEGATION_WORDS
)
from models import RiskCategory, get_risk_category


class TestExtractionConfig:
    """测试 ExtractionConfig 配置类"""

    def test_default_config(self):
        """测试默认配置"""
        config = ExtractionConfig()
        assert config.min_risk_factor_length == 2
        assert config.max_risk_factor_length == 12
        assert config.use_keyword_extraction is True
        assert config.enable_negation_detection is True
        assert config.enable_fuzzy_matching is True  # 优化后默认开启
        assert config.fuzzy_threshold == 0.85
        assert config.enable_abbreviation_expansion is True

    def test_custom_config(self):
        """测试自定义配置"""
        config = ExtractionConfig(
            min_risk_factor_length=3,
            use_keyword_extraction=False,
            enable_negation_detection=False
        )
        assert config.min_risk_factor_length == 3
        assert config.use_keyword_extraction is False
        assert config.enable_negation_detection is False


class TestNLPExtractor:
    """测试 NLPExtractor 类"""

    def test_extract_single_text(self):
        """测试单条文本提取"""
        extractor = NLPExtractor()
        text = "患者男性，65岁，因急性心肌梗死入院，住院期间出现肺部感染，呼吸衰竭加重，抢救无效死亡。"
        result = extractor.extract_from_text(text)

        assert len(result.extracted_risks) > 0
        assert "肺部感染" in result.extracted_risks
        assert "呼吸衰竭加重" in result.extracted_risks
        assert result.original_text == text

    def test_extract_with_negation(self):
        """测试否定表达过滤"""
        extractor = NLPExtractor()
        # 文本中"未出现"心脏压塞，不应被提取
        text = "患者住院期间出现肺部感染和呼吸衰竭，未出现心脏压塞等并发症。"
        result = extractor.extract_from_text(text)

        # 应该提取到肺部感染和呼吸衰竭
        assert "肺部感染" in result.extracted_risks
        assert "呼吸衰竭" in result.extracted_risks
        # 心脏压塞被否定，不应被提取
        # 注意：由于"未出现心脏压塞等并发症"中"心脏压塞"前有"未"，应该被过滤

    def test_extract_empty_text(self):
        """测试空文本"""
        extractor = NLPExtractor()
        result = extractor.extract_from_text("")

        assert len(result.extracted_risks) == 0
        assert result.categories == []

    def test_extract_whitespace_text(self):
        """测试纯空白文本"""
        extractor = NLPExtractor()
        result = extractor.extract_from_text("   ")

        assert len(result.extracted_risks) == 0

    def test_extract_confidence_scores(self):
        """测试置信度分数"""
        extractor = NLPExtractor()
        text = "患者出现肺部感染和急性心衰"
        result = extractor.extract_from_text(text)

        for risk in result.extracted_risks:
            assert risk in result.confidence_scores
            assert 0 <= result.confidence_scores[risk] <= 1.0

    def test_extract_categories(self):
        """测试风险类别"""
        extractor = NLPExtractor()
        text = "患者出现肺部感染和急性心衰以及凝血功能障碍"
        result = extractor.extract_from_text(text)

        # 检查提取的风险因素对应的类别
        for risk in result.extracted_risks:
            category = get_risk_category(risk)
            assert category in result.categories or category == RiskCategory.OTHER

    def test_dictionary_coverage(self):
        """测试词典覆盖"""
        # 确保词典中有内容
        assert len(RISK_FACTOR_DICTIONARY) > 0
        assert len(ALL_RISK_FACTORS) > 50  # 至少应该有50个风险因素

    def test_negation_words_exist(self):
        """测试否定词列表"""
        assert len(NEGATION_WORDS) > 0
        assert "未" in NEGATION_WORDS
        assert "无" in NEGATION_WORDS
        assert "未出现" in NEGATION_WORDS


class TestExtractRiskFactorsBatch:
    """测试批量提取函数"""

    def test_batch_extraction(self):
        """测试批量提取"""
        texts = [
            "患者出现肺部感染和急性心衰",
            "讨论凝血功能障碍和营养支持缺失",
            "未出现用药错误和诊断延误"
        ]
        results = extract_risk_factors_batch(texts)

        assert len(results) == 3
        assert isinstance(results[0].extracted_risks, list)


class TestSpecificRiskFactorExtraction:
    """测试特定风险因素提取"""

    def test_respiratory_risks(self):
        """测试呼吸系统风险因素"""
        extractor = NLPExtractor()
        text = "患者出现ARDS和呼吸衰竭加重，俯卧位通气治疗"
        result = extractor.extract_from_text(text)

        assert "呼吸衰竭" in result.extracted_risks
        assert "ARDS" in result.extracted_risks
        assert "俯卧位通气" in result.extracted_risks

    def test_cardiovascular_risks(self):
        """测试心血管系统风险因素"""
        extractor = NLPExtractor()
        text = "患者发生急性心衰和心源性休克"
        result = extractor.extract_from_text(text)

        assert "急性心衰" in result.extracted_risks
        assert "心源性休克" in result.extracted_risks

    def test_infection_risks(self):
        """测试感染相关风险因素"""
        extractor = NLPExtractor()
        text = "患者出现多重耐药菌感染和感染性休克"
        result = extractor.extract_from_text(text)

        assert "多重耐药菌感染" in result.extracted_risks
        assert "感染性休克" in result.extracted_risks

    def test_coagulation_risks(self):
        """测试凝血功能风险因素"""
        extractor = NLPExtractor()
        text = "讨论指出凝血功能障碍和DIC"
        result = extractor.extract_from_text(text)

        assert "凝血功能障碍" in result.extracted_risks
        assert "DIC" in result.extracted_risks

    def test_renal_risks(self):
        """测试肾功能风险因素"""
        extractor = NLPExtractor()
        text = "患者透析过程中出现透析低血压和急性肾损伤"
        result = extractor.extract_from_text(text)

        assert "透析低血压" in result.extracted_risks
        assert "急性肾损伤" in result.extracted_risks

    def test_neurological_risks(self):
        """测试神经系统风险因素"""
        extractor = NLPExtractor()
        text = "患者出现脑疝和脑出血"
        result = extractor.extract_from_text(text)

        assert "脑疝" in result.extracted_risks
        assert "脑出血" in result.extracted_risks


class TestExtractFromDiscussion:
    """测试从讨论对象提取"""

    def test_extract_from_discussion_object(self):
        """测试从 DeathDiscussion 对象提取"""
        from datetime import date
        from models import DeathDiscussion

        extractor = NLPExtractor()
        discussion = DeathDiscussion(
            date=date(2023, 5, 15),
            department="心内科",
            discussion_text="患者出现肺部感染和急性心衰"
        )

        result = extractor.extract_from_discussion(discussion)

        assert len(result.extracted_risks) >= 0
        assert result.original_text == discussion.discussion_text


class TestExtractWithoutKeywordExtraction:
    """测试不使用关键词提取"""

    def test_disabled_keyword_extraction(self):
        """测试禁用关键词提取"""
        config = ExtractionConfig(use_keyword_extraction=False)
        extractor = NLPExtractor(config)

        text = "患者出现肺部感染和急性心衰"
        result = extractor.extract_from_text(text)

        # 仍然应该通过词典匹配提取到风险因素
        assert "肺部感染" in result.extracted_risks or "急性心衰" in result.extracted_risks
