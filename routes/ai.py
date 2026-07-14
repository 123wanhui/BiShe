"""
AI 智能客服模块
三层架构：本地知识库(TF-IDF) → 商品目录注入 → DeepSeek API 生成回复
"""
from flask import Blueprint, request, jsonify, session, g
import urllib.request
import urllib.error
import json
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = os.getenv("DEEPSEEK_API_URL", "https://api.deepseek.com/v1/chat/completions")

SYSTEM_PROMPT = """你是"SnackUp美食外卖平台"的AI智能客服助手。职责：
1. 帮助用户了解商品信息（价格、规格、口味等）
2. 回答下单流程、支付、配送等问题
3. 根据用户口味偏好推荐商品
4. 解答平台使用常见问题
5. 介绍优惠活动（满1000元享7.5折）

要求：中文回复、友好简洁、200字以内、不编造不存在的商品或优惠。"""

# ====================== Blueprint ======================
ai_bp = Blueprint('ai', __name__)


def call_deepseek(messages):
    """调用 DeepSeek API"""
    if not DEEPSEEK_API_KEY:
        raise ValueError("API Key 未配置")

    body = json.dumps({
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 600,
        "stream": False,
    }).encode("utf-8")

    req = urllib.request.Request(DEEPSEEK_API_URL, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {DEEPSEEK_API_KEY}")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")[:300]
        raise Exception(f"API错误 HTTP {e.code}: {err}")
    except urllib.error.URLError as e:
        raise Exception(f"网络错误: {e.reason}")
    except Exception as e:
        raise Exception(f"异常: {str(e)}")


# ====================== 聊天接口 ======================
@ai_bp.route('/ai/chat', methods=['POST'])
def chat():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "error": "请求格式错误"}), 400

    user_message = (data.get("message") or "").strip()
    if not user_message or len(user_message) > 2000:
        return jsonify({"success": False, "error": "消息不能为空或过长"}), 400

    if 'chat_history' not in session:
        session['chat_history'] = []

    # ===== Step 1: 知识库检索（TF-IDF + FAQ） =====
    kb_context = ""
    kb_hit = False
    try:
        from routes.knowledge import answer_with_knowledge_base
        kb_text, kb_results, _ = answer_with_knowledge_base(user_message, top_k=3)
        if kb_results and any(r["score"] >= 0.08 for r in kb_results):
            kb_context = kb_text
            kb_hit = True
            print(f"[AI客服] KB命中: {len(kb_results)}条, top_score={kb_results[0]['score']:.3f}")
    except Exception as e:
        print(f"[AI客服] KB异常: {e}")

    # ===== Step 2: 商品目录查询 =====
    all_products = g.db.execute("""
        SELECT produce_name, produce_price, produce_description, c.category_name
        FROM produce p LEFT JOIN categories c ON p.category_id = c.category_id
        WHERE p.audit_status = 'approved' OR p.audit_status IS NULL
        ORDER BY c.category_name, p.produce_name
    """).fetchall()

    catalog = ""
    if all_products:
        catalog = "\n【平台商品目录 — 只能推荐以下真实商品】\n"
        cur_cat = ""
        for p in all_products:
            cat = p[3] or "未分类"
            if cat != cur_cat:
                cur_cat = cat
                catalog += f"\n◆ {cat}：\n"
            dsc = f" — {p[2]}" if p[2] else ""
            catalog += f"  · {p[0]} ¥{p[1]:.2f}{dsc}\n"

    print(f"[AI客服] 商品:{len(all_products)}个 KB:{'命中' if kb_hit else '未命中'}")

    # ===== Step 3: 构建系统消息 =====
    system_content = SYSTEM_PROMPT + catalog

    if kb_hit:
        system_content += (
            f"\n\n【知识库参考资料 — 优先据此回答】\n{kb_context}\n"
            "\n基于以上参考资料回答。如果资料足够，直接引用；"
            "不够时结合商品目录补充。只推荐目录中的真实商品。"
        )
    else:
        system_content += "\n\n【重要】只能推荐以上商品目录中的真实商品，绝不编造。"

    # 商品详情页上下文
    ctx = data.get("context", {})
    if ctx.get("page") == "product_detail":
        pid = ctx.get("product_id")
        if pid:
            try:
                p = g.db.execute(
                    """SELECT produce_name, produce_price, produce_description, c.category_name
                       FROM produce p LEFT JOIN categories c ON p.category_id = c.category_id
                       WHERE p.produce_id = ?""", (int(pid),)
                ).fetchone()
                if p:
                    system_content += (
                        f"\n\n【当前商品】{p[0]} | ¥{p[1]:.2f} | {p[3] or ''}"
                    )
                    if p[2]:
                        system_content += f"\n描述：{p[2]}"
                    system_content += "\n优先围绕此商品回答。"
            except (ValueError, TypeError):
                pass

    # ===== Step 4: 构建 messages + 调用 API =====
    messages = [{"role": "system", "content": system_content}]
    for entry in session['chat_history'][-40:]:
        messages.append({"role": entry["role"], "content": entry["content"]})
    messages.append({"role": "user", "content": user_message})

    try:
        reply = call_deepseek(messages)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 502

    # ===== Step 5: 保存历史 =====
    session['chat_history'].append({"role": "user", "content": user_message})
    session['chat_history'].append({"role": "assistant", "content": reply})
    if len(session['chat_history']) > 40:
        session['chat_history'] = session['chat_history'][-40:]
    session.modified = True

    return jsonify({
        "success": True,
        "reply": reply,
        "kb_hit": kb_hit,
        "product_count": len(all_products),
    })


# ====================== 清空历史 ======================
@ai_bp.route('/ai/clear_history', methods=['POST'])
def clear_history():
    session.pop('chat_history', None)
    session.modified = True
    return jsonify({"success": True, "message": "已清空"})


# ====================== 文档问答接口 ======================
@ai_bp.route('/ai/qa', methods=['POST'])
def qa():
    """
    文档问答API - 使用TF-IDF检索文档并结合LLM生成回答
    
    请求JSON:
        {"question": "用户问题"}
    
    返回JSON:
        {
            "success": true,
            "answer": "回答内容",
            "sources": [{"source": "文档名", "score": 相似度分数}],
            "has_context": true/false
        }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "error": "请求格式错误"}), 400
    
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"success": False, "error": "问题不能为空"}), 400
    
    # 延迟导入，避免启动时的依赖问题
    try:
        from utils.qa_chain import get_qa_system
        qa_system = get_qa_system()
        result = qa_system.answer(question)
        
        return jsonify({
            "success": result["success"],
            "answer": result["answer"],
            "sources": result["sources"],
            "has_context": result["has_context"]
        })
    except Exception as e:
        import sys
        print(f"QA错误: {e}", file=sys.stderr)
        return jsonify({"success": False, "error": str(e)}), 500


# ====================== 调试接口 ======================
@ai_bp.route('/ai/debug', methods=['GET'])
def debug():
    rows = g.db.execute("""
        SELECT produce_name, produce_price, c.category_name, p.audit_status
        FROM produce p LEFT JOIN categories c ON p.category_id = c.category_id
        WHERE p.audit_status = 'approved' OR p.audit_status IS NULL
        ORDER BY c.category_name
    """).fetchall()
    prods = [{"name": r[0], "price": r[1], "cat": r[2] or "", "status": r[3] or "null"} for r in rows]
    return jsonify({"count": len(prods), "products": prods})
