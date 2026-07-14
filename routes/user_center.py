from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session, g
import os
import uuid

# 创建Blueprint
user_center_bp = Blueprint('user_center', __name__)

# 用户中心页面
#从数据库中获取用户的基本信息、收藏的商品列表和历史订单、获取未读信息（包含收获地址）给前端
@user_center_bp.route('/user_center')
def user_center():
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))

    user_id = session['user_id']

    # 1. 获取用户信息（包括状态）
    user_info_cursor = g.db.execute("SELECT USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, avatar_url, COALESCE(user_status, 'pending') as status FROM user WHERE user_id = ?", (user_id,))
    user_info = user_info_cursor.fetchone()
    if not user_info:
        flash("未找到用户信息", "error")
        return redirect(url_for('auth.login_page'))
    
    user_data = {
        'username': user_info[0],
        'real_name': user_info[1],
        'email': user_info[2],
        'phone': user_info[3],
        'avatar_url': user_info[4],
        'status': user_info[5]
    }
    
    # 获取未读消息数量
    unread_count = g.db.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,)).fetchone()[0]
    
    # 获取用户的消息通知（最近10条）
    notifications_list = g.db.execute("""
        SELECT notification_id, notification_type, title, content, is_read, created_at, related_id
        FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT 10
    """, (user_id,)).fetchall()
    
    notifications_data = []
    for row in notifications_list:
        notifications_data.append({
            'notification_id': row[0],
            'notification_type': row[1],
            'title': row[2],
            'content': row[3],
            'is_read': row[4],
            'created_at': row[5],
            'related_id': row[6]
        })
    
    # 2. 获取用户收藏的商品，
    # sql查询：从「商品表」和「收藏表」里，找出当前登录用户收藏过的所有商品，并返回商品的 ID、名称、价格、图片。
    favorites_query = """
        SELECT p.produce_id, p.produce_name, p.produce_price, p.produce_image
        FROM produce p
        JOIN favorites f ON p.produce_id = f.product_id
        WHERE f.user_id = ?
    """
    favorites_s = g.db.execute(favorites_query, (user_id,))
    
    favorite_products = []
    for row in favorites_s.fetchall():
        favorite_products.append({
            'produce_id': row[0],
            'produce_name': row[1],
            'produce_price': row[2],
            'produce_image': row[3]
        })

    # 3. 获取用户历史订单（包含收货地址信息）
    orders_query = """
        SELECT o.orders_id, o.purchase_date, o.quantity, o.total_amount,
               o.delivery_address, o.address_id,
               p.produce_name, p.produce_price, p.produce_image
        FROM orders o
        JOIN produce p ON o.produce_id = p.produce_id
        WHERE o.user_id = ?
        ORDER BY o.purchase_date DESC
    """
    orders_s = g.db.execute(orders_query, (user_id,))
    order_history = []
    for row in orders_s.fetchall():
        order_info = {
            'order_id': row[0],
            'date': row[1],
            'quantity': row[2],
            'total': row[3],
            'delivery_address': row[4] if row[4] else '未填写地址',
            'address_id': row[5],
            'product_name': row[6],
            'product_price': row[7],
            'product_image': row[8]
        }
        
        # 如果有address_id，获取收货人信息
        if row[5]:
            addr_info = g.db.execute("""
                SELECT receiver_name, receiver_phone 
                FROM addresses 
                WHERE address_id = ?
            """, (row[5],)).fetchone()
            if addr_info:
                order_info['receiver_name'] = addr_info[0]
                order_info['receiver_phone'] = addr_info[1]
            else:
                order_info['receiver_name'] = '未知'
                order_info['receiver_phone'] = '未知'
        else:
            order_info['receiver_name'] = '未知'
            order_info['receiver_phone'] = '未知'
        
        order_history.append(order_info)

    return render_template('user_center.html', 
                         user=user_data, 
                         favorites=favorite_products, 
                         orders=order_history, 
                         unread_count=unread_count,
                         notifications=notifications_data)

# 上传用户头像
@user_center_bp.route('/upload_avatar', methods=['POST'])
def upload_avatar():
    """
    处理用户上传头像的请求。
    需要用户登录。
    它会保存上传的图片文件，并更新数据库中用户的头像URL。
    """
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']

    # 1) request.files 必须包含 'avatar'
    if 'avatar' not in request.files:
        flash('没有文件部分', 'error')
        return redirect(url_for('user_center.user_center'))
        
    file = request.files['avatar']
    
    if file.filename == '':
        return redirect(url_for('user_center.user_center'))

    if file:
        # 2) 生成唯一的文件名以避免冲突（UUID + 原扩展名）
        _, f_ext = os.path.splitext(file.filename)
        filename = str(uuid.uuid4()) + f_ext
        avatars_folder = os.path.join('static/uploads', 'avatars')
        file_path = os.path.join(avatars_folder, filename)
        
        # 确保 'avatars' 子目录存在
        os.makedirs(avatars_folder, exist_ok=True)

        # 3) 保存文件到服务器
        file.save(file_path)

        # 4) 生成可用于 Web 访问的相对路径（拼接到 static 下）
        avatar_url = os.path.join('uploads/avatars', filename).replace('\\', '/')

        try:
            # 更新数据库中的头像URL
            g.db.execute("UPDATE user SET avatar_url = ? WHERE user_id = ?", (avatar_url, user_id))
            g.db.commit()
            flash('头像更新成功!', 'success')
        except Exception as e:
            g.db.rollback()
            flash(f'更新头像失败: {str(e)}', 'error')

    return redirect(url_for('user_center.user_center'))

# 切换收藏状态 (添加/取消收藏)
@user_center_bp.route('/toggle_favorite/<int:product_id>', methods=['POST'])
def toggle_favorite(product_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '请先登录', 'need_login': True}), 401
    user_id = session['user_id']
    
    # 检查商品是否已经被收藏
    is_favorited_query = "SELECT favorite_id FROM favorites WHERE user_id = ? AND product_id = ?"
    result = g.db.execute(is_favorited_query, (user_id, product_id)).fetchone()

    try:
        if result:
            # 如果已收藏，则执行取消收藏操作，result[0]就是收藏的ID
            g.db.execute("DELETE FROM favorites WHERE favorite_id = ?", (result[0],))
            g.db.commit()
            # 取消收藏成功，现在是未收藏状态
            return jsonify({'success': True, 'favorited': False})
        else:
            # 如果未收藏，则执行添加收藏操作
            g.db.execute("INSERT INTO favorites (user_id, product_id) VALUES (?, ?)", (user_id, product_id))
            g.db.commit()
            return jsonify({'success': True, 'favorited': True})
    except Exception as e:
        g.db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# 修改密码
@user_center_bp.route('/change_password', methods=['POST'])
def change_password():
    """
    处理用户修改密码的请求。
    需要用户登录。
    它会验证当前密码，如果正确，则更新为新密码。
    """
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))

    user_id = session['user_id']
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')

    # 简单的前端验证
    if not all([current_password, new_password, confirm_password]):
        flash("所有字段都必须填写。", "error")
        return redirect(url_for('user_center.user_center'))

    if new_password != confirm_password:
        flash("新密码和确认密码不匹配。", "error")
        return redirect(url_for('user_center.user_center'))

    # 从数据库获取当前密码进行验证
    user_cursor = g.db.execute("SELECT USER_PWD FROM user WHERE user_id = ?", (user_id,))
    user = user_cursor.fetchone()

    if user and user[0] == current_password:
        # 如果当前密码正确，则更新密码
        try:
            g.db.execute("UPDATE user SET USER_PWD = ? WHERE user_id = ?", (new_password, user_id))
            g.db.commit()
            flash("密码修改成功！", "success")
        except Exception as e:
            g.db.rollback()
            flash(f"修改密码时发生错误: {str(e)}", "error")
    else:
        flash("当前密码不正确。", "error")
    
    return redirect(url_for('user_center.user_center'))

# 处理用户编辑个人信息的请求
@user_center_bp.route('/edit_profile', methods=['POST'])
def edit_profile():
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    user_id = session['user_id']
    username = request.form.get('username')
    real_name = request.form.get('real_name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    if not all([username, real_name, email, phone]):
        flash('所有字段都必须填写', 'error')
        return redirect(url_for('user_center.user_center'))
    try:
        g.db.execute("UPDATE user SET USER_NAME=?, USER_REAL_NAME=?, USER_EMAIL=?, MUSER_PHONE=? WHERE user_id=?", (username, real_name, email, phone, user_id))
        g.db.commit()
        session['user_name'] = username
        flash('个人信息修改成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'个人信息修改失败: {str(e)}', 'error')
    return redirect(url_for('user_center.user_center'))

# 查看消息通知
@user_center_bp.route('/notifications')
def notifications():
    """
    查看用户的消息通知
    """
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']
    
    # 获取用户信息
    user_info_cursor = g.db.execute("SELECT USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, avatar_url, COALESCE(user_status, 'pending') as status FROM user WHERE user_id = ?", (user_id,))
    user_info = user_info_cursor.fetchone()
    if not user_info:
        flash("未找到用户信息", "error")
        return redirect(url_for('auth.login_page'))
    
    user_data = {
        'username': user_info[0],
        'real_name': user_info[1],
        'email': user_info[2],
        'phone': user_info[3],
        'avatar_url': user_info[4],
        'status': user_info[5]
    }
    
    # 获取未读消息数量
    unread_count = g.db.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,)).fetchone()[0]
    
    # 获取所有通知
    notifications_list = g.db.execute("""
        SELECT notification_id, notification_type, title, content, is_read, created_at, related_id
        FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT 50
    """, (user_id,)).fetchall()
    
    notifications_data = []
    for row in notifications_list:
        notifications_data.append({
            'notification_id': row[0],
            'notification_type': row[1],
            'title': row[2],
            'content': row[3],
            'is_read': row[4],
            'created_at': row[5],
            'related_id': row[6]
        })
    
    return render_template('user_center.html', 
                         user=user_data, 
                         notifications=notifications_data, 
                         unread_count=unread_count,
                         active_page='notifications')

# 标记通知为已读
@user_center_bp.route('/mark_notification_read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    """
    标记通知为已读
    """
    if 'user_id' not in session:
        return jsonify({'success': False}), 401

    user_id = session['user_id']

    try:
        g.db.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE notification_id = ? AND user_id = ?
        """, (notification_id, user_id))
        g.db.commit()
        return jsonify({'success': True})
    except Exception as e:
        g.db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# 用户重新提交实名认证审核
@user_center_bp.route('/resubmit_user_audit', methods=['POST'])
def resubmit_user_audit():
    """
    用户重新提交实名认证审核申请
    当实名认证审核被拒绝后，允许用户修改资料后重新提交审核
    """
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))

    user_id = session['user_id']

    try:
        current_status = g.db.execute("""
            SELECT user_status FROM user WHERE user_id = ?
        """, (user_id,)).fetchone()

        if not current_status:
            flash('用户不存在', 'error')
            return redirect(url_for('user_center.user_center'))

        status = current_status[0]
        if status != 'rejected':
            flash('只有审核被拒绝后才能重新提交申请', 'warning')
            return redirect(url_for('user_center.user_center'))

        g.db.execute("""
            UPDATE user
            SET user_status = 'pending'
            WHERE user_id = ?
        """, (user_id,))

        g.db.execute("""
            INSERT INTO audit_records (audit_type, target_id, auditor_id, audit_result, audit_reason)
            VALUES (?, ?, ?, ?, ?)
        """, ('user', user_id, user_id, 'pending', '用户重新提交实名认证审核申请'))

        g.db.commit()
        flash('已重新提交实名认证审核申请，请等待管理员审核', 'success')

    except Exception as e:
        g.db.rollback()
        flash(f'重新提交申请失败: {str(e)}', 'error')

    return redirect(url_for('user_center.user_center'))

