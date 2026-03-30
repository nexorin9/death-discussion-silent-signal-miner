"""
基础命令行界面

支持通过命令行参数指定CSV文件路径进行数据加载。
"""

import argparse
import sys
from pathlib import Path

from data_loader import (
    load_death_discussions,
    load_clinical_knowledge,
    get_data_summary,
    DataLoadError,
    DataValidationError
)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="死亡讨论记录数据加载工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python basic_cli.py --input data/sample_death_discussion.csv
  python basic_cli.py --input data/sample_death_discussion.csv --knowledge data/sample_clinical_knowledge.csv
  python basic_cli.py -i data/sample_death_discussion.csv --skip-validation
        """
    )

    parser.add_argument(
        "-i", "--input",
        required=True,
        help="死亡讨论记录CSV文件路径"
    )

    parser.add_argument(
        "-k", "--knowledge",
        help="临床知识库CSV文件路径（可选）"
    )

    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="跳过数据验证"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细输出"
    )

    args = parser.parse_args()

    # 验证输入文件
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误: 文件不存在 - {args.input}", file=sys.stderr)
        sys.exit(1)

    if not input_path.is_file():
        print(f"错误: 路径不是文件 - {args.input}", file=sys.stderr)
        sys.exit(1)

    # 加载死亡讨论记录
    print(f"正在加载死亡讨论记录: {args.input}")
    try:
        discussions = load_death_discussions(
            args.input,
            skip_validation=args.skip_validation
        )
        summary = get_data_summary(discussions)

        print(f"\n加载成功! 共 {summary['total_count']} 条记录")
        print(f"  时间范围: {summary['year_range']}")
        print(f"  涉及科室: {summary['department_count']} 个")
        print(f"  平均讨论长度: {summary['avg_text_length']} 字符")

        if args.verbose:
            print("\n科室列表:")
            for dept in summary['departments']:
                print(f"  - {dept}")

    except DataValidationError as e:
        print(f"数据验证错误:\n{e}", file=sys.stderr)
        sys.exit(2)
    except DataLoadError as e:
        print(f"加载错误: {e}", file=sys.stderr)
        sys.exit(1)

    # 如果指定了知识库文件，也加载它
    if args.knowledge:
        knowledge_path = Path(args.knowledge)
        if not knowledge_path.exists():
            print(f"\n警告: 知识库文件不存在 - {args.knowledge}", file=sys.stderr)
        else:
            print(f"\n正在加载临床知识库: {args.knowledge}")
            try:
                knowledge = load_clinical_knowledge(
                    args.knowledge,
                    skip_validation=args.skip_validation
                )
                print(f"加载成功! 共 {len(knowledge)} 条知识")

                if args.verbose:
                    print("\n知识库内容:")
                    for item in knowledge:
                        print(f"  - {item.disease} ({item.department}): {len(item.expected_risks)} 个风险因素")

            except (DataLoadError, DataValidationError) as e:
                print(f"知识库加载错误: {e}", file=sys.stderr)

    print("\n数据加载完成!")


if __name__ == "__main__":
    main()