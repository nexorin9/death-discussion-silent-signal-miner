"""
数据加载模块

负责从CSV文件加载死亡讨论记录和临床知识库数据。
"""

import csv
from datetime import datetime, date
from typing import List, Optional, Tuple
from pathlib import Path

from models import DeathDiscussion, ClinicalKnowledge


class DataLoadError(Exception):
    """数据加载异常"""


class DataValidationError(DataLoadError):
    """数据验证异常"""


def parse_date(date_str: str) -> Optional[date]:
    """
    解析日期字符串

    Args:
        date_str: 日期字符串，支持多种格式

    Returns:
        date对象，解析失败返回None
    """
    date_formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y年%m月%d日",
        "%Y.%m.%d",
    ]

    date_str = date_str.strip()
    for fmt in date_formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue

    return None


def validate_death_discussion_record(record: dict, row_num: int) -> Tuple[bool, List[str]]:
    """
    验证死亡讨论记录

    Args:
        record: 记录字典
        row_num: 行号

    Returns:
        (是否有效, 错误信息列表)
    """
    errors = []

    # 验证日期
    if not record.get("日期"):
        errors.append(f"第{row_num}行: 缺少日期字段")
    elif parse_date(record["日期"]) is None:
        errors.append(f"第{row_num}行: 日期格式错误 '{record['日期']}'")

    # 验证科室
    if not record.get("科室"):
        errors.append(f"第{row_num}行: 缺少科室字段")

    # 验证讨论文本
    if not record.get("讨论文本"):
        errors.append(f"第{row_num}行: 缺少讨论文本字段")

    return len(errors) == 0, errors


def validate_clinical_knowledge_record(record: dict, row_num: int) -> Tuple[bool, List[str]]:
    """
    验证临床知识库记录

    Args:
        record: 记录字典
        row_num: 行号

    Returns:
        (是否有效, 错误信息列表)
    """
    errors = []

    # 验证病种
    if not record.get("病种"):
        errors.append(f"第{row_num}行: 缺少病种字段")

    # 验证科室
    if not record.get("科室"):
        errors.append(f"第{row_num}行: 缺少科室字段")

    # 验证应讨论的高危因素
    if not record.get("应讨论的高危因素"):
        errors.append(f"第{row_num}行: 缺少应讨论的高危因素字段")

    return len(errors) == 0, errors


def load_death_discussions(csv_path: str, skip_validation: bool = False) -> List[DeathDiscussion]:
    """
    加载死亡讨论记录

    Args:
        csv_path: CSV文件路径
        skip_validation: 是否跳过数据验证

    Returns:
        死亡讨论记录列表

    Raises:
        DataLoadError: 文件读取或解析错误
        DataValidationError: 数据验证失败
    """
    path = Path(csv_path)

    if not path.exists():
        raise DataLoadError(f"文件不存在: {csv_path}")

    if not path.is_file():
        raise DataLoadError(f"路径不是文件: {csv_path}")

    if path.suffix.lower() != '.csv':
        raise DataLoadError(f"期望CSV文件，得到: {csv_path}")

    discussions = []
    errors = []
    warnings = []

    try:
        with open(path, 'r', encoding='utf-8') as f:
            # 尝试检测分隔符
            first_line = f.readline()
            f.seek(0)

            if '\t' in first_line:
                reader = csv.DictReader(f, delimiter='\t')
            else:
                reader = csv.DictReader(f)

            # 验证列名
            if reader.fieldnames is None:
                raise DataLoadError(f"CSV文件为空或格式错误: {csv_path}")

            required_fields = {"日期", "科室", "讨论文本", "提到的高危因素"}
            missing_fields = required_fields - set(reader.fieldnames)
            if missing_fields:
                raise DataValidationError(
                    f"缺少必需列: {', '.join(missing_fields)}，实际列名: {', '.join(reader.fieldnames)}"
                )

            for row_num, row in enumerate(reader, start=2):  # start=2 因为第1行是标题
                # 清理字段名中的空格
                cleaned_row = {k.strip(): v.strip() if v else "" for k, v in row.items()}

                # 验证记录
                if not skip_validation:
                    is_valid, record_errors = validate_death_discussion_record(cleaned_row, row_num)
                    if not is_valid:
                        errors.extend(record_errors)
                        continue

                # 解析日期
                parsed_date = parse_date(cleaned_row.get("日期", ""))
                if parsed_date is None:
                    warnings.append(f"第{row_num}行: 无法解析日期 '{cleaned_row.get('日期')}'，跳过")
                    continue

                # 创建讨论记录对象
                discussion = DeathDiscussion(
                    date=parsed_date,
                    department=cleaned_row.get("科室", "").strip(),
                    discussion_text=cleaned_row.get("讨论文本", "").strip(),
                    raw_risks=cleaned_row.get("提到的高危因素", "").strip()
                )

                discussions.append(discussion)

    except csv.Error as e:
        raise DataLoadError(f"CSV解析错误: {e}") from e
    except UnicodeDecodeError:
        # 尝试其他编码
        try:
            with open(path, 'r', encoding='gbk') as f:
                reader = csv.DictReader(f)
                for row_num, row in enumerate(reader, start=2):
                    cleaned_row = {k.strip(): v.strip() if v else "" for k, v in row.items()}
                    parsed_date = parse_date(cleaned_row.get("日期", ""))
                    if parsed_date is None:
                        continue
                    discussion = DeathDiscussion(
                        date=parsed_date,
                        department=cleaned_row.get("科室", "").strip(),
                        discussion_text=cleaned_row.get("讨论文本", "").strip(),
                        raw_risks=cleaned_row.get("提到的高危因素", "").strip()
                    )
                    discussions.append(discussion)
        except Exception as e:
            raise DataLoadError(f"文件读取失败（已尝试utf-8和gbk编码）: {e}") from e

    if errors and not skip_validation:
        error_summary = "\n".join(errors[:10])  # 最多显示10个错误
        if len(errors) > 10:
            error_summary += f"\n... 还有 {len(errors) - 10} 个错误"
        raise DataValidationError(f"数据验证失败:\n{error_summary}")

    if not discussions:
        raise DataLoadError(f"未能加载任何有效记录: {csv_path}")

    return discussions


def load_clinical_knowledge(csv_path: str, skip_validation: bool = False) -> List[ClinicalKnowledge]:
    """
    加载临床知识库

    Args:
        csv_path: CSV文件路径
        skip_validation: 是否跳过数据验证

    Returns:
        临床知识库列表

    Raises:
        DataLoadError: 文件读取或解析错误
        DataValidationError: 数据验证失败
    """
    path = Path(csv_path)

    if not path.exists():
        raise DataLoadError(f"文件不存在: {csv_path}")

    if not path.is_file():
        raise DataLoadError(f"路径不是文件: {csv_path}")

    if path.suffix.lower() != '.csv':
        raise DataLoadError(f"期望CSV文件，得到: {csv_path}")

    knowledge_list = []
    errors = []

    try:
        with open(path, 'r', encoding='utf-8') as f:
            first_line = f.readline()
            f.seek(0)

            if '\t' in first_line:
                reader = csv.DictReader(f, delimiter='\t')
            else:
                reader = csv.DictReader(f)

            if reader.fieldnames is None:
                raise DataLoadError(f"CSV文件为空或格式错误: {csv_path}")

            required_fields = {"病种", "科室", "应讨论的高危因素"}
            missing_fields = required_fields - set(reader.fieldnames)
            if missing_fields:
                raise DataValidationError(
                    f"缺少必需列: {', '.join(missing_fields)}，实际列名: {', '.join(reader.fieldnames)}"
                )

            for row_num, row in enumerate(reader, start=2):
                cleaned_row = {k.strip(): v.strip() if v else "" for k, v in row.items()}

                if not skip_validation:
                    is_valid, record_errors = validate_clinical_knowledge_record(cleaned_row, row_num)
                    if not is_valid:
                        errors.extend(record_errors)
                        continue

                knowledge = ClinicalKnowledge(
                    disease=cleaned_row.get("病种", "").strip(),
                    department=cleaned_row.get("科室", "").strip(),
                    expected_risks=[],  # 通过raw_risks解析
                    source=cleaned_row.get("来源依据", "").strip(),
                    raw_risks=cleaned_row.get("应讨论的高危因素", "").strip()
                )

                knowledge_list.append(knowledge)

    except csv.Error as e:
        raise DataLoadError(f"CSV解析错误: {e}") from e
    except UnicodeDecodeError:
        try:
            with open(path, 'r', encoding='gbk') as f:
                reader = csv.DictReader(f)
                for row_num, row in enumerate(reader, start=2):
                    cleaned_row = {k.strip(): v.strip() if v else "" for k, v in row.items()}
                    knowledge = ClinicalKnowledge(
                        disease=cleaned_row.get("病种", "").strip(),
                        department=cleaned_row.get("科室", "").strip(),
                        expected_risks=[],
                        source=cleaned_row.get("来源依据", "").strip(),
                        raw_risks=cleaned_row.get("应讨论的高危因素", "").strip()
                    )
                    knowledge_list.append(knowledge)
        except Exception as e:
            raise DataLoadError(f"文件读取失败（已尝试utf-8和gbk编码）: {e}") from e

    if errors and not skip_validation:
        error_summary = "\n".join(errors[:10])
        if len(errors) > 10:
            error_summary += f"\n... 还有 {len(errors) - 10} 个错误"
        raise DataValidationError(f"数据验证失败:\n{error_summary}")

    if not knowledge_list:
        raise DataLoadError(f"未能加载任何有效记录: {csv_path}")

    return knowledge_list


def get_data_summary(discussions: List[DeathDiscussion]) -> dict:
    """
    获取数据摘要信息

    Args:
        discussions: 死亡讨论记录列表

    Returns:
        包含摘要信息的字典
    """
    if not discussions:
        return {
            "total_count": 0,
            "year_range": None,
            "departments": [],
            "avg_text_length": 0
        }

    years = set(d.year for d in discussions)
    departments = set(d.department for d in discussions)
    avg_length = sum(d.discussion_length for d in discussions) / len(discussions)

    return {
        "total_count": len(discussions),
        "year_range": f"{min(years)}-{max(years)}" if len(years) > 1 else str(min(years)),
        "departments": sorted(departments),
        "department_count": len(departments),
        "avg_text_length": round(avg_length, 1)
    }


if __name__ == "__main__":
    # 测试数据加载
    import sys

    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
        print(f"加载文件: {csv_path}")

        try:
            if "clinical" in csv_path.lower():
                data = load_clinical_knowledge(csv_path)
                print(f"加载成功: {len(data)} 条临床知识")
                for item in data[:3]:
                    print(f"  - {item.disease} ({item.department}): {len(item.expected_risks)} 个风险因素")
            else:
                data = load_death_discussions(csv_path)
                print(f"加载成功: {len(data)} 条讨论记录")
                summary = get_data_summary(data)
                print(f"  总数: {summary['total_count']}")
                print(f"  年份范围: {summary['year_range']}")
                print(f"  科室: {', '.join(summary['departments'])}")
        except DataLoadError as e:
            print(f"加载失败: {e}")
            sys.exit(1)
    else:
        print("用法: python data_loader.py <csv文件路径>")
        sys.exit(1)