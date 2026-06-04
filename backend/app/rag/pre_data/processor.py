"""旅游攻略数据处理器

负责完整的索引构建流程：
1. 加载 PDF 文档
2. 文本分块
3. 存入 Chroma 向量数据库
4. 构建 BM25 索引（保存到本地供检索器加载）

使用方式：
    processor = TravelGuideProcessor()
    processor.build_index()  # 一次性构建索引
"""

import json
import pickle
from pathlib import Path
from typing import List, Optional

from langchain_core.documents import Document

from ..base.document_loader import TravelGuideLoader
from ..base.embedding import get_embedding_model
from ..pre_data.chunker import TravelGuideChunker


class TravelGuideProcessor:
    """旅游攻略数据处理器"""

    # 持久化目录（相对于项目根目录）
    DEFAULT_PERSIST_DIR = "chroma_db"
    BM25_INDEX_FILE = "bm25_index.pkl"
    BM25_DOCS_FILE = "bm25_docs.pkl"

    def __init__(
        self,
        pdf_data_dir: Optional[str] = None,
        persist_dir: Optional[str] = None,
    ):
        """
        初始化处理器

        Args:
            pdf_data_dir: PDF 数据目录
            persist_dir: Chroma 持久化目录
        """
        self.loader = TravelGuideLoader(pdf_data_dir)
        self.chunker = TravelGuideChunker()  # 使用默认参数：chunk_size=1024, overlap=150
        self.embedding = get_embedding_model()

        if persist_dir is None:
            current_file = Path(__file__).resolve()
            # app/rag/pre_data/ -> app/rag/ -> app/ -> backend/ -> project_root/
            project_dir = current_file.parent.parent.parent.parent.parent
            self.persist_dir = project_dir / self.DEFAULT_PERSIST_DIR
        else:
            self.persist_dir = Path(persist_dir)

        # BM25 索引文件路径
        self.bm25_index_path = self.persist_dir / self.BM25_INDEX_FILE
        self.bm25_docs_path = self.persist_dir / self.BM25_DOCS_FILE

        self._chroma_client = None
        self._collection = None

    def _init_chroma(self):
        """初始化 Chroma 客户端"""
        import chromadb

        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self._chroma_client = chromadb.PersistentClient(
            path=str(self.persist_dir)
        )

        self._collection = self._chroma_client.get_or_create_collection(
            name="travel_guides",
            metadata={"hnsw:space": "cosine"},
        )

    def _build_bm25(self, chunks: List[Document]):
        """构建 BM25 索引

        Args:
            chunks: 分块后的文档列表
        """
        try:
            from rank_bm25 import BM25Okapi
        except ImportError:
            print("[警告] rank_bm25 未安装，跳过 BM25 索引构建")
            print("  请运行: pip install rank-bm25")
            return None

        print("[BM25] 构建索引...")

        # 中文分词：简单按字符 + 停用词过滤
        # 对于中文，BM25 通常直接用字符作为 token 即可
        tokenized_docs = []
        for chunk in chunks:
            # 简单的中文分词：按字符 + 保留中文字符
            text = chunk.page_content
            tokens = [c for c in text if self._is_meaningful_char(c)]
            tokenized_docs.append(tokens)

        bm25 = BM25Okapi(tokenized_docs)

        # 保存索引和文档
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        with open(self.bm25_index_path, "wb") as f:
            pickle.dump(bm25, f)
        with open(self.bm25_docs_path, "wb") as f:
            pickle.dump(chunks, f)

        print(f"[BM25] 索引已保存到 {self.persist_dir}")
        return bm25

    @staticmethod
    def _is_meaningful_char(c: str) -> bool:
        """判断字符是否有意义（用于 BM25 分词）"""
        # 保留中文字符
        if "一" <= c <= "鿿":
            return True
        # 保留英文字母和数字
        if c.isalnum():
            return True
        return False

    def build_index(self, max_files: Optional[int] = None, force_rebuild: bool = False):
        """构建完整的索引

        流程：加载PDF → 分块 → 存入Chroma → 构建BM25

        Args:
            max_files: 最大处理文件数（用于测试）
            force_rebuild: 是否强制重建索引
        """
        # 检查是否已存在
        if not force_rebuild and self._index_exists():
            print("[索引] 已存在，跳过构建（使用 force_rebuild=True 强制重建）")
            return

        # 1. 加载文档
        print("=" * 50)
        print("[索引构建] 开始加载旅游攻略 PDF...")
        print("=" * 50)
        documents = self.loader.load_all(max_files=max_files)
        if not documents:
            print("[警告] 没有加载到任何文档，请检查 pdf_data 目录")
            return

        # 2. 分块
        chunks = self.chunker.split(documents)
        if not chunks:
            print("[警告] 分块后无内容")
            return

        # 3. 存入 Chroma
        print("\n[Chroma] 构建向量索引...")
        self._init_chroma()

        # 清空旧数据
        existing_ids = self._collection.get()["ids"]
        if existing_ids:
            self._collection.delete(ids=existing_ids)
            print(f"[Chroma] 已清空旧数据: {len(existing_ids)} 条")

        # 分批存入（避免一次性请求过大）
        batch_size = 100
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            ids = [f"chunk_{j}" for j in range(i, i + len(batch))]
            texts = [c.page_content for c in batch]
            metadatas = [c.metadata for c in batch]

            self._collection.add(
                ids=ids,
                documents=texts,
                metadatas=metadatas,
            )
            print(f"[Chroma] 已存入 {i + len(batch)}/{len(chunks)} 条")

        print(f"[Chroma] 完成！共 {len(chunks)} 个 chunk")

        # 4. 构建 BM25
        print()
        self._build_bm25(chunks)

        print("\n" + "=" * 50)
        print("[索引构建] 全部完成！")
        print("=" * 50)

    def _index_exists(self) -> bool:
        """检查索引是否已存在"""
        chroma_dir = self.persist_dir / "chroma.sqlite3"
        return chroma_dir.exists() and self.bm25_index_path.exists()

    def get_stats(self) -> dict:
        """获取索引统计信息"""
        stats = {
            "chroma_exists": False,
            "bm25_exists": False,
            "total_chunks": 0,
            "persist_dir": str(self.persist_dir),
        }

        # Chroma 统计
        chroma_db = self.persist_dir / "chroma.sqlite3"
        if chroma_db.exists():
            stats["chroma_exists"] = True
            try:
                import chromadb
                client = chromadb.PersistentClient(path=str(self.persist_dir))
                collection = client.get_collection("travel_guides")
                stats["total_chunks"] = collection.count()
            except Exception:
                pass

        # BM25 统计
        if self.bm25_index_path.exists():
            stats["bm25_exists"] = True

        return stats
