#!/usr/bin/env python3
"""
文档检索工具 - 使用TF-IDF实现简单的向量检索
"""
import os
import re
import math
from collections import defaultdict

class TFIDFSearcher:
    def __init__(self):
        self.documents = []  # 存储所有文档
        self.vocab = set()   # 词汇表
        self.doc_freq = defaultdict(int)  # 文档频率
        self.tf_cache = []   # TF缓存
    
    def add_document(self, content, source=""):
        """添加文档"""
        doc_id = len(self.documents)
        self.documents.append({
            "content": content,
            "source": source,
            "doc_id": doc_id
        })
        # 更新文档频率
        words = self._tokenize(content)
        unique_words = set(words)
        for word in unique_words:
            self.doc_freq[word] += 1
        # 计算TF
        tf = defaultdict(int)
        for word in words:
            tf[word] += 1
        self.tf_cache.append(tf)
        # 更新词汇表
        self.vocab.update(unique_words)
    
    def _tokenize(self, text):
        """简单分词：中文按字，英文按词"""
        text = text.lower()
        # 去除标点符号
        text = re.sub(r'[^\w\s]', '', text)
        words = []
        for char in text:
            if char.isalpha() or char.isdigit():
                words.append(char)
        return words
    
    def _compute_tfidf(self, doc_id, query_words):
        """计算文档与查询的TF-IDF相似度"""
        tf = self.tf_cache[doc_id]
        score = 0.0
        doc_len = sum(tf.values())
        
        for word in query_words:
            if word not in tf:
                continue
            # TF: 词频
            tf_val = tf[word] / doc_len if doc_len > 0 else 0
            # IDF: 逆文档频率
            df = self.doc_freq.get(word, 0)
            idf = math.log(len(self.documents) / (df + 1)) + 1
            # TF-IDF
            score += tf_val * idf
        
        return score
    
    def search(self, query, top_k=3):
        """搜索与查询最相关的文档"""
        query_words = self._tokenize(query)
        if not query_words:
            return []
        
        scores = []
        for doc_id, doc in enumerate(self.documents):
            score = self._compute_tfidf(doc_id, query_words)
            if score > 0:
                scores.append((doc_id, score))
        
        # 按分数排序
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # 返回前top_k个结果
        results = []
        for doc_id, score in scores[:top_k]:
            doc = self.documents[doc_id]
            results.append({
                "content": doc["content"],
                "source": doc["source"],
                "score": round(score, 4),
                "doc_id": doc_id
            })
        
        return results


def load_documents_from_dir(dir_path):
    """从目录加载所有文档"""
    searcher = TFIDFSearcher()
    
    for filename in os.listdir(dir_path):
        if filename.endswith('.txt'):
            filepath = os.path.join(dir_path, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                    searcher.add_document(content, source=filename)
            except Exception as e:
                print(f"加载文档失败 {filename}: {e}")
    
    return searcher


# 全局检索器实例
_searcher = None

def get_searcher():
    """获取全局检索器实例"""
    global _searcher
    if _searcher is None:
        # 获取当前文件的绝对路径
        current_dir = os.path.dirname(os.path.abspath(__file__))
        docs_dir = os.path.join(current_dir, '..', 'docs')
        docs_dir = os.path.abspath(docs_dir)
        if os.path.exists(docs_dir):
            _searcher = load_documents_from_dir(docs_dir)
        else:
            _searcher = TFIDFSearcher()
    return _searcher


if __name__ == "__main__":
    # 测试
    searcher = get_searcher()
    print(f"加载了 {len(searcher.documents)} 个文档")
    
    # 测试查询
    queries = [
        "如何申请提现",
        "水煮鱼是什么",
        "商品审核需要多久",
        "配送范围是多少"
    ]
    
    for query in queries:
        print(f"\n查询: {query}")
        results = searcher.search(query, top_k=2)
        for i, result in enumerate(results):
            print(f"  结果 {i+1} (分数: {result['score']}):")
            # 显示前100个字符
            snippet = result['content'][:100] + "..." if len(result['content']) > 100 else result['content']
            print(f"    {snippet}")
            print(f"    来源: {result['source']}")
