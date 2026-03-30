"""
死亡讨论沉默信号挖掘器 - 主程序入口

整合所有模块，提供完整的分析流程。
"""

import argparse
import json
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from logger import get_logger, DataLoadError as LoggerDataLoadError, NLPProcessError, ReportGenerationError
from data_loader import load_death_discussions, load_clinical_knowledge, DataLoadError, get_data_summary
from knowledge_base import ClinicalKnowledgeBase, KnowledgeBaseEntry
from nlp_extractor import extract_risk_factors, extract_risk_factors_batch
from silence_detector import SilenceDetector, SilenceDetectionConfig
from silence_reason_generator import batch_generate_silence_reasons
from report_generator import ReportGenerator, ReportConfig, generate_report
from html_renderer import HTMLRenderer, render_report
from llm_client import LLMClient, LLMConfig


# 进度打印函数
def print_step(step_num: int, total_steps: int, message: str, indent: int = 0):
    """打印带步骤编号的进度信息"""
    prefix = "  " * indent
    print(f"[{step_num}/{total_steps}] {prefix}{message}")


def print_progress(message: str, indent: int = 1):
    """打印进度信息"""
    prefix = "  " * indent
    print(f"{prefix}→ {message}")


def print_success(message: str, indent: int = 1):
    """打印成功信息"""
    prefix = "  " * indent
    print(f"{prefix}✓ {message}")


def print_warning(message: str, indent: int = 1):
    """打印警告信息"""
    prefix = "  " * indent
    print(f"{prefix}⚠ {message}")


def print_error(message: str, indent: int = 1):
    """打印错误信息"""
    prefix = "  " * indent
    print(f"{prefix}✗ {message}")


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="死亡讨论沉默信号挖掘器 - 从死亡病例讨论记录中挖掘被系统性忽略的教训",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 基本分析（使用规则推理）
  python main.py --input data/sample_death_discussion.csv --output report.html

  # 使用LLM生成沉默原因
  python main.py --input data/sample_death_discussion.csv --knowledge data/sample_clinical_knowledge.csv --output report.html --use-llm

  # 输出JSON格式
  python main.py --input data/sample_death_discussion.csv --output report.json --format json

  # 指定报告内容限制
  python main.py --input data/sample_death_discussion.csv --output report.html --top-silence 30 --min-score 20
        """
    )

    # 必需参数
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="死亡讨论记录CSV文件路径（必需）"
    )

    # 可选参数
    parser.add_argument(
        "--knowledge", "-k",
        default=None,
        help="临床知识库CSV文件路径（可选，默认使用内置知识库）"
    )

    parser.add_argument(
        "--output", "-o",
        default="output/silence_report.html",
        help="输出文件路径（默认: output/silence_report.html）"
    )

    parser.add_argument(
        "--format", "-f",
        choices=["html", "json", "markdown", "all"],
        default="html",
        help="输出格式（默认: html）"
    )

    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="使用LLM生成沉默原因（需要设置OPENAI_API_KEY环境变量）"
    )

    parser.add_argument(
        "--top-silence",
        type=int,
        default=20,
        help="沉默风险因素显示数量（默认: 20）"
    )

    parser.add_argument(
        "--min-score",
        type=float,
        default=30.0,
        help="沉默分数阈值（默认: 30.0）"
    )

    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="跳过数据格式验证"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细输出"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅测试数据加载，不生成报告"
    )

    parser.add_argument(
        "--theme",
        choices=["light", "dark"],
        default="light",
        help="HTML报告主题（默认: light）"
    )

    return parser.parse_args()


def load_data(input_path: str, knowledge_path: Optional[str], skip_validation: bool, verbose: bool) -> tuple:
    """
    加载数据

    Returns:
        (discussions, knowledge_base, data_summary)
    """
    total_steps = 6

    # 步骤1: 加载死亡讨论记录
    print_step(1, total_steps, f"加载死亡讨论记录: {input_path}")
    try:
        discussions = load_death_discussions(input_path, skip_validation=skip_validation)
        print_success(f"加载了 {len(discussions)} 条讨论记录")

        if verbose:
            summary = get_data_summary(discussions)
            print_progress(f"时间范围: {summary['year_range']}", indent=2)
            print_progress(f"涉及科室: {', '.join(summary['departments'])}", indent=2)
            print_progress(f"平均文本长度: {summary['avg_text_length']} 字符", indent=2)
    except DataLoadError as e:
        print_error(f"加载失败: {e}")
        sys.exit(1)

    # 步骤2: 加载临床知识库
    print_step(2, total_steps, "初始化临床知识库")
    knowledge_base = ClinicalKnowledgeBase()

    if knowledge_path:
        print_progress(f"从文件加载知识库: {knowledge_path}")
        try:
            knowledge_list = load_clinical_knowledge(knowledge_path, skip_validation=skip_validation)
            for entry in knowledge_list:
                kb_entry = KnowledgeBaseEntry(
                    disease=entry.disease,
                    department=entry.department,
                    risk_factors=entry.expected_risks if entry.expected_risks else [],
                    source=entry.source,
                    category="临床指南"
                )
                knowledge_base.add_entry(kb_entry)
            print_success(f"从文件加载了 {len(knowledge_list)} 条知识库记录")
        except DataLoadError as e:
            print_warning(f"知识库文件加载失败，使用内置知识库: {e}")
    else:
        print_progress("使用内置临床知识库")

    stats = knowledge_base.get_statistics()
    print_success(f"知识库包含 {stats['total_entries']} 个病种，覆盖 {stats['total_departments']} 个科室")

    # 步骤3: 从讨论文本中提取风险因素
    print_step(3, total_steps, "从讨论文本中提取风险因素")
    print_progress("使用NLP提取提及的风险因素...")

    for discussion in discussions:
        extraction_result = extract_risk_factors(discussion.discussion_text)
        discussion.mentioned_risks = extraction_result.extracted_risks

    total_mentioned = sum(len(d.mentioned_risks) for d in discussions)
    unique_mentioned = len(set(risk for d in discussions for risk in d.mentioned_risks))
    print_success(f"提取了 {total_mentioned} 处风险提及（{unique_mentioned} 个唯一因素）")

    return discussions, knowledge_base


def analyze(discussions, knowledge_base, top_silence: int, min_score: float, verbose: bool) -> ReportGenerator:
    """执行分析"""
    total_steps = 6

    # 步骤4: 检测沉默模式
    print_step(4, total_steps, "检测沉默信号模式")

    detector_config = SilenceDetectionConfig(
        min_silence_years=2,
        silence_threshold=min_score
    )
    detector = SilenceDetector(discussions, knowledge_base, detector_config)

    summary = detector.get_overall_silence_summary()
    print_success(f"发现 {summary['total_silent_risks']} 个沉默的高危因素（沉默率: {summary['overall_silence_rate']}%）")
    print_progress(f"关键级: {summary['critical_silent_count']}, 重要级: {summary['high_silent_count']}, 中等级: {summary['moderate_silent_count']}")

    if verbose:
        print_progress("沉默风险因素 TOP 10:", indent=2)
        for i, risk in enumerate(summary['top_silent_risks'][:10], 1):
            print_progress(f"  {i}. {risk}", indent=3)

    # 步骤5: 生成沉默原因
    print_step(5, total_steps, "生成沉默原因分析")

    # 创建报告生成器
    report_config = ReportConfig(
        top_silence_count=top_silence,
        min_silence_score_threshold=min_score
    )
    generator = ReportGenerator(
        discussions=discussions,
        knowledge_base=knowledge_base,
        detector=detector,
        config=report_config
    )

    return generator


def save_report(generator: ReportGenerator, output_path: str, output_format: str,
                use_llm: bool, theme: str, verbose: bool) -> None:
    """保存报告"""
    total_steps = 6

    # 步骤6: 保存报告
    print_step(6, total_steps, f"保存报告: {output_path}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 确定输出格式
    formats_to_generate = [output_format] if output_format != "all" else ["html", "json", "markdown"]

    for fmt in formats_to_generate:
        if fmt == "html":
            output_file = output_path.with_suffix('.html')
            print_progress("生成HTML报告...")

            renderer = HTMLRenderer()
            html_content = renderer.render(
                discussions=generator.discussions,
                knowledge_base=generator.knowledge_base,
                output_path=output_file,
                use_llm_reason=use_llm,
                config=generator.config,
                theme=theme
            )
            print_success(f"HTML报告已保存: {output_file} ({len(html_content)} 字符)")

        elif fmt == "json":
            output_file = output_path.with_suffix('.json')
            print_progress("生成JSON报告...")

            json_data = generator.generate_json_report(use_llm_reason=use_llm)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            print_success(f"JSON报告已保存: {output_file}")

        elif fmt == "markdown":
            output_file = output_path.with_suffix('.md')
            print_progress("生成Markdown报告...")

            md_content = generator.generate_markdown_report(use_llm_reason=use_llm)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(md_content)
            print_success(f"Markdown报告已保存: {output_file} ({len(md_content)} 字符)")


def main():
    """主函数"""
    # 打印banner
    print("=" * 60)
    print("死亡讨论沉默信号挖掘器")
    print("Death Discussion Silent Signal Miner")
    print("=" * 60)
    print()

    # 解析参数
    args = parse_args()

    # 检查输入文件
    if not Path(args.input).exists():
        print_error(f"输入文件不存在: {args.input}")
        sys.exit(1)

    # 检查知识库文件（如果指定了）
    if args.knowledge and not Path(args.knowledge).exists():
        print_warning(f"知识库文件不存在: {args.knowledge}，将使用内置知识库")

    # 显示配置
    print(f"输入文件: {args.input}")
    print(f"输出文件: {args.output}")
    print(f"输出格式: {args.format}")
    print(f"使用LLM: {'是' if args.use_llm else '否'}")
    print()

    try:
        # 加载数据
        discussions, knowledge_base = load_data(
            args.input,
            args.knowledge,
            args.skip_validation,
            args.verbose
        )

        # dry-run模式
        if args.dry_run:
            print()
            print_success("Dry-run模式完成，未生成报告")
            return

        # 分析
        generator = analyze(
            discussions,
            knowledge_base,
            args.top_silence,
            args.min_score,
            args.verbose
        )

        # 保存报告
        save_report(
            generator,
            args.output,
            args.format,
            args.use_llm,
            args.theme,
            args.verbose
        )

        print()
        print("=" * 60)
        print_success("分析完成！")
        print("=" * 60)

    except KeyboardInterrupt:
        print()
        print_warning("用户中断操作")
        sys.exit(130)
    except DataLoadError as e:
        print()
        print_error(f"数据加载错误: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    except NLPProcessError as e:
        print()
        print_error(f"NLP处理错误: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    except ReportGenerationError as e:
        print()
        print_error(f"报告生成错误: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print()
        print_error(f"发生错误: {type(e).__name__}: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()