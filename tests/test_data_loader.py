"""测试数据加载模块"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
import csv
import os
import tempfile
from datetime import date

from data_loader import (
    parse_date,
    validate_death_discussion_record,
    validate_clinical_knowledge_record,
    load_death_discussions,
    load_clinical_knowledge,
    get_data_summary,
    DataLoadError,
    DataValidationError
)


class TestParseDate:
    """测试 parse_date 函数"""

    def test_parse_standard_format(self):
        """测试标准格式 YYYY-MM-DD"""
        result = parse_date("2023-05-15")
        assert result == date(2023, 5, 15)

    def test_parse_slash_format(self):
        """测试斜杠格式 YYYY/MM/DD"""
        result = parse_date("2023/05/15")
        assert result == date(2023, 5, 15)

    def test_parse_chinese_format(self):
        """测试中文格式 YYYY年MM月DD日"""
        result = parse_date("2023年05月15日")
        assert result == date(2023, 5, 15)

    def test_parse_dot_format(self):
        """测试点号格式 YYYY.MM.DD"""
        result = parse_date("2023.05.15")
        assert result == date(2023, 5, 15)

    def test_parse_invalid_format(self):
        """测试无效日期格式"""
        result = parse_date("2023-13-45")  # 不存在的日期
        assert result is None

    def test_parse_empty_string(self):
        """测试空字符串"""
        result = parse_date("")
        assert result is None

    def test_parse_whitespace(self):
        """测试带空格的日期"""
        result = parse_date("  2023-05-15  ")
        assert result == date(2023, 5, 15)


class TestValidateDeathDiscussionRecord:
    """测试 validate_death_discussion_record 函数"""

    def test_valid_record(self):
        """测试有效记录"""
        record = {
            "日期": "2023-05-15",
            "科室": "心内科",
            "讨论文本": "患者讨论内容"
        }
        is_valid, errors = validate_death_discussion_record(record, 2)
        assert is_valid is True
        assert len(errors) == 0

    def test_missing_date(self):
        """测试缺少日期"""
        record = {
            "日期": "",
            "科室": "心内科",
            "讨论文本": "患者讨论内容"
        }
        is_valid, errors = validate_death_discussion_record(record, 2)
        assert is_valid is False
        assert any("日期" in e for e in errors)

    def test_invalid_date_format(self):
        """测试无效日期格式"""
        record = {
            "日期": "2023年",  # 错误格式
            "科室": "心内科",
            "讨论文本": "患者讨论内容"
        }
        is_valid, errors = validate_death_discussion_record(record, 2)
        assert is_valid is False

    def test_missing_department(self):
        """测试缺少科室"""
        record = {
            "日期": "2023-05-15",
            "科室": "",
            "讨论文本": "患者讨论内容"
        }
        is_valid, errors = validate_death_discussion_record(record, 2)
        assert is_valid is False
        assert any("科室" in e for e in errors)

    def test_missing_discussion_text(self):
        """测试缺少讨论文本"""
        record = {
            "日期": "2023-05-15",
            "科室": "心内科",
            "讨论文本": ""
        }
        is_valid, errors = validate_death_discussion_record(record, 2)
        assert is_valid is False
        assert any("讨论文本" in e for e in errors)


class TestValidateClinicalKnowledgeRecord:
    """测试 validate_clinical_knowledge_record 函数"""

    def test_valid_record(self):
        """测试有效记录"""
        record = {
            "病种": "急性心肌梗死",
            "科室": "心内科",
            "应讨论的高危因素": "急性心衰;冠脉病变"
        }
        is_valid, errors = validate_clinical_knowledge_record(record, 2)
        assert is_valid is True
        assert len(errors) == 0

    def test_missing_disease(self):
        """测试缺少病种"""
        record = {
            "病种": "",
            "科室": "心内科",
            "应讨论的高危因素": "急性心衰"
        }
        is_valid, errors = validate_clinical_knowledge_record(record, 2)
        assert is_valid is False
        assert any("病种" in e for e in errors)

    def test_missing_department(self):
        """测试缺少科室"""
        record = {
            "病种": "急性心肌梗死",
            "科室": "",
            "应讨论的高危因素": "急性心衰"
        }
        is_valid, errors = validate_clinical_knowledge_record(record, 2)
        assert is_valid is False

    def test_missing_risks(self):
        """测试缺少高危因素"""
        record = {
            "病种": "急性心肌梗死",
            "科室": "心内科",
            "应讨论的高危因素": ""
        }
        is_valid, errors = validate_clinical_knowledge_record(record, 2)
        assert is_valid is False


class TestLoadDeathDiscussions:
    """测试 load_death_discussions 函数"""

    def test_load_from_csv_file(self):
        """测试从CSV文件加载"""
        # 使用项目自带的样例数据
        csv_path = "data/sample_death_discussion.csv"
        if os.path.exists(csv_path):
            discussions = load_death_discussions(csv_path)
            assert len(discussions) > 0
            assert all(hasattr(d, 'date') for d in discussions)
            assert all(hasattr(d, 'department') for d in discussions)

    def test_file_not_exists(self):
        """测试文件不存在"""
        with pytest.raises(DataLoadError):
            load_death_discussions("nonexistent_file.csv")

    def test_skip_validation(self):
        """测试跳过验证"""
        csv_path = "data/sample_death_discussion.csv"
        if os.path.exists(csv_path):
            # 即使数据有问题，跳过验证也不应报错
            discussions = load_death_discussions(csv_path, skip_validation=True)
            assert len(discussions) > 0

    def test_multiple_date_formats(self):
        """测试多种日期格式"""
        content = """日期,科室,讨论文本,提到的高危因素
2023-05-15,心内科,测试内容1,肺部感染
2023/05/20,呼吸科,测试内容2,急性心衰
2023年05月25日,ICU,测试内容3,感染性休克"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_path = f.name

        try:
            discussions = load_death_discussions(temp_path, skip_validation=True)
            assert len(discussions) == 3
            dates = [d.date for d in discussions]
            assert date(2023, 5, 15) in dates
            assert date(2023, 5, 20) in dates
            assert date(2023, 5, 25) in dates
        finally:
            os.unlink(temp_path)


class TestLoadClinicalKnowledge:
    """测试 load_clinical_knowledge 函数"""

    def test_load_from_csv_file(self):
        """测试从CSV文件加载"""
        csv_path = "data/sample_clinical_knowledge.csv"
        if os.path.exists(csv_path):
            knowledge = load_clinical_knowledge(csv_path)
            assert len(knowledge) > 0
            assert all(hasattr(k, 'disease') for k in knowledge)
            assert all(hasattr(k, 'expected_risks') for k in knowledge)

    def test_file_not_exists(self):
        """测试文件不存在"""
        with pytest.raises(DataLoadError):
            load_clinical_knowledge("nonexistent_file.csv")

    def test_skip_validation(self):
        """测试跳过验证"""
        csv_path = "data/sample_clinical_knowledge.csv"
        if os.path.exists(csv_path):
            knowledge = load_clinical_knowledge(csv_path, skip_validation=True)
            assert len(knowledge) > 0


class TestGetDataSummary:
    """测试 get_data_summary 函数"""

    def test_empty_list(self):
        """测试空列表"""
        summary = get_data_summary([])
        assert summary["total_count"] == 0
        assert summary["year_range"] is None
        assert summary["departments"] == []

    def test_single_discussion(self):
        """测试单条记录"""
        from models import DeathDiscussion
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="心内科",
                discussion_text="测试讨论内容"
            )
        ]
        summary = get_data_summary(discussions)
        assert summary["total_count"] == 1
        assert summary["year_range"] == "2023"
        assert summary["department_count"] == 1
        assert "心内科" in summary["departments"]

    def test_multiple_departments(self):
        """测试多科室"""
        from models import DeathDiscussion
        discussions = [
            DeathDiscussion(
                date=date(2023, 5, 15),
                department="心内科",
                discussion_text="内容1"
            ),
            DeathDiscussion(
                date=date(2023, 6, 20),
                department="呼吸科",
                discussion_text="内容2"
            ),
            DeathDiscussion(
                date=date(2024, 1, 10),
                department="心内科",
                discussion_text="内容3"
            )
        ]
        summary = get_data_summary(discussions)
        assert summary["total_count"] == 3
        assert summary["department_count"] == 2
        assert summary["year_range"] == "2023-2024"
