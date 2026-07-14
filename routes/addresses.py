"""
地址管理相关路由
包含地址列表、添加、编辑、删除、设置默认地址等功能
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g

# 创建Blueprint
addresses_bp = Blueprint('addresses', __name__)

# 地址管理页面
@addresses_bp.route("/addresses")
def addresses_page():
    """
    显示地址管理页面
    """
    if 'user_id' not in session:
        flash('请先登录', 'warning')
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']
    
    # 获取用户的所有地址
    addresses_cursor = g.db.execute("""
        SELECT address_id, receiver_name, receiver_phone, province, city, district, 
               street, detail_address, is_default, created_at
        FROM addresses 
        WHERE user_id = ?
        ORDER BY is_default DESC, created_at DESC
    """, (user_id,))
    
    addresses = []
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
            'is_default': row[8],
            'created_at': row[9]
        }
        # 构建完整地址字符串
        address_parts = []
        if row[3]: address_parts.append(row[3])
        if row[4]: address_parts.append(row[4])
        if row[5]: address_parts.append(row[5])
        if row[6]: address_parts.append(row[6])
        if row[7]: address_parts.append(row[7])
        address['full_address'] = ' '.join(address_parts)
        addresses.append(address)
    
    return render_template('addresses.html', addresses=addresses)

# 添加地址
@addresses_bp.route("/add_address", methods=['POST'])
def add_address():
    # 1. 登录校验：必须登录才能添加地址
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    # 2. 获取当前登录用户的ID
    user_id = session['user_id']
    # 3. 接收前端表单传过来的所有地址信息
    receiver_name = request.form.get('receiver_name', '').strip()
    receiver_phone = request.form.get('receiver_phone', '').strip()
    province = request.form.get('province', '').strip()
    city = request.form.get('city', '').strip()
    district = request.form.get('district', '').strip()
    street = request.form.get('street', '').strip()
    detail_address = request.form.get('detail_address', '').strip()
    is_default = request.form.get('is_default', '0') == '1'
    redirect_to = request.form.get('redirect_to', 'addresses_page')

    # 4. 校验必填项：姓名、电话、街道 必须填写，缺一不可
    if not all([receiver_name, receiver_phone, street]):
        flash('请填写完整的地址信息', 'error')
        # 从购物车来的 → 回购物车；否则 → 回地址管理页
        if redirect_to == 'cart':
            return redirect(url_for('cart.cart'))
        return redirect(url_for('addresses.addresses_page'))
    
    try:
        # 5. 如果用户勾选了「设为默认地址」
        # 先把这个用户**所有旧地址**的默认状态取消（只能有一个默认地址）
        if is_default:
            g.db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user_id,))
        # 6. 把新地址插入到数据库的 addresses 表中
        g.db.execute("""
            INSERT INTO addresses (user_id, receiver_name, receiver_phone, province, city, district, street, detail_address, is_default)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, receiver_name, receiver_phone, province, city, district, street, detail_address, 1 if is_default else 0))
        g.db.commit()
        flash('地址添加成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'地址添加失败: {str(e)}', 'error')

    # 8. 保存完成后跳转
    # 从购物车页面过来的 → 跳回购物车
    if redirect_to == 'cart':
        return redirect(url_for('cart.cart'))
    return redirect(url_for('addresses.addresses_page'))

# 编辑地址
@addresses_bp.route("/edit_address/<int:address_id>", methods=['POST'])
def edit_address(address_id):
    # 1. 登录校验：没登录不能编辑地址，直接跳登录页
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    # 获取当前登录用户的ID
    user_id = session['user_id']

    # 2.查数据库，验证这个地址**属于当前登录的用户**
    # 防止别人恶意修改你的地址
    addr_check = g.db.execute("SELECT user_id FROM addresses WHERE address_id = ?", (address_id,)).fetchone()
    # 如果地址不存在 / 地址不属于你 → 提示错误，返回地址页
    if not addr_check or addr_check[0] != user_id:
        flash('地址不存在或无权限', 'error')
        return redirect(url_for('addresses.addresses_page'))

    # 3. 获取前端表单传过来的【修改后的地址信息】
    receiver_name = request.form.get('receiver_name', '').strip()
    receiver_phone = request.form.get('receiver_phone', '').strip()
    province = request.form.get('province', '').strip()
    city = request.form.get('city', '').strip()
    district = request.form.get('district', '').strip()
    street = request.form.get('street', '').strip()
    detail_address = request.form.get('detail_address', '').strip()
    is_default = request.form.get('is_default', '0') == '1'

    # 4. 必填项校验：姓名、电话、街道必须填，缺一不可
    if not all([receiver_name, receiver_phone, street]):
        flash('请填写完整的地址信息', 'error')
        return redirect(url_for('addresses.addresses_page'))
    
    try:
        # 5. 如果勾选了「设为默认地址」
        # 先把用户**其他所有地址**的默认状态取消（保证只有1个默认地址）
        if is_default:
            g.db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ? AND address_id != ?", (user_id, address_id))

        # 6. 执行更新：把修改后的信息，更新到数据库的对应地址里
        g.db.execute("""
            UPDATE addresses 
            SET receiver_name = ?, receiver_phone = ?, province = ?, city = ?, district = ?, 
                street = ?, detail_address = ?, is_default = ?
            WHERE address_id = ? AND user_id = ?
        """, (receiver_name, receiver_phone, province, city, district, street, detail_address, 
              1 if is_default else 0, address_id, user_id))
        g.db.commit()
        flash('地址更新成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'地址更新失败: {str(e)}', 'error')
    # 8. 编辑完成，跳回地址管理页面
    return redirect(url_for('addresses.addresses_page'))

# 删除地址
@addresses_bp.route("/delete_address/<int:address_id>", methods=['POST'])
def delete_address(address_id):
    # 1. 登录校验：没登录不能删，直接跳登录页
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    user_id = session['user_id']

    # 2. 权限校验：验证这个地址是你自己的
    # 去数据库查这个地址的主人，如果不是当前用户 → 报错
    addr_check = g.db.execute("SELECT user_id FROM addresses WHERE address_id = ?", (address_id,)).fetchone()
    if not addr_check or addr_check[0] != user_id:
        flash('地址不存在或无权限', 'error')
        return redirect(url_for('addresses.addresses_page'))
    try:
        # 3. 执行删除：只删除「当前用户」的「这个地址」
        g.db.execute("DELETE FROM addresses WHERE address_id = ? AND user_id = ?", (address_id, user_id))
        g.db.commit()
        flash('地址删除成功', 'success')
    except Exception as e:
        g.db.rollback() # 删失败就回滚，不删了
        flash(f'地址删除失败: {str(e)}', 'error')
    # 4. 删除完成，跳回地址管理页
    return redirect(url_for('addresses.addresses_page'))

# 设置默认地址
@addresses_bp.route("/set_default_address/<int:address_id>", methods=['POST'])
def set_default_address(address_id):
    # 1. 登录校验：没登录不能设置
    if 'user_id' not in session:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))
    
    user_id = session['user_id']

    # 2. 权限校验：只能设置自己的地址
    addr_check = g.db.execute("SELECT user_id FROM addresses WHERE address_id = ?", (address_id,)).fetchone()
    if not addr_check or addr_check[0] != user_id:
        flash('地址不存在或无权限', 'error')
        return redirect(url_for('addresses.addresses_page'))
    
    try:
        # 3. 核心逻辑：
        # 第一步：先把用户**所有地址**的默认状态取消（全变成0）
        g.db.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user_id,))
        # 第二步：把当前选中的地址，设为默认（变成1）
        g.db.execute("UPDATE addresses SET is_default = 1 WHERE address_id = ? AND user_id = ?", (address_id, user_id))
        g.db.commit()
        flash('默认地址设置成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'设置失败: {str(e)}', 'error')
    # 4. 设置完成，跳回地址管理页
    return redirect(url_for('addresses.addresses_page'))

