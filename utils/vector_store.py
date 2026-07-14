#!/usr/bin/env python3
"""
基于TF-IDF向量的本地知识库检索系统
实现RAG架构的第一层：向量检索层
"""
import os
import math
import re
from collections import defaultdict
from typing import List, Dict


class VectorStore:
    """
    向量检索器
    使用TF-IDF算法将文档转换为向量，通过余弦相似度进行匹配
    """
    
    def __init__(self):
        # 文档存储
        self.documents = []      # 存储文档内容
        self.metadata = []       # 存储来源信息
        
        # 词汇表和统计信息
        self.vocab = set()           # 词汇表
        self.doc_freq = defaultdict(int)  # 文档频率
        self.tf_cache = []           # 每个文档的词频
        
        # 词汇索引
        self.vocab_list = []         # 词汇列表
        self.vocab_index = {}        # 词汇到索引的映射
    
    def _tokenize(self, text):
        """中文分词（基于jieba）"""
        import jieba
        text = text.lower()
        # 去除标点符号
        text = re.sub(r'[^\w\s]', ' ', text)
        # 使用jieba分词
        words = list(jieba.cut(text))
        # 过滤空格和单字符
        words = [w for w in words if len(w) > 1 and w.strip()]
        return words
    
    def add_documents(self, documents: List[Dict[str, str]]):
        """
        添加文档到向量库
        
        Args:
            documents: 文档列表，每个文档包含 'content' 和 'source' 字段
        """
        if not documents:
            return
        
        for doc in documents:
            content = doc['content']
            source = doc.get('source', '')
            
            # 分词
            words = self._tokenize(content)
            unique_words = set(words)
            
            # 更新词汇表和文档频率
            for word in unique_words:
                self.doc_freq[word] += 1
            
            # 计算词频
            tf = defaultdict(int)
            for word in words:
                tf[word] += 1
            
            # 存储
            self.tf_cache.append(tf)
            self.documents.append(content)
            self.metadata.append(source)
            self.vocab.update(unique_words)
        
        # 重建词汇表索引
        self._build_vocab_index()
    
    def _build_vocab_index(self):
        """构建词汇到索引的映射"""
        self.vocab_list = list(self.vocab)
        self.vocab_index = {word: idx for idx, word in enumerate(self.vocab_list)}
    
    def _compute_tfidf_vector(self, tf):
        """计算单个文档的TF-IDF向量"""
        vector = [0.0] * len(self.vocab_list)
        doc_len = sum(tf.values())
        
        for word, freq in tf.items():
            if word in self.vocab_index:
                idx = self.vocab_index[word]
                # TF: 词频归一化
                tf_val = freq / doc_len if doc_len > 0 else 0
                # IDF: 逆文档频率
                df = self.doc_freq.get(word, 0)
                idf = math.log(len(self.documents) / (df + 1)) + 1
                # TF-IDF
                vector[idx] = tf_val * idf
        
        # 向量归一化
        norm = math.sqrt(sum(v * v for v in vector))
        if norm > 0:
            vector = [v / norm for v in vector]
        
        return vector
    
    def _compute_query_vector(self, query):
        """计算查询的TF-IDF向量"""
        words = self._tokenize(query)
        tf = defaultdict(int)
        for word in words:
            tf[word] += 1
        
        return self._compute_tfidf_vector(tf)
    
    def _cosine_similarity(self, v1, v2):
        """计算余弦相似度"""
        dot_product = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    def search(self, query: str, top_k: int = 3) -> List[Dict[str, any]]:
        """
        检索与查询最相关的文档
        
        Args:
            query: 用户查询
            top_k: 返回前k个结果
        
        Returns:
            匹配的文档列表，包含 content, source, score
        """
        if not query.strip() or not self.documents:
            return []
        
        # 计算查询向量
        query_vector = self._compute_query_vector(query)
        
        # 计算与所有文档的相似度
        scores = []
        for doc_id, tf in enumerate(self.tf_cache):
            doc_vector = self._compute_tfidf_vector(tf)
            score = self._cosine_similarity(query_vector, doc_vector)
            if score > 0.01:  # 降低阈值以返回更多结果
                scores.append((doc_id, score))
        
        # 按分数降序排序
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # 返回前top_k个结果
        matched_docs = []
        for doc_id, score in scores[:top_k]:
            matched_docs.append({
                'content': self.documents[doc_id],
                'source': self.metadata[doc_id],
                'score': score,
                'doc_id': doc_id
            })
        
        return matched_docs
    
    def get_document_count(self) -> int:
        """获取文档数量"""
        return len(self.documents)
    
    def get_vocab_size(self) -> int:
        """获取词汇表大小"""
        return len(self.vocab)
    
    def clear(self):
        """清空所有数据"""
        self.documents = []
        self.metadata = []
        self.vocab = set()
        self.doc_freq = defaultdict(int)
        self.tf_cache = []


def load_documents_to_vector_store(docs_dir: str) -> VectorStore:
    """
    从目录加载文档到向量库
    
    Args:
        docs_dir: 文档目录路径
    
    Returns:
        VectorStore实例
    """
    vector_store = VectorStore()
    
    # 清空旧数据
    vector_store.clear()
    
    documents = []
    
    # 遍历目录下的所有txt文件
    for filename in os.listdir(docs_dir):
        if filename.endswith('.txt'):
            filepath = os.path.join(docs_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                    documents.append({
                        'content': content,
                        'source': filename
                    })
            except Exception as e:
                print(f"加载文档失败 {filename}: {e}")
    
    if documents:
        vector_store.add_documents(documents)
        print(f"成功加载 {len(documents)} 个文档到向量库")
        print(f"词汇表大小: {len(vector_store.vocab)}")
    
    return vector_store


# 全局向量存储实例
_vector_store = None


def get_vector_store() -> VectorStore:
    """获取全局向量存储实例（单例模式）"""
    global _vector_store
    if _vector_store is None:
        # 获取docs目录的绝对路径
        docs_dir = os.path.join(os.path.dirname(__file__), '..', 'docs')
        docs_dir = os.path.abspath(docs_dir)
        
        if os.path.exists(docs_dir):
            _vector_store = load_documents_to_vector_store(docs_dir)
        else:
            _vector_store = VectorStore()
            print(f"警告: 文档目录不存在: {docs_dir}")
    
    return _vector_store


if __name__ == "__main__":
    # 测试向量检索系统
    print("=" * 50)
    print("    向量检索系统测试")
    print("=" * 50)
    
    # 加载文档
    docs_dir = os.path.join(os.path.dirname(__file__), '..', 'docs')
    store = load_documents_to_vector_store(docs_dir)
    
    # 测试查询
    test_queries = [
        "如何申请提现",
        "水煮鱼是什么",
        "商品审核需要多久"
    ]
    
    print("\n" + "=" * 50)
    print("    检索结果")
    print("=" * 50)
    
    for query in test_queries:
        print(f"\n【查询】{query}")
        results = store.search(query, top_k=2)
        
        if not results:
            print("  无匹配结果")
            continue
        
        for i, result in enumerate(results, 1):
            print(f"  结果 {i}:")
            print(f"    相似度: {result['score']:.4f}")
            print(f"    来源: {result['source']}")
            # 显示文档片段
            snippet = result['content'][:80] + "..." if len(result['content']) > 80 else result['content']
            print(f"    内容: {snippet}")
