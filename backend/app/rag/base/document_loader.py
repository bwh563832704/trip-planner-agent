"""PDF 旅游攻略文档加载器

负责：
1. 遍历 pdf_data 目录加载所有 PDF 文件
2. 从文件名和路径提取元数据（城市名、地区）
3. 返回 LangChain Document 列表
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from langchain_core.documents import Document


# PDF 解析库（优先用 PyMuPDF， fallback 到 pypdf）
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False


class TravelGuideLoader:
    """旅游攻略 PDF 加载器"""

    def __init__(self, pdf_data_dir: Optional[str] = None):
        """
        初始化加载器

        Args:
            pdf_data_dir: PDF 数据目录，默认使用项目根目录下的 pdf_data
        """
        if pdf_data_dir is None:
            # 从当前文件位置回溯找到 pdf_data
            current_file = Path(__file__).resolve()
            # app/rag/base/ -> app/ -> backend/ -> pdf_data
            self.pdf_data_dir = current_file.parent.parent.parent.parent / "pdf_data"
        else:
            self.pdf_data_dir = Path(pdf_data_dir)

    def _extract_city_from_filename(self, filename: str) -> str:
        """从文件名提取城市名

        示例：
            "我是驴友-哈尔滨旅游攻略.pdf" -> "哈尔滨"
            "我是驴友-丽江攻略.pdf" -> "丽江"
            "2025中国自助游.pdf" -> "全国"
        """
        # 去掉扩展名
        name = filename.replace(".pdf", "")

        # 匹配 "我是驴友-XXX攻略" 模式
        match = re.search(r"我是驴友-(.+?)(?:旅游)?(?:攻略)?$", name)
        if match:
            city = match.group(1).strip()
            # 清理常见后缀
            city = city.replace("旅游", "").replace("攻略", "").strip()
            return city

        # 特殊文件
        if "中国自助游" in name or "全国" in name:
            return "全国"

        # 兜底：提取中文字符作为城市名
        chinese_chars = re.findall(r"[一-鿿]+", name)
        if chinese_chars:
            # 排除常见无关词汇
            exclude_words = {"我是", "驴友", "旅游", "攻略", "封面"}
            for chars in chinese_chars:
                if chars not in exclude_words and len(chars) >= 2:
                    return chars

        return "未知"

    def _extract_region_from_path(self, file_path: Path) -> str:
        """从文件路径提取地区名

        示例：
            ".../国内旅游攻略pdf/东北地区/..." -> "东北"
            ".../国内旅游攻略pdf/云南地区/..." -> "云南"
        """
        parts = file_path.parts
        for part in parts:
            if "地区" in part:
                return part.replace("地区", "").strip()
            if part == "港澳台":
                return "港澳台"
        return "全国"

    def _parse_pdf_with_pymupdf(self, file_path: Path) -> str:
        """使用 PyMuPDF 解析 PDF"""
        text_parts = []
        try:
            with fitz.open(str(file_path)) as doc:
                for page in doc:
                    text = page.get_text()
                    if text.strip():
                        text_parts.append(text)
        except Exception as e:
            print(f"[警告] PyMuPDF 解析失败 {file_path}: {e}")
            return ""
        return "\n\n".join(text_parts)

    def _parse_pdf_fallback(self, file_path: Path) -> str:
        """使用 pypdf 作为 fallback"""
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n\n".join(text_parts)
        except Exception as e:
            print(f"[警告] pypdf 解析失败 {file_path}: {e}")
            return ""

    def _parse_pdf(self, file_path: Path) -> str:
        """解析 PDF 文件，优先使用 PyMuPDF"""
        if HAS_PYMUPDF:
            text = self._parse_pdf_with_pymupdf(file_path)
            if text.strip():
                return text
        # fallback
        return self._parse_pdf_fallback(file_path)

    def _clean_text(self, text: str) -> str:
        """清理 PDF 提取的文本"""
        # 去除多余空白行
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        text = "\n".join(lines)

        # 去除重复空格
        text = re.sub(r" +", " ", text)

        # 去除页码类内容（如 "- 1 -"、"第 1 页"）
        text = re.sub(r"-?\s*\d+\s*-?", "", text)

        return text.strip()

    def load_single(self, file_path: Path) -> Optional[Document]:
        """加载单个 PDF 文件

        Args:
            file_path: PDF 文件路径

        Returns:
            Document 对象，解析失败返回 None
        """
        print(f"[加载] {file_path.name}")

        raw_text = self._parse_pdf(file_path)
        if not raw_text.strip():
            print(f"[跳过] {file_path.name} - 无内容")
            return None

        text = self._clean_text(raw_text)

        # 提取元数据
        city = self._extract_city_from_filename(file_path.name)
        region = self._extract_region_from_path(file_path)

        # 构建元数据
        metadata = {
            "source": str(file_path),
            "filename": file_path.name,
            "city": city,
            "region": region,
            "file_size": file_path.stat().st_size,
        }

        return Document(page_content=text, metadata=metadata)

    def load_all(self, max_files: Optional[int] = None) -> List[Document]:
        """加载所有 PDF 文件

        Args:
            max_files: 最大加载文件数（用于测试）

        Returns:
            Document 列表
        """
        pdf_files = list(self.pdf_data_dir.rglob("*.pdf"))
        print(f"[发现] {len(pdf_files)} 个 PDF 文件")

        if max_files:
            pdf_files = pdf_files[:max_files]
            print(f"[限制] 仅加载前 {max_files} 个文件")

        documents = []
        for file_path in pdf_files:
            doc = self.load_single(file_path)
            if doc:
                documents.append(doc)

        print(f"[完成] 成功加载 {len(documents)} 个文档")
        return documents

    def load_by_city(self, city: str) -> List[Document]:
        """按城市加载相关攻略

        Args:
            city: 城市名，如 "北京"

        Returns:
            该城市的 Document 列表
        """
        all_docs = self.load_all()
        return [doc for doc in all_docs if doc.metadata.get("city") == city]
