from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, g
from datetime import datetime
import json

# 创建Blueprint
cart_bp = Blueprint('cart', __name__)

# 计算购物车的总件数和总价格
def _get_cart_totals():
    total_quantity = 0
    total_price = 0
    # 判断：用户会话（session）中是否存在购物车数据
    if 'cart' in session:
        # 遍历购物车里的所有商品
        for item in session['cart'].values():
            # 累加当前商品的数量 → 总数量
            total_quantity += item.get('quantity', 0)
            # 累加当前商品的 数量×单价 → 总金额
            total_price += item.get('quantity', 0) * item.get('price', 0)
    # 返回统计结果（字典格式）
    return {
        'total_quantity': total_quantity,# 购物车所有商品总件数
        'total_price': total_price # 购物车所有商品总价格
    }


# 添加商品到购物车
#点击商品加入购物车 -> 前端请求此接口 ->后端校验登录 / 实名认证
# -> 接收规格和数量 ->查询商品、计算最终价格->把商品存入 session 购物车（同规格累加数量）
# ->校验收货地址 → 成功后跳转到购物车 / 地址页。
# 1. 定义接口路由：访问 /add_to_cart/商品ID 触发此函数
@cart_bp.route("/add_to_cart/<int:product_id>")
def add_to_cart(product_id):
    # 2. 登录校验：未登录 → 提示并跳转到登录页
    if 'user_id' not in session:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login_page'))

    # 3. 实名认证校验：未认证 → 禁止下单，跳转到个人中心
    user_id = session['user_id']
    user_status = g.db.execute("SELECT user_status FROM user WHERE user_id = ?", (user_id,)).fetchone()
    if not user_status or user_status[0] != 'approved':
        flash('您的账号尚未通过实名认证，无法下单。请先完成实名认证。', 'warning')
        return redirect(url_for('user_center.user_center'))

    # 4. 接收前端参数：商品规格、购买数量（默认1件）
    selected_specs = request.args.get('specs', '{}')
    quantity = int(request.args.get('quantity', 1))

    # 5. 初始化购物车：session中无购物车数据，则创建空购物车
    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']

    # 6. 查询数据库：根据商品ID获取商品名称、价格、图片
    product_c = g.db.execute("SELECT produce_name, produce_price, produce_image FROM produce WHERE produce_id = ?",
                             (product_id,))
    product = product_c.fetchone()

    # 7. 商品存在 → 执行加购逻辑
    if product:
        # 价格计算：基础价格 + 规格加价 = 最终单价
        base_price = float(product[1]) if product[1] is not None else 0.0
        try:
            # 把前端传递的规格JSON字符串 转为 字典（大份：5，小份：0）
            specs_dict = json.loads(selected_specs)
            # 格外价格= sum（float(v) foe v in 字典的值 if 过滤（v(变量)，int,float(只有int型和float型））
            #1.先读specs_dict.values()，2.for v in  3. if isinstance(v, (int, float))过滤-大份小分去掉，只保留数字 4. 转成小数
            extra_price = sum(float(v) for v in specs_dict.values() if isinstance(v, (int, float)))
        except:
            extra_price = 0.0
        final_price = base_price + extra_price

        # 确保价格不为0
        if final_price <= 0:
            flash(f"商品价格无效，无法添加到购物车", "error")
            return redirect(url_for('products.product_detail', product_id=product_id))

        # 生成唯一标识：商品ID+规格 → 同一个商品，不同规格 → 编号不同
        product_id_str = str(product_id)
        #f"{商品iD}_{规格}" _用来分隔内容
        cart_key = f"{product_id_str}_{selected_specs}"

        #购物车核心逻辑
        if cart_key in cart:
            # 商品已存在（同规格）→ 累加购买数量
            cart[cart_key]['quantity'] += quantity
            # 确保价格仍然有效（如果价格被错误设置为0，重新获取）
            if cart[cart_key].get('price', 0) <= 0:
                cart[cart_key]['price'] = final_price
        else:
            # 8.商品不存在 → 新增购物车条目（存储名称、价格、数量、规格等）
            base_price_value = float(product[1]) if product[1] is not None else 0.0
            cart[cart_key] = {
                'name': product[0],
                'price': float(final_price),   # 最终价格（基础价格+规格加价）
                'base_price': base_price_value,# 基础价格
                'image': product[2],
                'quantity': int(quantity),  # 确保是int类型
                'specs': selected_specs,   #规格JSON字符串
                'product_id': int(product_id)  # 确保是int类型
            }

        # 9. 保存购物车到session，标记数据已修改
        session['cart'] = cart
        session.modified = True  # 确保session被保存
        flash(f"已将 {product[0]} 加入购物车", "success")

        # 10. 收货地址校验：无地址 → 引导添加地址；有地址 → 跳转到购物车结算页
        user_id = session['user_id']
        addr_count = g.db.execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (user_id,)).fetchone()[0]
        # 无地址 → 跳转到地址页面
        if addr_count == 0:
            flash('请先添加收货地址', 'warning')
            # form是python的关键字（不能当参数使用，写成form=‘cart’?，所以用字典包装）
            return redirect(url_for('addresses.addresses_page', **{'from': 'cart'}))
        #有地址 → 跳转到购物车结算页
        return redirect(url_for('cart.cart'))

    # 14. 商品不存在 → 提示错误，跳转到商品列表页
    else:
        flash("未找到该产品", "error")
        return redirect(url_for('products.products'))


# 显示购物车页面
@cart_bp.route("/cart")
def cart():
    #1、查登录
    if 'user_id' not in session:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login_page'))
    user_id = session['user_id']

    # 从session里拿购物车数据
    # 购物车数据结构: session['cart'] = {cart_key: {'name': ..., 'price': ..., 'quantity': ..., 'product_id': ...}}
    cart_items = session.get('cart', {})
    total_price = 0
    # 循环每个商品：单价 × 数量，累加算总价
    for item in cart_items.values():
        total_price += item.get('price', 0) * item.get('quantity', 0)
    
    # 获取用户的地址列表
    #数据库查当前用户的所有收货地址
    addresses_cursor = g.db.execute("""
        SELECT address_id, receiver_name, receiver_phone, province, city, district, 
               street, detail_address, is_default
        FROM addresses 
        WHERE user_id = ?
        ORDER BY is_default DESC, created_at DESC
    """, (user_id,))

    # 循环处理地址，拼接成完整地址
    addresses = []
    default_address = None
    for row in addresses_cursor.fetchall():
        address = {
            'address_id': row[0],
            'receiver_name': row[1],
            'receiver_phone': row[2],
            'province': row[3],
            'city': row[4],
            'district': row[5],
            'street': row[6],
            'detail_address': row[7],
            'is_default': row[8]
        }
        # 构建完整地址字符串
        address_parts = []
        if row[3]: address_parts.append(row[3])
        if row[4]: address_parts.append(row[4])
        if row[5]: address_parts.append(row[5])
        if row[6]: address_parts.append(row[6])
        if row[7]: address_parts.append(row[7])
        #‘ ’.join() = 把列表里的所有文字，按顺序用空格连起来，给地址字典新增一个字段 full_address
        address['full_address'] = ' '.join(address_parts)
        addresses.append(address)
        #如果是默认地址，就把这个地址存到 default_address 变量里
        if row[8] == 1:
            default_address = address
    
    # 计算促销折扣
    # 促销规则：满1000元打7.5折
    discount_threshold = 1000.0  # 优惠门槛满1000元
    discount_rate = 0.75  # 7.5折
    original_total = total_price # 商品原价
    discount_amount = 0.0  # 优惠减免的钱
    final_total = original_total # 最终要付的钱
    # 如果总价 ≥ 1000元，就计算优惠
    if original_total >= discount_threshold:
        discount_amount = original_total * (1 - discount_rate)   #减免的钱 = 原价 × (1 - 0.75) = 原价 × 0.25
        final_total = original_total * discount_rate  #  最终价格 = 原价 × 0.75

    #所有数据传给前端页面
    return render_template('cart.html', 
                         cart_items=cart_items, 
                         total_price=total_price,
                         original_total=original_total,
                         discount_threshold=discount_threshold,
                         discount_rate=discount_rate,
                         discount_amount=discount_amount,
                         final_total=final_total,
                         has_discount=original_total >= discount_threshold,
                         addresses=addresses, 
                         default_address=default_address)



# 从购物车移除商品
# 支持删除带规格的商品，纯商品 ID， 删除后自动刷新购物车、提示成功
@cart_bp.route("/remove_from_cart/<cart_key>")
def remove_from_cart(cart_key):
    """
    从购物车中完全移除一个商品。
    cart_key可能是product_id或包含规格信息的key
    """
    # 1. 先检查：当前用户的购物车(session['cart'])里有没有东西
    if 'cart' in session:
        # 2. 精准删除：直接用 cart_key 查找并删除
        # cart_key = 商品ID_规格（比如 1001_红色_L），精准匹配要删的商品
        if cart_key in session['cart']:
            session['cart'].pop(cart_key)   # 把这个商品从购物车删掉
            session.modified = True   # 标记购物车数据已修改（必须写）
            flash("已从购物车中移除一件商品", "info")
        # 3. 兼容删除：如果精准匹配不到，就按【商品ID】删除
        else:
            # 如果直接key不存在，尝试查找包含该product_id的所有商品
            product_id_str = str(cart_key) # 把cart_key当成纯商品ID
            keys_to_remove = [] # 遍历购物车所有商品，找到这个商品ID的所有规格
            for key in session['cart'].keys():
                #判断这个商品的 key 是不是以「商品 ID_」开头或者 这个 key 就是纯商品 ID 本身
                #只要满足上面任意一个条件，就把这个商品加入删除列表
                if key.startswith(product_id_str + '_') or key == product_id_str:
                    keys_to_remove.append(key)
            # 批量删除这个商品的所有规格
            for key in keys_to_remove:
                session['cart'].pop(key)
            if keys_to_remove:
                session.modified = True
                flash("已从购物车中移除商品", "info")
    return redirect(url_for('cart.cart'))


# 增加购物车中商品的数量「+ 号加数量」的灵魂后端
@cart_bp.route('/increase_cart_item/<path:cart_key>', methods=['POST'])
def increase_cart_item(cart_key):
    """
    处理增加购物车中单个商品数量的AJAX请求。
    返回JSON数据以更新前端页面。
    """
    # cart_key：商品的唯一标识
    cart_key = cart_key  # cart_key可能包含特殊字符，使用path转换器

    # 1. 校验：用户有购物车，且这个商品在购物车里
    if 'cart' in session and cart_key in session['cart']:
        # 2. 核心操作：把这个商品的数量 +1
        session['cart'][cart_key]['quantity'] += 1
        session.modified = True # 标记购物车数据已修改（必须写）

        # 3. 计算【当前商品】的小计价格：数量 × 单价
        item = session['cart'][cart_key]
        item_total = item['quantity'] * item['price']

        # 4. 计算【整个购物车】的总价格、总商品数量
        cart_totals = _get_cart_totals()

        # 5. 计算满减优惠（满1000元打7.5折）
        discount_threshold = 1000.0
        discount_rate = 0.75
        original_price = cart_totals['total_price']
        discount_amount = 0.0
        final_price = original_price
        
        if original_price >= discount_threshold:
            discount_amount = original_price * (1 - discount_rate)# 省下的钱
            final_price = original_price * discount_rate # 折后价

        # 如果总价 ≥ 1000元，自动计算折扣
        return jsonify({
            'success': True,
            'new_quantity': item['quantity'],
            'item_total': item_total,
            'cart_total_price': original_price,
            'cart_total_quantity': cart_totals['total_quantity'],
            'discount_threshold': discount_threshold,
            'discount_rate': discount_rate,
            'discount_amount': discount_amount,
            'final_price': final_price,
            'has_discount': original_price >= discount_threshold
        })
    # 7. 如果商品不在购物车里，返回失败
    return jsonify({'success': False, 'error': '商品不存在于购物车中'})

# 减少购物车中商品的数量
@cart_bp.route('/decrease_cart_item/<path:cart_key>', methods=['POST'])
def decrease_cart_item(cart_key):
    """
    处理减少购物车中单个商品数量的AJAX请求。
    如果数量减到0，则将商品从购物车中移除。
    返回JSON数据以更新前端页面。
    """
    cart_key = cart_key  # cart_key可能包含特殊字符，使用path转换器

    # 1. 校验：用户有购物车，且这个商品在购物车里
    if 'cart' in session and cart_key in session['cart']:

        # 2. 核心逻辑：判断商品数量
        # 如果数量 > 1：只减1，不删除商品
        if session['cart'][cart_key]['quantity'] > 1:
            session['cart'][cart_key]['quantity'] -= 1
            item = session['cart'][cart_key]
            item_total = item['quantity'] * item['price'] # 重新计算该商品小计
        else:
            # 如果商品数量为1，再减少就从购物车中移除
            session['cart'].pop(cart_key) # 删除商品
            item_total = 0 # 商品被移除，小计为0
        
        session.modified = True # 删除商品
        cart_totals = _get_cart_totals()

        # 计算折扣信息
        discount_threshold = 1000.0
        discount_rate = 0.75
        original_price = cart_totals['total_price']
        discount_amount = 0.0
        final_price = original_price

        # 满足满减就计算优惠金额和折后价
        if original_price >= discount_threshold:
            discount_amount = original_price * (1 - discount_rate)
            final_price = original_price * discount_rate

        # 4. 返回数据给前端JS，前端实时更新页面
        return jsonify({
            'success': True,
            'new_quantity': session.get('cart', {}).get(cart_key, {}).get('quantity', 0),
            'item_total': item_total,
            'cart_total_price': original_price,
            'cart_total_quantity': cart_totals['total_quantity'],
            'discount_threshold': discount_threshold,
            'discount_rate': discount_rate,
            'discount_amount': discount_amount,
            'final_price': final_price,
            'has_discount': original_price >= discount_threshold,# 是否满足满减
            'item_removed': cart_key not in session.get('cart', {}) # 关键：商品是否被删除
        })
    return jsonify({'success': False, 'error': '商品不存在于购物车中'})

# 结账
@cart_bp.route("/checkout", methods=['GET', 'POST'])
def checkout():
    """
    处理结账请求。
    将购物车中的所有商品生成为正式的订单存入数据库。
    结账成功后清空购物车。
    """
    #1. 基础校验：必须登录 + 购物车不能空
    if 'user_id' not in session or not session.get('cart'):
        flash("您的购物车是空的或您尚未登录。", "warning")
        return redirect(url_for('home.home'))
    
    # 如果是GET请求，检查是否有地址，如果没有则跳转到地址管理
    if request.method == 'GET':
        user_id = session['user_id']
        # 查数据库：用户有没有添加过收货地址
        address_count = g.db.execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (user_id,)).fetchone()[0]
        if address_count == 0:
            flash('请先添加收货地址', 'warning')
            return redirect(url_for('addresses.addresses_page')) # 没地址 → 跳地址管理页
        return redirect(url_for('cart.cart')) # 有地址 → 留在购物车

    # 3. POST请求（确认支付）：开始正式下单
    user_id = session['user_id']
    cart = session.get('cart', {})  # 获取购物车所有商品
    
    # 3.1获取地址信息
    address_id = None
    delivery_address = ''
    # 从前端表单获取：用户手动选择的地址
    if request.method == 'POST':
        address_id = request.form.get('address_id')
        delivery_address = request.form.get('delivery_address', '').strip()
    # 如果用户没手动选地址 → 自动用【默认地址】
    if not address_id and not delivery_address:
        default_addr = g.db.execute("""
            SELECT address_id, receiver_name, receiver_phone, province, city, district, street, detail_address
            FROM addresses WHERE user_id = ? AND is_default = 1
        """, (user_id,)).fetchone()
        if default_addr:
            address_id = default_addr[0]
            # 拼接完整地址：姓名+电话+省市区街道
            addr_parts = []
            if default_addr[3]: addr_parts.append(default_addr[3])
            if default_addr[4]: addr_parts.append(default_addr[4])
            if default_addr[5]: addr_parts.append(default_addr[5])
            if default_addr[6]: addr_parts.append(default_addr[6])
            if default_addr[7]: addr_parts.append(default_addr[7])
            delivery_address = f"{default_addr[1]} {default_addr[2]} {' '.join(addr_parts)}"
    # 还是没有地址 → 强制跳去添加地址
    if not address_id and not delivery_address:
        flash('请先添加收货地址', 'warning')
        return redirect(url_for('addresses.addresses_page'))
    # 再次检查购物车空不空
    if not cart:
        flash("您的购物车是空的，无法下单。", "warning")
        return redirect(url_for('cart.cart'))
    
    # 3.2 账号校验：必须完成实名认证才能下单
    user_status = g.db.execute("SELECT user_status FROM user WHERE user_id = ?", (user_id,)).fetchone()
    if not user_status or user_status[0] != 'approved':
        flash('您的账号尚未通过实名认证，无法下单。请先完成实名认证。', 'warning')
        return redirect(url_for('user_center.user_center'))
    
    try:
        order_ids = []  # 保存创建的订单ID
        # 为购物车中的每一种商品创建一个订单记录
        for cart_key, item in cart.items():
            #  解析商品ID（兼容普通商品 + 带规格的商品：123 → 123_红色）
            product_id = item.get('product_id')
            if not product_id:
                # 如果item中没有product_id，尝试从cart_key中提取
                try:
                    if '_' in str(cart_key):
                        product_id = int(str(cart_key).split('_')[0])
                    else:
                        product_id = int(cart_key)
                except:
                    continue  # 如果无法解析product_id，跳过这个商品

            # SQL：插入订单到数据库
            sql_insert = '''
               INSERT INTO orders (user_id, produce_id, purchase_date, quantity, total_amount, address_id, delivery_address)
               VALUES (?, ?, ?, ?, ?, ?, ?) 
            '''
            # 下单时间
            purchase_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            # 计算商品小计（原价）
            item_subtotal = float(item.get('quantity', 1)) * float(item.get('price', 0))
            # 应用促销折扣（满1000元打7.5折）
            discount_threshold = 1000.0
            discount_rate = 0.75
            cart_total = sum(float(item.get('quantity', 1)) * float(item.get('price', 0)) for item in cart.values())
            
            if cart_total >= discount_threshold:
                discount_ratio = discount_rate
                total_amount = item_subtotal * discount_ratio# 打折后的价格
            else:
                total_amount = item_subtotal# 不满足，原价

            # 执行插入订单
            cursor = g.db.execute(sql_insert, [user_id, product_id, purchase_date, item.get('quantity', 1), 
                                              total_amount, address_id, delivery_address])
            order_ids.append(cursor.lastrowid)
        # 没生成任何订单 →跳转到购物车页
        if not order_ids:
            flash("无法创建订单，请检查购物车中的商品。", "error")
            return redirect(url_for('cart.cart'))
        g.db.commit()

        # 保存订单ID到session，用于订单成功页面显示
        session['recent_order_ids'] = order_ids # 把订单号存起来，给成功页显示
        session.pop('cart', None)  # 清空购物车
        session.modified = True

        flash("支付成功！您的订单已生成。", "success")
        # 跳转到订单成功页面
        return redirect(url_for('orders.order_success')) # 跳转到订单成功页面
    except Exception as e:
        g.db.rollback()
        import traceback
        error_msg = str(e)
        print(f"结账错误: {error_msg}")
        print(traceback.format_exc())
        flash(f"处理订单时发生错误: {error_msg}", "error")
        return redirect(url_for('cart.cart'))

