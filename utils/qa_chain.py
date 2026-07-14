#!/usr/bin/env python3
"""
基于文档的问答系统
结合TF-IDF检索和LLM生成回答
"""
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from utils.document_search import get_searcher
from typing import List, Dict

# 导入DeepSeek API调用
from routes.ai import call_deepseek as call_deepseek_api


class DocumentQA:
    """文档问答系统"""
    
    def __init__(self):
        self.searcher = get_searcher()
        
        # 定义提示词模板
        self.prompt_template = """
根据以下文档内容回答用户的问题：

{context}

请基于以上文档内容回答以下问题：
{question}

要求：
1. 回答必须基于提供的文档内容
2. 如果文档中没有相关信息，请说"暂无相关信息"
3. 语言简洁明了，使用中文回答
4. 直接给出答案，不要解释思考过程
"""
    
    def _retrieve_documents(self, query: str, top_k: int = 3) -> str:
        """检索相关文档并拼接上下文"""
        results = self.searcher.search(query, top_k=top_k)
        
        if not results:
            return ""
        
        # 拼接多个文档作为上下文
        context_parts = []
        for i, result in enumerate(results):
            context_parts.append(f"【文档{i+1}】\n{result['content']}")
        
        return "\n\n".join(context_parts)
    
    def answer(self, question: str) -> Dict[str, any]:
        """回答用户问题"""
        # 1. 检索相关文档
        context = self._retrieve_documents(question)
        
        if not context:
            return {
                "success": True,
                "answer": "暂无相关信息",
                "sources": [],
                "has_context": False
            }
        
        # 2. 构建提示词
        prompt = self.prompt_template.format(
            context=context,
            question=question
        )
        
        # 3. 调用LLM生成回答
        try:
            messages = [
                {"role": "system", "content": "你是一个专业的客服助手，根据提供的文档内容回答问题。"},
                {"role": "user", "content": prompt}
            ]
            answer = call_deepseek_api(messages)
            answer = answer.strip()
            
            # 4. 获取来源信息
            results = self.searcher.search(question, top_k=3)
            sources = [{"source": r["source"], "score": r["score"]} for r in results]
            
            return {
                "success": True,
                "answer": answer,
                "sources": sources,
                "has_context": True,
                "context_length": len(context)
            }
        except Exception as e:
            return {
                "success": False,
                "answer": f"回答生成失败: {str(e)}",
                "sources": [],
                "has_context": False
            }


# 全局QA实例
_qa_system = None

def get_qa_system():
    """获取全局QA系统实例"""
    global _qa_system
    if _qa_system is None:
        _qa_system = DocumentQA()
    return _qa_system


if __name__ == "__main__":
    # 测试
    qa = get_qa_system()
    
    test_questions = [
        "如何申请提现？",
        "水煮鱼是什么？",
        "商品审核需要多久？",
        "配送范围是多少？",
        "如何修改密码？",
        "红烧排骨好吃吗？"
    ]
    
    print("=== 文档问答系统测试 ===")
    for question in test_questions:
        print(f"\n问题: {question}")
        result = qa.answer(question)
        print(f"回答: {result['answer']}")
        if result['sources']:
            print(f"来源: {[s['source'] for s in result['sources']]}")
