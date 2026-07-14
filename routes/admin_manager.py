from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
from routes.common import manager_required
# 创建Blueprint
admin_manager_bp = Blueprint('admin_manager', __name__)

# 辅助函数：发送通知
# 这是一个【通用工具】，任何地方需要发消息提醒，都可以调用它（接收用户的id，通知类型、标题、通知内容、关联id（可选，不传也可以）））
def send_notification(user_id, notification_type, title, content, related_id=None):
    """发送站内信通知"""
    try:
        # 往数据库的【通知表】里插入一条新消息
        g.db.execute("""
            INSERT INTO notifications (user_id, notification_type, title, content, related_id)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, notification_type, title, content, related_id))
        g.db.commit()
    except Exception as e:
        print(f"发送通知失败: {str(e)}")

# 辅助函数：创建审核记录
# 这是一个通用工具，只要系统里有【审核操作】，就调用它记一笔账
def create_audit_record(audit_type, target_id, auditor_id, audit_result, audit_reason=None):
    # 往【审核记录表】里插入一条审核日志
    try:
        g.db.execute("""
            INSERT INTO audit_records (audit_type, target_id, auditor_id, audit_result, audit_reason)
            VALUES (?, ?, ?, ?, ?)
        """, (audit_type, target_id, auditor_id, audit_result, audit_reason))
        g.db.commit() # 保存记录
        # 返回刚创建的这条审核记录的ID（方便后续查找）
        # last_insert_rowid() 内置函数，只返回 ID 这一个值，没有[1]
        return g.db.execute("SELECT last_insert_rowid()").fetchone()[0]
    except Exception as e:
        print(f"创建审核记录失败: {str(e)}")
        return None

# 管理员仪表板
#将待审核商家数量、待审核商品数量、待审核用户数量给前端
@admin_manager_bp.route("/admin_dashboard")
@manager_required # 只有【管理员】能访问，普通商家/用户进不来
def dashboard():
    """
    管理员仪表板，显示待审核项目统计
    """
    # 统计待审核的商家数量
    # 1. 统计：待审核的商家数量
    pending_merchants = g.db.execute("""
        SELECT COUNT(*) FROM user 
        WHERE USER_NAME = 'admin' AND (merchant_status IS NULL OR merchant_status = 'pending')
    """).fetchone()[0]
    
    # 2. 统计：待审核的商品数量
    pending_products = g.db.execute("""
        SELECT COUNT(*) FROM produce 
        WHERE audit_status = 'pending' OR audit_status IS NULL
    """).fetchone()[0]
    
    # 3. 统计：待审核的普通用户数量
    pending_users = g.db.execute("""
        SELECT COUNT(*) FROM user 
        WHERE USER_NAME != 'admin' AND USER_NAME != 'admin1' 
        AND (user_status = 'pending' OR user_status IS NULL)
    """).fetchone()[0]
    
    return render_template('admin_manager.html', 
                         pending_merchants=pending_merchants,
                         pending_products=pending_products,
                         pending_users=pending_users,
                         active_page='dashboard')

# 商家资质审核
#把商家信息发给前端
@admin_manager_bp.route("/merchant_audit")
@manager_required
def merchant_audit():
    # 1. 查询数据库：获取【所有商家账号】的完整信息
    # COALESCE(merchant_status, 'pending')：如果审核状态为空，自动设为「待审核」
    merchants = g.db.execute("""
        SELECT user_id, USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, USER_GENDER,
               COALESCE(merchant_status, 'pending') as status
        FROM user 
        WHERE USER_NAME = 'admin'
    """).fetchall()

    merchant_list = []
    for row in merchants:
        merchant_list.append({
            'user_id': row[0],
            'username': row[1],
            'real_name': row[2],
            'email': row[3],
            'phone': row[4],
            'gender': row[5],
            'status': row[6]
        })
    
    return render_template('admin_manager.html', 
                         merchants=merchant_list,
                         active_page='merchant_audit')

# 审核商家资质 - 通过
@admin_manager_bp.route("/approve_merchant/<int:user_id>", methods=['POST'])
@manager_required
def approve_merchant(user_id):
    """
    批准商家资质
    审核通过时更新状态为 'active'，并发送通知
    """
    try:
        g.db.execute("""
            UPDATE user    
            SET merchant_status = 'active'
            WHERE user_id = ?
        """, (user_id,))

        notification_content = f"""
            恭喜！您的商家资质审核已通过！

                您现在可以：
                - 登录商家管理系统
                - 添加和管理商品
                - 查看和处理订单
                - 使用数据统计功能

               如有疑问，请联系管理员：admin1@example.com
        """
        # 4. 调用之前写的【发送通知函数】，（接收用户的id，通知类型、标题、通知内容、关联id（可选，不传也可以）））
        send_notification(user_id, 'audit_approved', '商家资质审核通过', notification_content)

        # 5. 给管理员页面提示：操作成功
        flash('商家资质审核通过，已通知商家', 'success')
        g.db.commit()
    except Exception as e:
        g.db.rollback()
        flash(f'审核失败: {str(e)}', 'error')

    # 7. 操作完成后，跳回【商家资质审核列表页】
    return redirect(url_for('admin_manager.merchant_audit'))


@admin_manager_bp.route("/reject_merchant/<int:user_id>", methods=['POST'])
@manager_required
def reject_merchant(user_id):
    # 1. 获取管理员填写的【拒绝原因】，去掉空格
    try:
        reason = request.form.get('reason', '').strip()
        # 如果没填拒绝原因，条找到管理员审核界面
        if not reason:
            flash('请填写拒绝原因', 'error')
            return redirect(url_for('admin_manager.merchant_audit'))
        # 3. 获取当前操作的【管理员ID】（谁审核的）
        auditor_id = session.get('user_id')

        # ---------------- 核心操作1：修改商家状态 ----------------
        # 把商家的审核状态改为 rejected（拒绝）
        g.db.execute("""
            UPDATE user 
            SET merchant_status = 'rejected'
            WHERE user_id = ?
        """, (user_id,))

        # ---------------- 核心操作2：创建审核记录 ------------
        # 2. 创建审核记录（审核类型：商家，被审核的商家ID， 审核人（管理员）， 审核结果：拒绝，拒绝原因）
        audit_id = create_audit_record('merchant', user_id, auditor_id, 'rejected', reason)

        # ---------------- 核心操作3：准备并发送通知 ----------------
        # 编写给商家的拒绝通知内容（带原因+修改方法）
        notification_content = f"""很抱歉，您的商家资质审核未通过。

        拒绝原因：{reason}

        请根据以上原因进行修改后重新提交审核。

        修改入口：登录商家管理系统，在"商家资质"页面重新提交资料。

        如有疑问，请联系管理员：admin1@example.com"""

        # 调用发送通知函数，给商家发站内信
        try:
            send_notification(user_id, 'audit_rejected', '商家资质审核未通过', notification_content, audit_id)
            # 给管理员提示：操作成功
            flash(f'商家资质审核未通过，已通知商家。原因: {reason}', 'warning')
        except Exception as e:
            # 如果通知发送失败，也提示管理员
            flash(f'商家资质审核未通过，但发送通知失败: {str(e)}。原因: {reason}', 'warning')
            # 保存所有数据库修改
        g.db.commit()
    except Exception as e:
        g.db.rollback()
        flash(f'审核失败: {str(e)}', 'error')

    # 操作完成，跳回【商家资质审核列表】
    return redirect(url_for('admin_manager.merchant_audit'))

# 商品审核
#将商品列表传给前端
@admin_manager_bp.route("/product_audit")
@manager_required
def product_audit():
    # 查询数据库，获取【所有商品+对应分类名称】
    products = g.db.execute("""
        SELECT p.produce_id, p.produce_name, p.produce_price, 
               p.produce_image, p.produce_description, c.category_name,
               COALESCE(p.audit_status, 'pending') as status
        FROM produce p
        LEFT JOIN categories c ON p.category_id = c.category_id
        ORDER BY p.produce_id DESC
    """).fetchall()

    #数据整理：把数据库的原始元组 → 转换成前端好用的字典格式
    product_list = []
    for row in products:
        product_list.append({
            'produce_id': row[0],
            'produce_name': row[1],
            'produce_price': row[2],
            'produce_image': row[3],
            'produce_description': row[4],
            'category_name': row[5] or '未分类',
            'status': row[6]
        })
    # 4. 把商品数据传给前端页面，点亮左侧【商品审核】菜单
    return render_template('admin_manager.html', 
                         products=product_list,
                         active_page='product_audit')

# 审核商品 - 通过
@admin_manager_bp.route("/approve_product/<int:product_id>", methods=['POST'])
@manager_required
def approve_product(product_id):
    """
    批准商品
    审核通过时不发送通知，只更新商品状态为上架销售
    商品自动同步到用户端菜单
    """
    try:
        # 1. 先查询这个商品是否存在（防止商品被删除了还审核）
        product_info = g.db.execute("""
            SELECT produce_name FROM produce WHERE produce_id = ?
        """, (product_id,)).fetchone()

        # 如果商品不存在，给管理员提示错误，返回审核列表
        if not product_info:
            flash('商品不存在', 'error')
            return redirect(url_for('admin_manager.product_audit'))

        # ---------------- 修改商品审核状态 ----------------
        # 更新商品表，把审核状态改为 approved（审核通过/已上架）
        g.db.execute("""
            UPDATE produce 
            SET audit_status = 'approved'
            WHERE produce_id = ?
        """, (product_id,))

        # 2. 给管理员页面提示：操作成功
        flash('商品审核通过，已上架销售', 'success')
        # 3 保存数据库的修改
        g.db.commit()
        # 如果操作出错（比如数据库异常）
    except Exception as e:
        g.db.rollback()  # 撤销所有修改，保证数据安全
        flash(f'审核失败: {str(e)}', 'error') # 提示管理员失败原因
    # 5. 操作完成后，跳回【商品审核列表页】
    return redirect(url_for('admin_manager.product_audit'))

# 拒绝商品
@admin_manager_bp.route("/reject_product/<int:product_id>", methods=['POST'])
@manager_required
def reject_product(product_id):# product_id = 被拒绝的商品ID

    try:
        # 1. 获取管理员填写的【拒绝原因】，去掉多余空格
        reason = request.form.get('reason', '').strip()
        # 强制校验：必须填写拒绝原因，否则报错返回
        if not reason:
            flash('请填写拒绝原因', 'error')
            return redirect(url_for('admin_manager.product_audit'))

        # 3. 获取当前操作的【管理员ID】（谁审核的）
        auditor_id = session.get('user_id')
        
        # 4. 校验商品是否存在：查询商品名称
        product_info = g.db.execute("""
            SELECT produce_name FROM produce WHERE produce_id = ?
        """, (product_id,)).fetchone()

        # 如果商品不存在，提示错误并返回
        if not product_info:
            flash('商品不存在', 'error')
            return redirect(url_for('admin_manager.product_audit'))

        # ---------------- 核心操作1：修改商品状态为拒绝 ----------------
        # 1. 更新商品状态为拒绝
        g.db.execute("""
            UPDATE produce 
            SET audit_status = 'rejected'
            WHERE produce_id = ?
        """, (product_id,))

        # ---------------- 核心操作2：创建审核记录（留痕） ----------------
        # 调用你之前学的辅助函数，记录这次拒绝操作
        audit_id = create_audit_record('product', product_id, auditor_id, 'rejected', reason)

        # ---------------- 核心操作3：查找商家并发送通知 ----------------
        # 查询所有【正常营业/待审核】的商家账号
        merchants = g.db.execute("SELECT user_id FROM user WHERE merchant_status = 'active' OR USER_NAME = 'admin'").fetchall()
        # 兜底：如果没找到，就只查标记为admin的商家
        if not merchants:
            # 如果没有找到商家，尝试查找所有可能的商家用户
            merchants = g.db.execute("SELECT user_id FROM user WHERE USER_NAME = 'admin'").fetchall()

        # 编写给商家的通知内容（含商品名、拒绝原因、修改方法）
        notification_content = f"""
        很抱歉，您的商品"{product_info[0]}"审核未通过。
        
        拒绝原因：{reason}
        
        请根据以上原因进行修改后重新提交审核。
        
        修改入口：登录商家管理系统，在"产品信息"页面编辑该商品后重新提交。
        
        如有疑问，请联系管理员：admin1@example.com
        """

        # 遍历所有商家，逐个发送站内信通知
        for merchant in merchants:
            send_notification(merchant[0], 'audit_rejected', '商品审核未通过', notification_content, audit_id)

        # 给管理员提示：操作成功
        flash(f'商品审核未通过，已通知商家。原因: {reason}', 'warning')
        # 保存所有数据库修改
        g.db.commit()
    except Exception as e:
        g.db.rollback()
        flash(f'审核失败: {str(e)}', 'error')

    # 操作完成，跳回【商品审核列表页】
    return redirect(url_for('admin_manager.product_audit'))

# 用户信息审核
@admin_manager_bp.route("/user_audit")
@manager_required
def user_audit():
    """用户信息审核页面，显示所有用户信息（不包括商家和管理员）"""
    #1. 查询数据库：获取【所有普通用户】的信息
    users = g.db.execute("""
        SELECT user_id, USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, USER_GENDER, avatar_url,
               COALESCE(user_status, 'pending') as status
        FROM user 
        WHERE USER_NAME != 'admin' AND USER_NAME != 'admin1'
        ORDER BY user_id DESC
    """).fetchall()# 获取所有普通用户数据

    # 2. 整理数据：把数据库的原始数据 → 转换成前端好用的格式
    user_list = []
    for row in users:
        user_list.append({
            'user_id': row[0],
            'username': row[1],
            'real_name': row[2],
            'email': row[3],
            'phone': row[4],
            'gender': '男' if row[5] == '1' else '女' if row[5] == '0' else '未知',# 性别转换：数字转文字（1=男，0=女，其他=未知）
            'avatar_url': row[6],
            'status': row[7]
        })
    # 4. 把用户数据传给前端页面，点亮左侧【用户审核】菜单
    return render_template('admin_manager.html', 
                         users=user_list,
                         active_page='user_audit')

# 审核用户信息 - 通过
@admin_manager_bp.route("/approve_user/<int:user_id>", methods=['POST'])
@manager_required
def approve_user(user_id):
    """
    批准用户信息
    审核通过时更新状态为approved，不发送通知，不创建审核记录
    注意：前端不显示"已认证"状态，但管理员可以看到审核状态变化
    """
    try:
        # 更新用户状态为已审核通过（但不发送通知，前端也不显示"已认证"）
        g.db.execute("""
            UPDATE user 
            SET user_status = 'approved'
            WHERE user_id = ?
        """, (user_id,))
        g.db.commit()
        g.db.commit()
        flash('用户信息审核通过', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'审核失败: {str(e)}', 'error')
    
    return redirect(url_for('admin_manager.user_audit'))

# 拒绝用户信息
@admin_manager_bp.route("/reject_user/<int:user_id>", methods=['POST'])
@manager_required
def reject_user(user_id): # user_id = 被拒绝的普通用户ID
    # 1. 获取管理员填写的【拒绝原因】，清除多余空格
    try:
        reason = request.form.get('reason', '').strip()
        # 强制校验：必须填原因，不填就返回
        if not reason:
            flash('请填写拒绝原因', 'error')
            return redirect(url_for('admin_manager.user_audit'))

        # 2. 获取当前操作的【管理员ID】
        auditor_id = session.get('user_id')

        # ---------------- 核心1：修改用户状态为拒绝 ----------------
        g.db.execute("""
            UPDATE user 
            SET user_status = 'rejected' 
            WHERE user_id = ?
        """, (user_id,))

        # ---------------- 核心2：创建审核记录（留痕） ----------------
        # 调用通用函数，记录这次用户审核拒绝操作
        audit_id = create_audit_record('user', user_id, auditor_id, 'rejected', reason)
        
        # ---------------- 核心3：发送通知给用户 ----------------
        user_info = g.db.execute("SELECT USER_NAME, USER_REAL_NAME FROM user WHERE user_id = ?", (user_id,)).fetchone()
        user_name = user_info[1] if user_info else '用户'

        # 编写通知内容：告诉用户审核失败+原因+修改方法
        notification_content = f"""
        很抱歉，您的实名认证审核未通过。
        
        拒绝原因：{reason}
        
        请根据以上原因进行修改后重新提交审核。
        
        修改入口：登录个人中心，在"个人信息"页面重新提交实名认证资料。
        
        如有疑问，请联系管理员：admin1@example.com
        """

        # 调用通知函数，给用户发站内信
        send_notification(user_id, 'audit_rejected', '实名认证审核未通过', notification_content, audit_id)
        # 给管理员提示：操作成功
        flash(f'用户信息审核未通过，已通知用户。原因: {reason}', 'warning')
        g.db.commit()
    # 异常处理：操作失败 → 撤销所有修改，保证数据安全
    except Exception as e:
        g.db.rollback()
        flash(f'审核失败: {str(e)}', 'error')
    # 操作完成，跳回【用户审核列表】
    return redirect(url_for('admin_manager.user_audit'))

# 与商家交互 - 查看商家列表
@admin_manager_bp.route("/merchant_interaction")
@manager_required
def merchant_interaction():
    # 查询数据库：拿出【所有商家】的信息
    merchants = g.db.execute("""
        SELECT user_id, USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE,
               COALESCE(merchant_status, 'pending') as status
        FROM user 
        WHERE USER_NAME = 'admin'
    """).fetchall()

    # 3. 循环处理每一个商家，补充统计数据
    merchant_list = []
    for row in merchants:
        # 获取商家的商品数量
        product_count = g.db.execute("SELECT COUNT(*) FROM produce").fetchone()[0]
        
        # 获取商家的订单数量
        order_count = g.db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

        # 把数据整理成前端能用的格式
        merchant_list.append({
            'user_id': row[0],
            'username': row[1],
            'real_name': row[2],
            'email': row[3],
            'phone': row[4],
            'status': row[5],
            'product_count': product_count,# 商品总数
            'order_count': order_count   # 订单总数
        })
    # 4. 把数据传给页面，点亮左侧「商家交互」菜单
    return render_template('admin_manager.html', 
                         merchants=merchant_list,
                         active_page='merchant_interaction')

# 查看审核记录
@admin_manager_bp.route("/audit_records")
@manager_required
def audit_records():
    # 2. 获取筛选类型（前端传过来的）
    # 默认查看全部记录，也可以筛选：merchant(商家) / product(商品) / user(用户)
    audit_type = request.args.get('type', 'all')

    # 3. 根据筛选条件查询数据库
    if audit_type == 'all':
        # 情况1：查【全部审核记录】
        records = g.db.execute("""
            SELECT ar.audit_id, ar.audit_type, ar.target_id, ar.audit_result, 
                   ar.audit_reason, ar.audit_time, u.USER_NAME as auditor_name
            FROM audit_records ar
            LEFT JOIN user u ON ar.auditor_id = u.user_id
            ORDER BY ar.audit_time DESC
            LIMIT 100
        """).fetchall()
    else:
        # 情况2：按【指定类型】筛选记录（只看商家/只看商品/只看用户）
        records = g.db.execute("""
            SELECT ar.audit_id, ar.audit_type, ar.target_id, ar.audit_result, 
                   ar.audit_reason, ar.audit_time, u.USER_NAME as auditor_name
            FROM audit_records ar
            LEFT JOIN user u ON ar.auditor_id = u.user_id
            WHERE ar.audit_type = ?
            ORDER BY ar.audit_time DESC
            LIMIT 100
        """, (audit_type,)).fetchall()

    # 4. 整理数据：把数据库的原始数据 → 转换成前端页面能用的格式
    record_list = []
    for row in records:
        record_list.append({
            'audit_id': row[0],
            'audit_type': row[1],
            'target_id': row[2],
            'audit_result': row[3],
            'audit_reason': row[4],
            'audit_time': row[5],
            'auditor_name': row[6]
        })
    # 5. 把审核记录数据传给前端页面
    # 点亮左侧【审核记录】菜单
    return render_template('admin_manager.html',
                         audit_records=record_list,
                         active_page='audit_records', # 审核记录列表
                         audit_type=audit_type) # 当前筛选的类型
