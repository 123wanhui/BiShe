from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g

# 创建Blueprint
home_bp = Blueprint('home', __name__)

# 首页路由
#用户信息 热门商品，分类id，名字传给前端
@home_bp.route('/home')
def home():
    # 检查用户是否登录
    if 'user_id' not in session:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login_page'))
    
    user_data = None
    # 如果用户已登录，获取用户信息，把信息打包到user_data传给前端页面
    if 'user_id' in session:
        user_id = session['user_id']
        user_info_cursor = g.db.execute(
            "SELECT USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, avatar_url FROM user WHERE user_id = ?", 
            (user_id,)
        )
        user_info = user_info_cursor.fetchone()
        if user_info:
            user_data = {
                'username': user_info[0],
                'real_name': user_info[1],
                'email': user_info[2],
                'phone': user_info[3],
                'avatar_url': user_info[4]
            }
    
    # 获取热门商品（按订单数量排序，取前8个）
    #左连接订单表，关联餐品ID
    #按销量从高到低排序，销量相同按ID排序
    hot_products_query = """
        SELECT p.produce_id, p.produce_name, p.produce_price, p.produce_image,
               COALESCE(SUM(o.quantity), 0) as order_count
        FROM produce p
        LEFT JOIN orders o ON p.produce_id = o.produce_id
        WHERE p.audit_status = 'approved'
        GROUP BY p.produce_id, p.produce_name, p.produce_price, p.produce_image
        ORDER BY order_count DESC, p.produce_id
        LIMIT 8
    """
    hot_products_s = g.db.execute(hot_products_query)
    hot_products = []
    
    # 如果用户已登录，获取其收藏的商品ID列表
    favorite_product_ids = set()
    if 'user_id' in session:
        fav_cursor = g.db.execute("SELECT product_id FROM favorites WHERE user_id = ?", (session['user_id'],))
        favorite_product_ids = {row[0] for row in fav_cursor.fetchall()}

    # 把查到的商品，打包成列表传给前端 fetchall():一次性把查询到的【所有 8 个商品数据】全部拿出来
    for row in hot_products_s.fetchall():
        product_data = {
            'produce_id': row[0],
            'produce_name': row[1],
            'produce_price': row[2],
            'produce_image': row[3],
            'order_count': row[4],
            'is_favorited': row[0] in favorite_product_ids
        }
        hot_products.append(product_data)

    # 获取所有商品分类用于快速分类导航
    categories_s = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_name")
    categories = [{'id': row[0], 'name': row[1]} for row in categories_s.fetchall()]
    
    return render_template('home.html', user=user_data, hot_products=hot_products, categories=categories)

# 常见问题页面路由
@home_bp.route('/problem')
def problem():
    """
    常见问题页面路由
    """
    return render_template('problem.html')

