"""
本地知识库 QA 模块
使用 TF-IDF + 余弦相似度检索商品信息，配合 LangChain 构建问答链

核心流程：
1. 从数据库加载商品文档（名称、描述、分类）
2. 使用 jieba 分词 + TfidfVectorizer 构建 TF-IDF 矩阵
3. 用户提问时，计算问题与所有文档的余弦相似度
4. 返回最匹配的 Top-K 文档作为上下文
5. 将上下文注入 LangChain QA 链或直接返回
"""
from flask import Blueprint, request, jsonify, g
import numpy as np
import pickle
import os
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ====================== Blueprint ======================
kb_bp = Blueprint('knowledge', __name__)

# ====================== 全局状态 ======================
_vectorizer = None       # TfidfVectorizer 实例
_doc_matrix = None       # TF-IDF 文档矩阵
_documents = []          # 文档列表 [{"id":..., "title":..., "content":..., "source":...}]
_is_built = False        # 知识库是否已构建


# ====================== 自定义中文分词器 ======================
def _chinese_tokenizer(text):
    """
    使用 jieba 做中文分词，保留英文/数字词汇。
    TF-IDF 向量化时作为 tokenizer 参数传入。
    """
    try:
        import jieba
    except ImportError:
        return text.split()
    # 分词 + 过滤单字和无意义词
    words = jieba.cut(text)
    return [w for w in words if len(w.strip()) > 1]


# ====================== 文档构建 ======================
def _build_documents_from_db():
    """
    从数据库加载商品和分类信息，构建文档列表。
    每个商品生成一条文档，包含名称、价格、描述、分类等信息。
    同时加入常见问题文档。
    """
    docs = []

    # ----- 1. 商品文档 -----
    products = g.db.execute("""
        SELECT p.produce_id, p.produce_name, p.produce_price,
               p.produce_description, c.category_name
        FROM produce p
        LEFT JOIN categories c ON p.category_id = c.category_id
        WHERE p.audit_status = 'approved' OR p.audit_status IS NULL
    """).fetchall()

    for row in products:
        pid = row[0]
        name = row[1] or ""
        price = row[2] or 0
        desc = row[3] or ""
        cat = row[4] or ""

        # 组合文档内容：名称 + 价格 + 分类 + 描述
        content_parts = [name]
        if cat:
            content_parts.append(f"属于{cat}类")
        content_parts.append(f"价格{price:.2f}元")
        if desc:
            content_parts.append(desc)

        content = "，".join(content_parts)
        title = name

        docs.append({
            "id": f"product_{pid}",
            "title": title,
            "content": content,
            "source": "商品信息",
            "price": float(price),
            "category": cat,
        })

    # ----- 2. 平台 FAQ 文档 -----
    faqs = [
        {
            "id": "faq_order",
            "title": "如何下单和支付？",
            "content": "浏览商品→选择规格和数量→加入购物车→在购物车中选择收货地址→点击结算支付。支付成功后订单即刻生成，可在「我的订单」中查看。",
            "source": "常见问题",
        },
        {
            "id": "faq_discount",
            "title": "有什么优惠活动？",
            "content": "购物满1000元即可享受7.5折超值优惠！优惠金额在结算时自动减免。商家还会不定期推出限时优惠活动，请关注首页公告。",
            "source": "常见问题",
        },
        {
            "id": "faq_delivery",
            "title": "配送需要多长时间？",
            "content": "订单提交后商家会尽快处理，一般在30-60分钟内送达。具体配送时间取决于您的位置和商家出餐速度。如有延迟请谅解。",
            "source": "常见问题",
        },
        {
            "id": "faq_return",
            "title": "如何退款或取消订单？",
            "content": "如需取消订单或申请退款，请尽快联系商家。已出餐的订单可能无法取消。建议下单前仔细核对商品信息。如有疑问可联系平台管理员。",
            "source": "常见问题",
        },
        {
            "id": "faq_address",
            "title": "如何添加和管理收货地址？",
            "content": "在个人中心或购物车页面可以添加、编辑、删除收货地址。支持设置默认地址，下单时自动填充。请确保地址信息准确，以免影响配送。",
            "source": "常见问题",
        },
        {
            "id": "faq_auth",
            "title": "为什么我无法下单？",
            "content": "下单前需要完成实名认证审核。请前往个人中心查看认证状态。如果状态为「待审核」或「已拒绝」，请根据提示重新提交资料或联系管理员。",
            "source": "常见问题",
        },
        {
            "id": "faq_category",
            "title": "有哪些美食分类？",
            "content": "平台提供多种美食分类，方便您快速找到心仪的美食。您可以在首页点击快速分类或浏览美食分类页面查看所有分类。",
            "source": "常见问题",
        },
    ]
    docs.extend(faqs)

    return docs


def _build_faq_texts(docs):
    """将文档列表转换为用于 TF-IDF 向量化的文本列表。"""
    texts = []
    for d in docs:
        # 标题权重加倍：标题重复一次以增加匹配权重
        text = f"{d['title']} {d['title']} {d['content']}"
        texts.append(text)
    return texts


# ====================== 构建/重建知识库 ======================
def build_knowledge_base():
    """
    构建 TF-IDF 知识库。
    从数据库加载商品 + FAQ，分词后向量化。
    """
    global _vectorizer, _doc_matrix, _documents, _is_built

    # 1. 构建文档
    _documents = _build_documents_from_db()
    if not _documents:
        _is_built = False
        return 0

    # 2. 准备文本
    texts = _build_faq_texts(_documents)

    # 3. TF-IDF 向量化
    _vectorizer = TfidfVectorizer(
        tokenizer=_chinese_tokenizer,
        max_features=5000,
        ngram_range=(1, 2),       # unigram + bigram
        max_df=0.9,               # 过滤掉出现频率过高的词
        min_df=1,                 # 保留所有词（文档量小）
        sublinear_tf=True,         # 使用 1+log(tf) 平滑
        analyzer='word',
    )
    _doc_matrix = _vectorizer.fit_transform(texts)
    _is_built = True

    return len(_documents)


def get_knowledge_base_status():
    """返回知识库状态"""
    return {
        "built": _is_built,
        "doc_count": len(_documents),
        "vectorizer_features": len(_vectorizer.vocabulary_) if _vectorizer else 0,
    }


# ====================== 检索 ======================
def search_knowledge(query, top_k=3, min_score=0.05):
    """
    TF-IDF + 余弦相似度检索。

    参数:
        query: 用户问题文本
        top_k: 返回的文档数量
        min_score: 最低相似度阈值（低于此值的结果被过滤）

    返回:
        [{"doc": ..., "score": 0.85}, ...]  按分数降序排列
    """
    global _vectorizer, _doc_matrix, _documents, _is_built

    if not _is_built:
        return []

    # 1. 将查询转为 TF-IDF 向量
    query_vec = _vectorizer.transform([query])

    # 2. 计算与所有文档的余弦相似度
    scores = cosine_similarity(query_vec, _doc_matrix).flatten()

    # 3. 排序取 Top-K
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)

    results = []
    for idx, score in ranked[:top_k]:
        if score < min_score:
            break
        results.append({
            "doc": _documents[idx],
            "score": round(float(score), 4),
        })

    return results


# ====================== 格式化上下文 ======================
def format_context(search_results, max_tokens=1200):
    """
    将检索结果格式化为可供 LLM 使用的上下文字符串。

    参数:
        search_results: search_knowledge 的返回结果
        max_tokens: 粗略的 token 限制（按中文字符估算: 1 token ≈ 1.5 中文字符）

    返回:
        str: 格式化后的上下文字符串
    """
    if not search_results:
        return "（未找到相关信息）"

    max_chars = int(max_tokens * 1.5)
    parts = []
    total_chars = 0

    for i, item in enumerate(search_results):
        doc = item["doc"]
        score = item["score"]
        chunk = (
            f"【参考资料 {i + 1}】（相关度: {score:.0%}）\n"
            f"标题: {doc['title']}\n"
            f"来源: {doc['source']}\n"
            f"内容: {doc['content']}\n"
        )
        if total_chars + len(chunk) > max_chars:
            chunk = chunk[:max_chars - total_chars] + "..."
            parts.append(chunk)
            break
        parts.append(chunk)
        total_chars += len(chunk)

    return "\n".join(parts)


# ====================== API 端点 ======================
@kb_bp.route('/kb/search', methods=['POST'])
def kb_search():
    """
    知识库检索接口。

    请求 JSON:
        {"query": "用户问题", "top_k": 3}

    返回 JSON:
        {
            "success": true,
            "results": [{"doc": ..., "score": 0.85}, ...],
            "context": "格式化后的上下文文本"
        }
    """
    data = request.get_json(silent=True)
    if not data or "query" not in data:
        return jsonify({"success": False, "error": "请提供 query 参数"}), 400

    query = data["query"].strip()
    if not query:
        return jsonify({"success": False, "error": "query 不能为空"}), 400

    top_k = min(int(data.get("top_k", 3)), 10)

    # 自动重建知识库（如果尚未构建）
    global _is_built
    if not _is_built:
        count = build_knowledge_base()
        if count == 0:
            return jsonify({"success": False, "error": "知识库中没有文档"}), 500

    results = search_knowledge(query, top_k=top_k)
    context = format_context(results)

    return jsonify({
        "success": True,
        "query": query,
        "results": results,
        "context": context,
        "kb_status": get_knowledge_base_status(),
    })


@kb_bp.route('/kb/rebuild', methods=['POST'])
def kb_rebuild():
    """重建知识库（商家添加新商品后调用）"""
    count = build_knowledge_base()
    return jsonify({
        "success": True,
        "message": f"知识库已重建，包含 {count} 份文档",
        "kb_status": get_knowledge_base_status(),
    })


@kb_bp.route('/kb/status', methods=['GET'])
def kb_status():
    """查看知识库状态"""
    return jsonify(get_knowledge_base_status())


# ====================== 应用启动时自动构建 ======================
def init_kb_on_startup():
    """
    在 Flask 应用启动后调用，初始化知识库。
    需要在 app.before_first_request 或手动调用。
    """
    # 注意：此处需要 g.db 连接，因此不能在模块加载时直接调用
    # 在实际使用中，首次调用 kb_search 时自动触发构建
    pass


# ====================== LangChain 集成 ======================
# 如果 langchain_core 可用，则构建自定义 Retriever
_langchain_available = False
try:
    from langchain_core.documents import Document as LCDocument
    from langchain_core.retrievers import BaseRetriever
    from langchain_core.prompts import PromptTemplate
    from langchain_core.runnables import RunnablePassthrough
    from langchain_core.output_parsers import StrOutputParser
    _langchain_available = True
except ImportError:
    pass


if _langchain_available:

    class TFIDFRetriever(BaseRetriever):
        """
        基于 TF-IDF 的自定义 LangChain Retriever。
        将 TF-IDF 检索包装为 LangChain 标准的 BaseRetriever 接口。
        """

        top_k: int = 3
        min_score: float = 0.05

        class Config:
            arbitrary_types_allowed = True

        def _get_relevant_documents(self, query: str):
            """检索相关文档，标准 LangChain Retriever 接口。"""
            results = search_knowledge(query, top_k=self.top_k, min_score=self.min_score)

            docs = []
            for item in results:
                d = item["doc"]
                metadata = {
                    "source": d["source"],
                    "title": d["title"],
                    "score": item["score"],
                }
                if "price" in d:
                    metadata["price"] = d["price"]
                if "category" in d:
                    metadata["category"] = d["category"]

                docs.append(LCDocument(page_content=d["content"], metadata=metadata))

            return docs

    def create_tfidf_retriever(top_k=3, min_score=0.05):
        """工厂函数：创建 TF-IDF Retriever 实例。"""
        return TFIDFRetriever(top_k=top_k, min_score=min_score)


    # ---------- QA Prompt 模板 ----------
    QA_PROMPT_TEMPLATE = """你是一个美食外卖平台的智能客服助手。请根据以下参考资料回答用户的问题。

回答规则：
1. 如果参考资料中有相关信息，请基于资料回答
2. 如果参考资料不够充分，可以结合你的常识补充，但要注明
3. 回答要简洁、友好，使用中文
4. 控制在200字以内
5. 不要编造不存在的商品或优惠信息

---
{context}
---

用户问题：{question}

请回答："""

    QA_PROMPT = PromptTemplate(
        template=QA_PROMPT_TEMPLATE,
        input_variables=["context", "question"],
    )


    def build_qa_context(docs):
        """将 LangChain Document 列表格式化为 QA 上下文字符串。"""
        if not docs:
            return "（未找到相关的商品或FAQ信息）"

        parts = []
        for i, doc in enumerate(docs):
            meta = doc.metadata
            title = meta.get("title", "")
            source = meta.get("source", "")
            price = meta.get("price", "")
            cat = meta.get("category", "")

            extra = ""
            if price:
                extra += f" | 价格: ¥{price}"
            if cat:
                extra += f" | 分类: {cat}"

            parts.append(f"[参考{i + 1}] {title}{extra}\n来源: {source}\n{doc.page_content}")

        return "\n\n".join(parts)


    def format_qa_prompt(question, context_docs):
        """格式化 QA 提示词"""
        context = build_qa_context(context_docs)
        return QA_PROMPT.format(context=context, question=question)


# ====================== 便捷函数：完整 QA 流程 ======================
def answer_with_knowledge_base(question, top_k=3):
    """
    使用本地知识库回答用户问题。
    返回 (context_text, documents) 元组，供 LLM 或前端使用。

    参数:
        question: 用户问题
        top_k: 返回的文档数

    返回:
        (context, docs): context 是格式化文本，docs 是检索结果列表
    """
    global _is_built
    if not _is_built:
        build_knowledge_base()

    results = search_knowledge(question, top_k=top_k)
    context = format_context(results)

    # 同时提供 LangChain 格式的文档（如果可用）
    lc_docs = []
    if _langchain_available:
        try:
            retriever = create_tfidf_retriever(top_k=top_k)
            lc_docs = retriever._get_relevant_documents(question)
        except Exception:
            pass

    return context, results, lc_docs
