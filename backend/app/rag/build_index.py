"""RAG 索引构建脚本

用法：
    cd backend
    python build_index.py           # 构建索引（如果不存在）
    python build_index.py --force   # 强制重建索引
    python build_index.py --stats   # 查看索引统计

"""

import sys
from pathlib import Path

# 确保能正确导入 app 模块
script_dir = Path(__file__).parent.resolve()
sys.path.insert(0, str(script_dir))

from app.rag.pre_data.processor import TravelGuideProcessor


def main():
    import argparse

    parser = argparse.ArgumentParser(description="构建旅游攻略 RAG 索引")
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="强制重建索引（删除旧索引）",
    )
    parser.add_argument(
        "--stats", "-s",
        action="store_true",
        help="查看索引统计信息",
    )
    parser.add_argument(
        "--max-files", "-n",
        type=int,
        default=None,
        help="最多处理 N 个文件（用于测试）",
    )
    args = parser.parse_args()

    processor = TravelGuideProcessor()

    # 查看统计
    if args.stats:
        print("=" * 50)
        print("索引统计信息")
        print("=" * 50)
        stats = processor.get_stats()
        for key, value in stats.items():
            print(f"  {key}: {value}")
        return

    # 构建索引
    print("=" * 50)
    print("开始构建 RAG 索引")
    print("=" * 50)
    processor.build_index(
        max_files=args.max_files,
        force_rebuild=args.force,
    )
    print("\n完成！")


if __name__ == "__main__":
    main()
