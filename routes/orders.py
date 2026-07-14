from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g

# 创建Blueprint
orders_bp = Blueprint('orders', __name__)

# 订单成功页面，只展示：刚下单的商品
@orders_bp.route('/order_success')
def order_success():
    # 1. 登录校验：没登录不能看，直接跳登录页
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']
    # 2. 拿到【刚下单生成的订单编号】（结账时存在session里的）
    order_ids = session.get('recent_order_ids', [])

    # 3. 查询刚生成的订单数据（联表：订单表 + 商品表）
    order_items = []
    if order_ids:
        # 拼接SQL：查询这些订单的 订单信息+商品信息
        # _我不用这个变量，只是凑个格式、占个位置，有几个订单 ID，就生成几个 ?
        placeholders = ','.join(['?' for _ in order_ids])
        # 2. 查询【当前用户的所有历史订单】（联表：订单表+商品表）
        orders_query = f"""
            SELECT o.orders_id, o.produce_id, o.quantity, o.total_amount, o.purchase_date,
                   p.produce_name, p.produce_image, p.produce_price
            FROM orders o
            JOIN produce p ON o.produce_id = p.produce_id
            WHERE o.orders_id IN ({placeholders}) AND o.user_id = ?
            ORDER BY o.purchase_date DESC
        """
        #列表拼接（把两组数据拼成一个参数列表，订单 ID 列表和用户 ID变成列表）
        #把「订单 ID 列表」和「用户 ID」拼成一个参数列表，传给 SQL 语句执行，查询出当前用户的这些订单数据！
        orders_c = g.db.execute(orders_query, order_ids + [user_id])

        # 遍历每一个订单商品
        for row in orders_c.fetchall():
            #4. 检查该订单项是否已评价（user_id + produce_id + order_id）
            review_check = g.db.execute(
                "SELECT review_id FROM reviews WHERE user_id = ? AND produce_id = ? AND order_id = ?",
                (user_id, row[1], row[0])
            ).fetchone()

            #  # 把所有数据打包，传给前端页面
            order_items.append({
                'order_id': row[0],
                'produce_id': row[1],
                'quantity': row[2],
                'total_amount': row[3],
                'purchase_date': row[4],
                'produce_name': row[5],
                'produce_image': row[6],
                'produce_price': row[7],
                'has_reviewed': review_check is not None # True=已评价，False=未评价
            })
    
    # 5. 清除 session 中的订单ID（避免刷新仍展示旧数据）
    session.pop('recent_order_ids', None)
    # 6. 把数据传给前端订单成功页，渲染页面
    return render_template('order_success.html', order_items=order_items)

# 我的订单页面路由
@orders_bp.route('/my_orders')
def my_orders():
    """
    我的订单页面路由
    如果用户未登录，重定向到登录页面
    """
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']
    
    # 获取用户历史订单（包含地址信息）
    orders_query = """
        SELECT o.orders_id, o.purchase_date, o.quantity, o.total_amount,
               p.produce_id, p.produce_name, p.produce_price, p.produce_image,
               o.delivery_address, o.address_id
        FROM orders o
        JOIN produce p ON o.produce_id = p.produce_id
        WHERE o.user_id = ?
        ORDER BY o.purchase_date DESC
    """
    orders_c = g.db.execute(orders_query, (user_id,))
    order_history = []
    for row in orders_c.fetchall():
        # 检查该订单是否已评价（基于订单ID和商品ID）
        review_check = g.db.execute(
            "SELECT review_id FROM reviews WHERE user_id = ? AND produce_id = ? AND order_id = ?",
            (user_id, row[4], row[0])
        ).fetchone()
        
        # 收货地址（没有就显示未填写）
        delivery_address = row[8] if row[8] else '未填写地址'
        # 打包所有历史订单数据
        order_history.append({
            'order_id': row[0],
            'date': row[1],
            'quantity': row[2],
            'total': row[3],
            'produce_id': row[4],
            'product_name': row[5],
            'product_price': row[6],
            'product_image': row[7],
            'delivery_address': delivery_address,
            'has_reviewed': review_check is not None
        })
    # 4. 把历史订单数据传给前端「我的订单页」
    return render_template('my_orders.html', orders=order_history)

