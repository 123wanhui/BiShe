from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
import json

# 创建Blueprint
products_bp = Blueprint('products', __name__)

# 商品分类展示页
#将餐品、种类、种类id的数据传给前端
@products_bp.route("/products")
def products():
    #1、用户在搜索框输入关键词，接收到请求
    # 1、# 从 URL中获取 category 参数
    search_query = request.args.get('search_query')
    category_id = request.args.get('category')
    params = []

    # 2、构建SQL查询-->搜索和分类
    sql_produce = "SELECT p.produce_id, p.produce_name, p.produce_price, p.produce_image FROM produce p "
    conditions = ["(p.audit_status = 'approved' OR p.audit_status IS NULL)"]
    if search_query:
        conditions.append("p.produce_name LIKE ?")
        params.append(f"%{search_query}%")
    if category_id:
        conditions.append("p.category_id = ?")
        params.append(category_id)

    # 3、执行SQL查询，python拼接，只查看审核通过的餐品，
    if conditions:
        sql_produce += " WHERE " + " AND ".join(conditions)

    # 4、数据库查找匹配的商品
    c = g.db.execute(sql_produce, params) #此时 params=1或2或3 4

    #5、把结果传给前端
    products = []
    favorite_product_ids = set()
    if 'user_id' in session:
        fav_cursor = g.db.execute("SELECT product_id FROM favorites WHERE user_id = ?", (session['user_id'],))
        favorite_product_ids = {row[0] for row in fav_cursor.fetchall()}

    for row in c.fetchall():
        product_data = dict(produce_id=row[0], produce_name=row[1], produce_price=row[2], produce_image=row[3])
        # 标记商品是否被收藏
        product_data['is_favorited'] = product_data['produce_id'] in favorite_product_ids
        products.append(product_data)

    # 获取所有商品分类用于筛选栏
    categories_s = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_name")
    categories = [{'id': row[0], 'name': row[1]} for row in categories_s.fetchall()]

    return render_template("products.html", products=products, categories=categories, current_category=category_id)

# 商品详情页
@products_bp.route("/product/<int:product_id>")
def product_detail(product_id):
    # 1、从数据库查询商品信息
    product_c = g.db.execute("""
        SELECT produce_id, produce_name, produce_price, produce_image, 
               produce_description, produce_specs, category_id
        FROM produce 
        WHERE produce_id = ? AND (audit_status = 'approved' OR audit_status IS NULL)
    """, (product_id,))
    product = product_c.fetchone()

    #2. 如果商品不存在，返回错误提示
    if not product:
        flash("商品不存在或尚未通过审核", "error")
        return redirect(url_for('products.products'))

    # 3. 组装商品数据
    product_data = {
        'produce_id': product[0],
        'produce_name': product[1],
        'produce_price': float(product[2]),
        'produce_image': product[3],
        'produce_description': product[4] or '',
        'produce_specs': product[5] or '[]',
        'category_id': product[6]
    }
    
    # 解析规格（JSON格式）
    try:
        specs = json.loads(product_data['produce_specs']) if product_data['produce_specs'] else []
    except:
        specs = []
    
    # 如果没有规格，设置默认规格
    if not specs:
        specs = [
            {
                'name': '规格',
                'options': [
                    {'label': '小份', 'price': 0},
                    {'label': '大份', 'price': 15}
                ]
            }
        ]

    
    # 获取商品评价
    reviews_query = """
        SELECT r.review_id, r.rating, r.comment, r.review_date,
               u.USER_NAME, u.USER_REAL_NAME, u.avatar_url
        FROM reviews r
        JOIN user u ON r.user_id = u.user_id
        WHERE r.produce_id = ?
        ORDER BY r.review_date DESC
        LIMIT 20
    """
    reviews_s = g.db.execute(reviews_query, (product_id,))
    reviews = []
    for row in reviews_s.fetchall():
        reviews.append({
            'review_id': row[0],
            'rating': row[1],
            'comment': row[2],
            'review_date': row[3],
            'user_name': row[4],
            'real_name': row[5],
            'avatar_url': row[6]
        })
    
    # 计算平均评分
    # 1. 定义查询平均评分的SQL语句
    avg_rating_query = "SELECT AVG(rating) FROM reviews WHERE produce_id = ?"
    # 2. 执行SQL，获取查询结果
    avg_rating_result = g.db.execute(avg_rating_query, (product_id,)).fetchone()
    # 3. 处理结果：四舍五入保留1位小数，无评分则为0  元组的形式
    avg_rating = round(avg_rating_result[0], 1) if avg_rating_result[0] else 0
    
    # 检查是否已收藏
    # 1. 先默认设置：用户【未收藏】这个商品
    is_favorited = False
    if 'user_id' in session:
        # 2. 判断：用户【是否登录】？（session里存了用户ID = 已登录），登录了 → 查数据库：当前用户有没有收藏这个商品
        fav_check = g.db.execute("SELECT favorite_id FROM favorites WHERE user_id = ? AND product_id = ?", 
                                (session['user_id'], product_id)).fetchone()
        # 3.更新收藏状态：查到记录=已收藏(True)，没查到=未收藏(False) xxx is not None = xxx 不是空的
        is_favorited = fav_check is not None
    
    return render_template('product_detail.html', 
                         product=product_data, 
                         specs=specs,
                         reviews=reviews,
                         avg_rating=avg_rating,
                         is_favorited=is_favorited)

# 添加商品评价
@products_bp.route("/add_review/<int:product_id>", methods=['POST'])
def add_review(product_id):
    """
    添加商品评价
    需要用户登录
    """
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    user_id = session['user_id']
    
    # 检查用户是否已认证
    user_status = g.db.execute("SELECT user_status FROM user WHERE user_id = ?", (user_id,)).fetchone()
    if not user_status or user_status[0] != 'approved':
        flash('您的账号尚未通过实名认证，无法评价商品。请先完成实名认证。', 'warning')
        return redirect(url_for('user_center.user_center'))
    #评分（默认5星）
    rating = int(request.form.get('rating', 5))
    # 评价文字，strip()：去掉评论前后的空格
    comment = request.form.get('comment', '').strip()
    # 来源页面
    redirect_to = request.form.get('redirect_to', 'product_detail')
    order_id = request.form.get('order_id')  # 获取订单ID（如果来自订单成功页面）
    
    if not (1 <= rating <= 5):
        flash('评分必须在1-5之间', 'error')
        if redirect_to == 'order_success':
            return redirect(url_for('orders.order_success'))
        return redirect(url_for('products.product_detail', product_id=product_id))
    
    try:
        # 如果提供了订单ID，检查该订单是否已评价
        if order_id:
            existing_review = g.db.execute(
                "SELECT review_id FROM reviews WHERE user_id = ? AND produce_id = ? AND order_id = ?",
                (user_id, product_id, order_id)
            ).fetchone()
            
            if existing_review:
                # 如果该订单已评价，更新评价
                g.db.execute("""
                    UPDATE reviews 
                    SET rating = ?, comment = ?, review_date = CURRENT_TIMESTAMP
                    WHERE review_id = ?
                """, (rating, comment, existing_review[0]))
                flash('评价更新成功！', 'success')
            else:
                # 新增评价（关联订单ID）
                g.db.execute("""
                    INSERT INTO reviews (user_id, produce_id, order_id, rating, comment)
                    VALUES (?, ?, ?, ?, ?)
                """, (user_id, product_id, order_id, rating, comment))
                flash('评价提交成功！', 'success')
        else:
            # 没有订单ID的情况（从商品详情页评价）
            existing_review = g.db.execute(
                "SELECT review_id FROM reviews WHERE user_id = ? AND produce_id = ? AND order_id IS NULL",
                (user_id, product_id)
            ).fetchone()
            
            if existing_review:
                # 如果已评价，更新评价
                g.db.execute("""
                    UPDATE reviews 
                    SET rating = ?, comment = ?, review_date = CURRENT_TIMESTAMP
                    WHERE review_id = ?
                """, (rating, comment, existing_review[0]))
                flash('评价更新成功！', 'success')
            else:
                # 新增评价
                g.db.execute("""
                    INSERT INTO reviews (user_id, produce_id, rating, comment)
                    VALUES (?, ?, ?, ?)
                """, (user_id, product_id, rating, comment))
                flash('评价提交成功！', 'success')
        
        g.db.commit()
    except Exception as e:
        g.db.rollback()
        flash(f'评价提交失败: {str(e)}', 'error')
    
    # 根据来源页面重定向
    if redirect_to == 'order_success':
        return redirect(url_for('orders.order_success'))
    elif redirect_to == 'my_orders':
        return redirect(url_for('orders.my_orders'))
    else:
        return redirect(url_for('products.product_detail', product_id=product_id))

