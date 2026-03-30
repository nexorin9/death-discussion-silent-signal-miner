"""
死亡讨论沉默信号挖掘器 - CLI包装器

提供便捷的命令行接口，支持子命令。
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from logger import setup_logging as _setup_logging, get_logger


def setup_logging(verbose: bool, quiet: bool = False, create_file_handler: bool = False):
    """设置日志级别（兼容旧接口）"""
    if quiet:
        level = "ERROR"
    elif verbose:
        level = "DEBUG"
    else:
        level = "INFO"
    return _setup_logging(level=level, create_file_handler=create_file_handler)


def cmd_analyze(args):
    """分析子命令"""
    from main import (
        load_data, analyze, save_report,
        print_success, print_error, print_warning
    )
    import json

    logger = get_logger()
    logger.debug("开始分析命令")

    # 检查输入文件
    if not Path(args.input).exists():
        print_error(f"输入文件不存在: {args.input}")
        return 1

    # 检查知识库文件
    if args.knowledge and not Path(args.knowledge).exists():
        print_warning(f"知识库文件不存在: {args.knowledge}，将使用内置知识库")
        args.knowledge = None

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
            print_success("Dry-run模式完成，未生成报告")
            return 0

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

        print_success("分析完成！")
        return 0

    except KeyboardInterrupt:
        print_warning("用户中断操作")
        return 130
    except Exception as e:
        print_error(f"发生错误: {type(e).__name__}: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def cmd_serve(args):
    """serve子命令 - 启动本地HTTP服务器"""
    import http.server
    import socketserver
    import webbrowser
    import threading

    logger = get_logger()

    # 确定端口
    port = args.port
    directory = str(Path(args.directory).resolve()) if args.directory else str(Path.cwd())

    # 切换到目录
    original_cwd = os.getcwd()
    try:
        if args.directory:
            os.chdir(args.directory)
    except Exception as e:
        print(f"无法切换到目录: {args.directory}", file=sys.stderr)
        return 1

    # 禁用目录列出（安全）
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=directory, **kwargs)

        def do_GET(self):
            # 处理默认路径
            if self.path == '/':
                self.path = '/index.html' if Path(directory, 'index.html').exists() else '/output/silence_report.html'
            return super().do_GET()

        def log_message(self, format, *args):
            if not args[0].startswith('GET /favicon'):
                logger.info(f"{self.client_address[0]} - {format % args}")

    try:
        with socketserver.TCPServer(("", port), QuietHandler) as httpd:
            url = f"http://localhost:{port}"
            print(f"服务器已启动: {url}")
            print(f"目录: {directory}")
            print(f"按 Ctrl+C 停止服务器")

            # 自动打开浏览器
            if args.open:
                threading.Timer(1.0, lambda: webbrowser.open(url)).start()

            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        return 0
    except Exception as e:
        print(f"服务器错误: {e}", file=sys.stderr)
        return 1
    finally:
        os.chdir(original_cwd)


def cmd_init_knowledge(args):
    """init-knowledge子命令 - 初始化或导出知识库"""
    from knowledge_base import ClinicalKnowledgeBase

    logger = get_logger()

    kb = ClinicalKnowledgeBase()

    if args.export:
        # 导出知识库到JSON
        output_path = Path(args.export)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        json_data = kb.to_json()
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(json_data)

        print_success(f"知识库已导出: {output_path}")
        logger.info(f"导出条目数: {kb.get_statistics()['total_entries']}")
        return 0

    elif args.list:
        # 列出知识库内容
        stats = kb.get_statistics()
        print(f"知识库统计:")
        print(f"  - 总条目数: {stats['total_entries']}")
        print(f"  - 病种数: {stats['total_diseases']}")
        print(f"  - 科室数: {stats['total_departments']}")
        print(f"  - 高危因素数: {stats.get('total_unique_risks', 0)}")
        print()

        if args.verbose:
            print("按科室分组:")
            for dept in sorted(stats.get('departments', [])):
                dept_risks = kb.get_all_risks_for_department(dept)
                print(f"  [{dept}] ({len(dept_risks)} 风险因素)")
                for risk in sorted(dept_risks)[:5]:
                    print(f"    - {risk}")
                if len(dept_risks) > 5:
                    print(f"    ... 还有 {len(dept_risks) - 5} 个")
        return 0

    else:
        # 初始化默认知识库
        stats = kb.get_statistics()
        print_success("知识库初始化完成")
        print(f"  - 总条目数: {stats['total_entries']}")
        print(f"  - 病种数: {stats['total_diseases']}")
        print(f"  - 科室数: {stats['total_departments']}")
        print(f"  - 高危因素数: {stats.get('total_unique_risks', 0)}")
        return 0


def create_parser():
    """创建参数解析器"""
    parser = argparse.ArgumentParser(
        description="死亡讨论沉默信号挖掘器 - CLI工具",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # 全局选项
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细输出"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="静默模式，只显示错误"
    )
    parser.add_argument(
        "--log-file",
        default=None,
        help="日志文件路径（可选，默认不输出到文件）"
    )

    # 子命令
    subparsers = parser.add_subparsers(dest="command", help="可用子命令")

    # analyze子命令
    parser_analyze = subparsers.add_parser(
        "analyze",
        help="分析死亡讨论数据",
        description="从死亡讨论记录中挖掘沉默的教训"
    )
    parser_analyze.add_argument(
        "--input", "-i",
        required=True,
        help="死亡讨论记录CSV文件路径（必需）"
    )
    parser_analyze.add_argument(
        "--knowledge", "-k",
        default=None,
        help="临床知识库CSV文件路径（可选）"
    )
    parser_analyze.add_argument(
        "--output", "-o",
        default="output/silence_report.html",
        help="输出文件路径（默认: output/silence_report.html）"
    )
    parser_analyze.add_argument(
        "--format", "-f",
        choices=["html", "json", "markdown", "all"],
        default="html",
        help="输出格式（默认: html）"
    )
    parser_analyze.add_argument(
        "--use-llm",
        action="store_true",
        help="使用LLM生成沉默原因"
    )
    parser_analyze.add_argument(
        "--top-silence",
        type=int,
        default=20,
        help="沉默风险因素显示数量（默认: 20）"
    )
    parser_analyze.add_argument(
        "--min-score",
        type=float,
        default=30.0,
        help="沉默分数阈值（默认: 30.0）"
    )
    parser_analyze.add_argument(
        "--skip-validation",
        action="store_true",
        help="跳过数据格式验证"
    )
    parser_analyze.add_argument(
        "--dry-run",
        action="store_true",
        help="仅测试数据加载，不生成报告"
    )
    parser_analyze.add_argument(
        "--theme",
        choices=["light", "dark"],
        default="light",
        help="HTML报告主题（默认: light）"
    )

    # serve子命令
    parser_serve = subparsers.add_parser(
        "serve",
        help="启动本地HTTP服务器",
        description="启动本地HTTP服务器用于查看HTML报告"
    )
    parser_serve.add_argument(
        "--port", "-p",
        type=int,
        default=8080,
        help="端口号（默认: 8080）"
    )
    parser_serve.add_argument(
        "--directory", "-d",
        default=None,
        help="服务目录（默认: 当前目录）"
    )
    parser_serve.add_argument(
        "--open", "-o",
        action="store_true",
        help="自动打开浏览器"
    )

    # init-knowledge子命令
    parser_knowledge = subparsers.add_parser(
        "init-knowledge",
        help="知识库管理",
        description="初始化或导出临床知识库"
    )
    parser_knowledge.add_argument(
        "--export", "-e",
        default=None,
        metavar="PATH",
        help="导出知识库到JSON文件"
    )
    parser_knowledge.add_argument(
        "--list", "-l",
        action="store_true",
        help="列出知识库内容"
    )

    return parser


def main():
    """主入口"""
    parser = create_parser()
    args = parser.parse_args()

    # 如果没有子命令，显示帮助
    if not args.command:
        parser.print_help()
        return 0

    # 设置日志（需要提前设置，因为某些子命令不需要verbose参数）
    from logger import setup_logging as _setup_logging_impl
    if args.quiet:
        level = "ERROR"
    elif args.verbose:
        level = "DEBUG"
    else:
        level = "INFO"
    _setup_logging_impl(level=level, log_file=args.log_file)

    # 根据子命令分发
    if args.command == "analyze":
        return cmd_analyze(args)
    elif args.command == "serve":
        return cmd_serve(args)
    elif args.command == "init-knowledge":
        return cmd_init_knowledge(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main() or 0)