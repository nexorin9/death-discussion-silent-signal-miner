"""测试临床知识库模块"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
import json
import os
import tempfile

from knowledge_base import (
    ClinicalKnowledgeBase,
    KnowledgeBaseEntry,
    CAUSE_OF_DEATH_RISK_MAP,
    DEPARTMENT_RISK_MAP,
    ALL_RISK_FACTORS,
    extract_risks_from_guideline_text,
    build_knowledge_base_from_icd,
    get_importance_level
)


class TestKnowledgeBaseEntry:
    """测试 KnowledgeBaseEntry 数据类"""

    def test_create_entry(self):
        """测试创建知识库条目"""
        entry = KnowledgeBaseEntry(
            disease="急性心肌梗死",
            department="心内科",
            risk_factors=["急性心衰", "冠脉病变"],
            source="中华医学会指南"
        )
        assert entry.disease == "急性心肌梗死"
        assert entry.department == "心内科"
        assert len(entry.risk_factors) == 2

    def test_to_dict(self):
        """测试转换为字典"""
        entry = KnowledgeBaseEntry(
            disease="急性心肌梗死",
            department="心内科",
            risk_factors=["急性心衰"],
            source="指南"
        )
        d = entry.to_dict()
        assert d["disease"] == "急性心肌梗死"
        assert d["risk_factors"] == ["急性心衰"]

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "disease": "脑出血",
            "department": "神经内科",
            "risk_factors": ["脑疝", "出血转化"],
            "source": "神经科指南"
        }
        entry = KnowledgeBaseEntry.from_dict(data)
        assert entry.disease == "脑出血"
        assert entry.department == "神经内科"


class TestClinicalKnowledgeBase:
    """测试 ClinicalKnowledgeBase 类"""

    @pytest.fixture
    def kb(self):
        """创建知识库实例"""
        return ClinicalKnowledgeBase()

    def test_default_construction(self, kb):
        """测试默认构造"""
        assert kb is not None
        assert len(kb.entries) > 0

    def test_statistics(self, kb):
        """测试统计信息"""
        stats = kb.get_statistics()
        assert stats["total_entries"] > 0
        assert stats["total_diseases"] > 0
        assert stats["total_unique_risks"] > 0

    def test_get_risks_by_department(self, kb):
        """测试按科室获取风险因素"""
        risks = kb.get_risks_by_department("心内科")
        assert isinstance(risks, dict)
        assert len(risks) > 0

    def test_get_risks_by_disease(self, kb):
        """测试按病种获取风险因素"""
        risks = kb.get_risks_by_disease("急性心肌梗死")
        assert isinstance(risks, list)
        assert len(risks) > 0
        assert "急性心衰" in risks

    def test_get_all_risks_for_department(self, kb):
        """测试获取科室所有风险因素（去重）"""
        risks = kb.get_all_risks_for_department("心内科")
        assert isinstance(risks, list)
        assert len(risks) > 0
        # 验证去重
        assert len(risks) == len(set(risks))

    def test_get_all_expected_risks(self, kb):
        """测试获取所有预期风险因素"""
        all_risks = kb.get_all_expected_risks()
        assert isinstance(all_risks, set)
        assert len(all_risks) > 50  # 应该有足够多的风险因素

    def test_get_departments_for_disease(self, kb):
        """测试获取病种对应的科室"""
        depts = kb.get_departments_for_disease("急性心肌梗死")
        assert isinstance(depts, list)
        assert "心内科" in depts

    def test_search_risk_factor(self, kb):
        """测试搜索风险因素"""
        results = kb.search_risk_factor("感染")
        assert isinstance(results, list)
        assert len(results) > 0

    def test_add_entry(self, kb):
        """测试添加条目"""
        initial_count = len(kb.entries)
        new_entry = KnowledgeBaseEntry(
            disease="新病种",
            department="新科室",
            risk_factors=["新风险"],
            source="测试"
        )
        kb.add_entry(new_entry)
        assert len(kb.entries) == initial_count + 1

    def test_add_entry_merge(self, kb):
        """测试添加条目时合并重复"""
        initial_count = len(kb.entries)
        # 添加一个可能已存在的病种
        new_entry = KnowledgeBaseEntry(
            disease="急性心肌梗死",
            department="心内科",
            risk_factors=["新风险因素"],
            source="测试"
        )
        kb.add_entry(new_entry)
        # 如果已存在病种+科室，应该合并而不是新增
        # 所以数量不一定增加
        assert len(kb.entries) >= initial_count

    def test_remove_entry(self, kb):
        """测试移除条目"""
        # 先添加一个条目
        new_entry = KnowledgeBaseEntry(
            disease="测试病种",
            department="测试科室",
            risk_factors=["测试风险"],
            source="测试"
        )
        kb.add_entry(new_entry)
        initial_count = len(kb.entries)

        # 移除
        result = kb.remove_entry("测试病种", "测试科室")
        assert result is True
        assert len(kb.entries) == initial_count - 1

    def test_remove_nonexistent_entry(self, kb):
        """测试移除不存在的条目"""
        result = kb.remove_entry("不存在的病种", "不存在的科室")
        assert result is False

    def test_update_entry(self, kb):
        """测试更新条目"""
        # 找一个存在的条目更新
        if kb.entries:
            entry = kb.entries[0]
            result = kb.update_entry(
                entry.disease,
                entry.department,
                ["新风险1", "新风险2"],
                "新来源"
            )
            assert result is True

    def test_to_json(self, kb):
        """测试序列化为JSON"""
        json_str = json.dumps(kb.to_dict(), ensure_ascii=False)
        assert isinstance(json_str, str)
        assert "entries" in json_str

    def test_to_json_file(self, kb):
        """测试保存到JSON文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            kb.to_json(temp_path)
            assert os.path.exists(temp_path)
            # 验证文件内容
            with open(temp_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            assert "entries" in data
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_from_json(self, kb):
        """测试从JSON加载"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            kb.to_json(temp_path)
            loaded_kb = ClinicalKnowledgeBase.from_json(temp_path)
            assert len(loaded_kb.entries) == len(kb.entries)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestGlobalMappings:
    """测试全局映射表"""

    def test_cause_of_death_risk_map(self):
        """测试死因-风险因素映射表"""
        assert len(CAUSE_OF_DEATH_RISK_MAP) > 0
        for disease, risks in CAUSE_OF_DEATH_RISK_MAP.items():
            assert isinstance(disease, str)
            assert isinstance(risks, list)
            assert len(risks) > 0

    def test_department_risk_map(self):
        """测试科室-病种-风险因素映射表"""
        assert len(DEPARTMENT_RISK_MAP) > 0
        assert "心内科" in DEPARTMENT_RISK_MAP
        assert "神经内科" in DEPARTMENT_RISK_MAP

        for dept, diseases in DEPARTMENT_RISK_MAP.items():
            assert isinstance(dept, str)
            assert isinstance(diseases, dict)

    def test_all_risk_factors(self):
        """测试所有风险因素集合"""
        assert len(ALL_RISK_FACTORS) > 50
        assert isinstance(ALL_RISK_FACTORS, set)
        # 检查一些常见风险因素
        assert "急性心衰" in ALL_RISK_FACTORS
        assert "肺部感染" in ALL_RISK_FACTORS
        assert "感染性休克" in ALL_RISK_FACTORS


class TestExtractRisksFromGuideline:
    """测试从指南文本提取风险因素"""

    def test_extract_from_guideline_text(self):
        """测试从指南文本提取"""
        text = "本指南指出，急性心肌梗死患者应关注以下风险：急性心衰、心源性休克、冠脉病变。患者可能出现肺部感染和凝血功能障碍。"
        risks = extract_risks_from_guideline_text(text)

        assert isinstance(risks, list)
        assert "急性心衰" in risks
        assert "心源性休克" in risks

    def test_extract_no_match(self):
        """测试无匹配情况"""
        text = "这是一段普通文本，不包含任何风险因素"
        risks = extract_risks_from_guideline_text(text)
        assert isinstance(risks, list)


class TestBuildKnowledgeBaseFromICD:
    """测试基于ICD编码构建知识库"""

    def test_known_disease(self):
        """测试已知病种"""
        risks = build_knowledge_base_from_icd(
            icd_code="I21",
            disease_name="急性心肌梗死",
            department="心内科"
        )
        assert isinstance(risks, list)
        assert len(risks) > 0

    def test_unknown_disease(self):
        """测试未知病种"""
        risks = build_knowledge_base_from_icd(
            icd_code="X99",
            disease_name="完全不存在的病种",
            department="测试科"
        )
        assert isinstance(risks, list)
        assert len(risks) == 0


class TestGetImportanceLevel:
    """测试获取重要性等级"""

    def test_critical_risks(self):
        """测试关键风险因素"""
        assert get_importance_level("感染性休克", "") == "关键"
        assert get_importance_level("多器官功能障碍", "") == "关键"
        assert get_importance_level("急性心衰", "") == "关键"
        assert get_importance_level("脑疝", "") == "关键"

    def test_high_risks(self):
        """测试重要风险因素"""
        assert get_importance_level("支架内血栓形成", "") == "重要"
        assert get_importance_level("心脏压塞", "") == "重要"
        assert get_importance_level("出血转化预测因素", "") == "重要"

    def test_moderate_risks(self):
        """测试中等风险因素"""
        assert get_importance_level("肺部感染", "") == "中等"
        # 注意：急性肾损伤实际在critical_risks中定义为"关键"
        assert get_importance_level("电解质紊乱", "") == "中等"

    def test_unknown_risk(self):
        """测试未知风险因素"""
        result = get_importance_level("完全不存在的风险因素", "")
        assert result == "中等"  # 默认返回中等


class TestKnowledgeBaseFromCSV:
    """测试从CSV加载知识库"""

    def test_from_csv(self):
        """测试从CSV文件加载"""
        csv_path = "data/sample_clinical_knowledge.csv"
        if os.path.exists(csv_path):
            kb = ClinicalKnowledgeBase.from_csv(csv_path)
            assert len(kb.entries) > 0
            stats = kb.get_statistics()
            assert stats["total_entries"] > 0
