"""
商家管理相关路由
包含用户管理、商品管理、订单管理、分类管理、统计图表等功能
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g, jsonify
from matplotlib.backends.backend_agg import FigureCanvasAgg
import matplotlib.pyplot as plt
import io
import base64
import jieba
from wordcloud import WordCloud
import os
import uuid
from routes.common import admin_required

# 注意：admin_required装饰器会重定向到login_page（在主文件中定义）
# 创建Blueprint
merchant_bp = Blueprint('merchant', __name__)

#-----------后台管理 - 用户信息展示-----------------------
#1、把用户id name phone、商家信息传给前端
@merchant_bp.route("/showuser", methods=['POST', 'GET'])
@admin_required  # 商家权限校验
def userlist():
    """
    商家后台：显示用户列表。
    """
    # 1. 获取当前登录商家的用户ID
    user_id = session.get('user_id')
    # 2. 查询数据库：当前商家的资质状态（active=已激活/pending=待审核/rejected=已拒绝
    merchant_status = g.db.execute("SELECT merchant_status FROM user WHERE user_id = ?", (user_id,)).fetchone()
    # 3. 查询当前商家自己的详细信息（用于页面展示：姓名、电话、审核状态）
    #COALESCE(字段A，备用值B)
    current_merchant = g.db.execute("""
        SELECT user_id, USER_NAME, USER_REAL_NAME, USER_EMAIL, MUSER_PHONE, 
               COALESCE(merchant_status, 'pending') as merchant_status
        FROM user 
        WHERE user_id = ?
    """, (user_id,)).fetchone()
    # 4. 把查询到的商家信息，封装成字典（方便前端页面调用）
    current_merchant_info = None
    if current_merchant:
        current_merchant_info = {
            'user_id': current_merchant[0],
            'username': current_merchant[1],
            'real_name': current_merchant[2],
            'email': current_merchant[3],
            'phone': current_merchant[4],
            'merchant_status': current_merchant[5]
        }

    # 5. 校验：如果商家资质未激活（不是active状态），弹出提示，功能受限
    if not merchant_status or merchant_status[0] != 'active':
        flash('您的商家资质尚未激活，部分功能受限。请等待管理员审核。', 'warning')

    # 6. 查询【所有普通用户】：排除超级管理员 admin、admin1
    sqluser = "select user_id, USER_NAME, MUSER_PHONE from user WHERE USER_NAME NOT IN ('admin', 'admin1')"
    c = g.db.execute(sqluser)

    # 7. 把数据库查询的用户数据，转换成字典列表（前端方便遍历）
    user = []
    for row in c.fetchall():
        d = dict(user_id=row[0], no=row[1], name=row[2]) 
        user.append(d)

    # 8. 渲染商家后台页面，传递数据：用户列表、商家自身信息、当前页面标识
    return render_template("merchantPage.html", user=user, 
                         current_merchant=current_merchant_info, active_page='resource')

#删除用户信息
@merchant_bp.route('/delete_user/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    try:
        g.db.execute("DELETE FROM user WHERE user_id=?", (user_id,))
        g.db.commit()
        flash('用户删除成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'用户删除失败: {str(e)}', 'error')
    # 删除完成后，跳回【用户信息列表页面】
    return redirect(url_for('merchant.userlist'))


# 1. 商家后台首页路由
@merchant_bp.route("/manager")
@admin_required
def manager_page():
    # 访问商家后台首页 /manager 时，自动跳转到【用户列表页面】
    return redirect(url_for('merchant.userlist'))


# 2. 商家重新提交入驻审核申请（核心功能）
@merchant_bp.route("/resubmit_merchant_application", methods=['POST'])
@admin_required  # 必须是登录的商家才能操作
def resubmit_merchant_application():
    # 获取当前登录商家的用户ID
    user_id = session.get('user_id')
    # 如果未登录，提示并跳转到登录页
    if not user_id:
        flash('请先登录', 'error')
        return redirect(url_for('auth.login_page'))

    try:
        # 第一步：查询当前商家的【审核状态】
        current_status = g.db.execute("""
            SELECT merchant_status FROM user WHERE user_id = ?
        """, (user_id,)).fetchone()

        # 如果用户不存在，提示错误
        if not current_status:
            flash('用户不存在', 'error')
            return redirect(url_for('merchant.userlist'))

        status = current_status[0]
        # 第二步：校验状态 → 只有【审核被拒绝(rejected)】的商家，才能重新提交
        if status != 'rejected':
            flash('只有审核被拒绝后才能重新提交申请', 'warning')
            return redirect(url_for('merchant.userlist'))

        # 第三步：修改状态 → 把状态从「被拒绝」改为「待审核(pending)」
        g.db.execute("""
            UPDATE user 
            SET merchant_status = 'pending'
            WHERE user_id = ?
        """, (user_id,))

        # 第四步：记录日志 → 往审核记录表插入一条记录（留痕）
        g.db.execute("""
            INSERT INTO audit_records (audit_type, target_id, auditor_id, audit_result, audit_reason)
            VALUES (?, ?, ?, ?, ?)
        """, ('merchant', user_id, user_id, 'pending', '商家重新提交审核申请'))
        # 保存数据库修改
        g.db.commit()
        flash('已重新提交审核申请，请等待管理员审核', 'success')

    except Exception as e:
        g.db.rollback()
        flash(f'重新提交申请失败: {str(e)}', 'error')
    # 操作完成后，跳回商家用户列表页
    return redirect(url_for('merchant.userlist'))

#==============后台管理 - 增加餐品 ->======================
#1、把分类数据传给前端
@merchant_bp.route("/produces", methods=['GET', 'POST'])
@admin_required  # 权限锁：只有【商家】能访问
def produces():
    # 1. 校验商家资质：只有【已激活】的商家才能添加餐品
    user_id = session.get('user_id')
    merchant_status = g.db.execute("SELECT merchant_status FROM user WHERE user_id = ?", (user_id,)).fetchone()
    # 如果商家没激活/未审核 → 弹出提示，强制跳回用户列表，不让添加餐品
    if not merchant_status or merchant_status[0] != 'active':
        flash('您的商家资质尚未激活，无法使用此功能。请等待管理员审核。', 'warning')
        return redirect(url_for('merchant.userlist'))

    # 2. 从数据库查询所有菜品分类（用于表单里的下拉选择框：川菜/粤菜等）
    categories_c = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_name")
    all_categories = [{'id': row[0], 'name': row[1]} for row in categories_c.fetchall()]

    # 3. 智能补全：如果数据库里没有任何分类 → 自动创建默认分类
    if not all_categories:
        # 默认分类列表：全部、套餐、各大菜系
        default_cats = ['全部', '套餐', '川菜', '闽菜', '鲁菜', '粤菜', '浙菜']
        try:
            # 把默认分类批量插入数据库，[('全部',), ('套餐',), ('川菜',) ]的元组
            g.db.executemany("INSERT INTO categories (category_name) VALUES (?)", [(name,) for name in default_cats])
            g.db.commit()
        except Exception as e:
            # 失败就回滚，打印错误
            g.db.rollback()
            print(f'初始化默认分类失败: {e}')
        # 插入完成后，重新查询最新的分类
        categories_c = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_name")
        all_categories = [{'id': row[0], 'name': row[1]} for row in categories_c.fetchall()]

    #  4. 渲染页面：把分类数据传给前端，展示【添加餐品】的表单
    return render_template("merchantPage.html", all_categories=all_categories, active_page='user')

# 获取表单的数据，处理添加餐品的表单提交，跳转到商品列表页
@merchant_bp.route("/add_product", methods=['POST'])
@admin_required
def produce():
    """
    商家后台：处理添加新产品的逻辑。
    包括图片上传和数据库插入操作。
    """
    # 1. 确认是POST提交（表单提交方式）
    if request.method == "POST":
        # 2. 获取表单里填写的 商品名称、价格、分类ID
        produce_name = request.form.get("produce_name")
        produce_price = request.form.get("produce_price")
        category_id = request.form.get("category_id")

        # ====================== 3. 图片上传校验 ======================
        # 检查是否有图片文件，如果用户没上传图片，就提示"没有文件部分"并跳回原页面
        if 'produce_image' not in request.files:
            flash('没有文件部分', 'error')
            return redirect(request.url)
        # 获取上传的图片文件
        file = request.files['produce_image']
        # 如果文件名是空的（没选图片）→ 返回原地址
        if file.filename == '':
            flash('未选择文件', 'error')
            return redirect(request.url)

        # ====================== 4. 处理并保存图片 ======================
        if file:
            # 拆分文件名和后缀（比如 .jpg / .png）
            #os.path.splitext(文件名)
            # ，_：Python 专用写法 → 我不需要第一个结果，扔掉它
            #f_ext：专门接收 第二个结果（文件后缀）
            _, f_ext = os.path.splitext(file.filename)
            # 生成【唯一】的文件名（防止图片重名覆盖）
            filename = str(uuid.uuid4()) + f_ext
            # 图片保存路径：项目里的 static/uploads 文件夹
            file_path = os.path.join('static/uploads', filename)
            # 把图片保存到服务器
            file.save(file_path)
            # 记录图片的访问地址
            image_url = os.path.join('uploads', filename).replace('\\', '/')

            # ====================== 5. 校验商品信息 ======================
            # 如果商品名称/价格为空 → 添加失败，跳转到产品信息
            if produce_name == None or produce_price == None:
                flash("添加失败", "error")
                return redirect(url_for('merchant.produces'))

            # ====================== 6. 把商品存入数据库 ======================
            try:
                # 获取商品描述（选填）
                produce_description = request.form.get("produce_description", "")
                # SQL语句：插入商品数据到数据库
                sql_insert = '''
                 INSERT INTO produce(produce_name, produce_price, produce_image, category_id, produce_description, audit_status) VALUES(?,?,?,?,?,?)
                '''
                # 执行插入：字段对应 名称、价格、图片地址、分类、描述、审核状态
                # audit_status = pending → 表示【待审核】
                g.db.execute(sql_insert, [produce_name, produce_price, image_url, category_id, produce_description, 'pending'])
                g.db.commit()
                # 添加成功，提示并跳转到商品列表页
                flash("产品添加成功，等待管理员审核", "success")
                return redirect(url_for('merchant.produce_list'))
            except Exception as e:
                flash(f"添加失败: {str(e)}", "error")
                return redirect(url_for('merchant.produces'))

#--=============后台管理 - 展示餐品信息===========--------
#把餐品信息和是所有种类传给前端
@merchant_bp.route("/produceinfo", methods=['GET', 'POST']) 
@admin_required
def produce_list():
    """
    商家后台：显示所有产品的列表，并提供编辑和删除功能。
    """
    sqluser = """
        SELECT p.produce_id, p.produce_name, p.produce_price, p.produce_image, p.produce_description, c.category_name, c.category_id,
               COALESCE(p.audit_status, 'pending') as status,
               (
                   SELECT audit_reason FROM audit_records ar
                   WHERE ar.audit_type = 'product' AND ar.target_id = p.produce_id
                   ORDER BY ar.audit_time DESC LIMIT 1
               ) as audit_reason
        FROM produce p
        LEFT JOIN categories c ON p.category_id = c.category_id
    """
    c = g.db.execute(sqluser)
    produce = []
    for row in c.fetchall():
        print(row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], row[8])
        d = dict(produce_id=row[0], produce_name=row[1], produce_price=row[2], produce_image=row[3], produce_description=row[4], category_name=row[5], category_id=row[6], audit_status=row[7], audit_reason=row[8]) 
        produce.append(d) 

    # 获取所有分类，用于编辑表单的下拉框
    categories_cursor = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_name")
    all_categories = [{'id': row[0], 'name': row[1]} for row in categories_cursor.fetchall()]

    return render_template("merchantPage.html", produce=produce, all_categories=all_categories, active_page='settings')

# 处理编辑产品的表单提交
@merchant_bp.route('/edit_product', methods=['POST'])
@admin_required
def edit_product():
    """
    商家后台：处理编辑产品信息的逻辑。
    如果上传了新图片，会替换旧图片。
    """
    # 1. 获取前端表单提交的所有商品数据
    product_id = request.form.get('product_id')
    name = request.form.get('produce_name')
    price = request.form.get('produce_price')
    category_id = request.form.get('category_id')
    description = request.form.get('produce_description', '')

    # 2. 初始化图片路径，默认无新图片
    image_url = None
    if 'produce_image' in request.files:
        file = request.files['produce_image']
        if file and file.filename != '':
            # 有新的图片文件被上传
            _, f_ext = os.path.splitext(file.filename)
            filename = str(uuid.uuid4()) + f_ext
            file_path = os.path.join('static/uploads', filename)
            file.save(file_path)
            image_url = os.path.join('uploads', filename).replace('\\', '/')

    try:
        # 3. 判断：如果用户上传了【新的商品图片】
        if image_url:
            sql_update = "UPDATE produce SET produce_name=?, produce_price=?, produce_image=?, category_id=?, produce_description=? WHERE produce_id=?"
            g.db.execute(sql_update, [name, price, image_url, category_id, description, product_id])
        else:
            # 和添加商品一样：生成唯一文件名，保存图片到服务器
            sql_update = "UPDATE produce SET produce_name=?, produce_price=?, category_id=?, produce_description=? WHERE produce_id=?"
            g.db.execute(sql_update, [name, price, category_id, description, product_id])
        # 提交数据库，保存修改
        g.db.commit()
        flash("产品信息更新成功", "success")
    except Exception as e:
        g.db.rollback()
        flash(f"更新失败: {str(e)}", "error")
    # 5. 编辑完成后，跳回商品列表页面
    return redirect(url_for('merchant.produce_list'))

# 处理删除产品的请求
@merchant_bp.route('/delete_product/<int:product_id>', methods=['POST'])
@admin_required
def delete_product(product_id):
    """
    商家后台：处理删除产品的逻辑。
    同时会从服务器删除对应的图片文件。
    """
    try:
        # 1. 先查询这个商品的【图片保存路径】（为了后面删图片用）
        image_path_query = "SELECT produce_image FROM produce WHERE produce_id = ?"
        # 1. 先查询这个商品的【图片保存路径】（为了后面删图片用）
        image_rel_path = g.db.execute(image_path_query, (product_id,)).fetchone()[0]

        # 2. 执行删除：从数据库里删掉这个商品的所有记录
        sql_delete = "DELETE FROM produce WHERE produce_id = ?"
        g.db.execute(sql_delete, (product_id,))
        g.db.commit()

        # 如果数据库删除成功，则删除对应的图片文件
        if image_rel_path:
            image_abs_path = os.path.join('static/uploads', os.path.basename(image_rel_path))
            # 3. 如果这个商品有图片 → 把服务器里的图片文件也删掉
            if os.path.exists(image_abs_path):
                os.remove(image_abs_path)
        # 4. 删除成功，弹出提示
        flash("产品删除成功", "success")
    except Exception as e:
        g.db.rollback()
        flash(f"删除失败: {str(e)}。可能有关联的订单。", "error")

    return redirect(url_for('merchant.produce_list'))


# 商品重新提交审核申请
@merchant_bp.route("/resubmit_product_application/<int:product_id>", methods=['POST'])
@admin_required
def resubmit_product_application(product_id):
    """
    商家重新提交商品审核申请
    当商品审核被拒绝后，允许商家修改资料后重新提交审核
    """
    try:
        # 1. 查询这个商品当前的审核状态
        current_status = g.db.execute("""
            SELECT audit_status FROM produce WHERE produce_id = ?
        """, (product_id,)).fetchone()

        # 如果商品不存在，提示错误，跳回商品列表
        if not current_status:
            flash('商品不存在', 'error')
            return redirect(url_for('merchant.produce_list'))

        status = current_status[0]
        # 2. 严格校验：只有【审核被拒绝(rejected)】的商品，才能重新提交
        if status != 'rejected':
            flash('只有审核被拒绝的商品才能重新提交申请', 'warning')
            return redirect(url_for('merchant.produce_list'))

        # 3. 修改商品状态：从「审核拒绝」→「待审核(pending)」
        # 等待管理员重新审核这个商品
        g.db.execute("""
            UPDATE produce 
            SET audit_status = 'pending'
            WHERE produce_id = ?
        """, (product_id,))

        # 4. 记录审核日志（留痕，方便管理员查看）
        # 标记：这是【商品审核】，商品ID=xxx，操作人=当前商家，状态=待审核
        g.db.execute("""
            INSERT INTO audit_records (audit_type, target_id, auditor_id, audit_result, audit_reason)
            VALUES (?, ?, ?, ?, ?)
        """, ('product', product_id, session.get('user_id'), 'pending', '商家重新提交商品审核申请'))
        # 保存所有数据库修改
        g.db.commit()
        flash('商品已重新提交审核，请等待管理员审核', 'success')

    except Exception as e:
        g.db.rollback()
        flash(f'重新提交申请失败: {str(e)}', 'error')
    # 操作完成，跳回【商品列表页面】
    return redirect(url_for('merchant.produce_list'))


# ===================== 后台管理 - 分类管理 =====================
# 显示分类列表，把种类给前端
@merchant_bp.route('/categories')
@admin_required
def category_list():
    """
    商家后台：显示所有商品分类的列表。
    """
    # 1. 执行SQL查询：从数据库的分类表(categories)中，查询所有分类的ID和名称
    # 按分类ID排序，取出所有分类数据
    categories_s = g.db.execute("SELECT category_id, category_name FROM categories ORDER BY category_id")
    # 2. 把数据库查询到的原始数据，转换成前端能看懂的字典格式
    # 格式：[{'id':1, 'name':'川菜'}, {'id':2, 'name':'粤菜'}, ...]
    categories = [{'id': row[0], 'name': row[1]} for row in categories_s.fetchall()]
    # 3. 渲染商家后台页面
    # 把分类数据传给前端，同时标记当前页面是「分类管理」页(active_page='categories')
    return render_template("merchantPage.html", categories=categories, active_page='categories')

# 添加新分类
@merchant_bp.route('/add_category', methods=['POST'])
@admin_required
def add_category():
    """
    商家后台：处理添加新分类的逻辑。
    """
    # 获取前端填写的【分类名称】
    category_name = request.form.get('category_name')
    # 判断：分类名称不为空，才执行添加
    if category_name:
        try:
            # 把新分类插入数据库的分类表
            g.db.execute("INSERT INTO categories (category_name) VALUES (?)", (category_name,))
            g.db.commit()
            flash('分类添加成功', 'success')
        except Exception as e:
            g.db.rollback()
            flash(f'添加分类失败: {e}', 'error')
    else:
        flash('分类名称不能为空', 'error')
        # 操作完成，跳回分类列表页
    return redirect(url_for('merchant.category_list')) 

# 编辑分类
@merchant_bp.route('/edit_category', methods=['POST'])
@admin_required
def edit_category():
    """
    商家后台：处理编辑分类名称的逻辑。
    """
    # 获取前端传的：分类ID（定位分类）、新的分类名称
    category_id = request.form.get('category_id')
    category_name = request.form.get('category_name')

    # 判断：ID和名称都不能为空
    if category_id and category_name:
        try:
            g.db.execute("UPDATE categories SET category_name = ? WHERE category_id = ?", (category_name, category_id))
            g.db.commit()
            flash('分类更新成功', 'success')
        except Exception as e:
            g.db.rollback()
            flash(f'更新分类失败: {e}', 'error')
    else:
        flash('分类信息不完整', 'error')
    # 跳回分类列表页
    return redirect(url_for('merchant.category_list'))

# 删除分类
@merchant_bp.route('/delete_category/<int:category_id>', methods=['POST'])
@admin_required
def delete_category(category_id):
    """
    商家后台：处理删除分类的逻辑。
    在删除前会检查是否有产品仍在使用该分类。
    """
    try:
        # 根据分类ID，从数据库删除该分类
        g.db.execute("DELETE FROM categories WHERE category_id = ?", (category_id,))
        g.db.commit()
        flash('分类删除成功', 'success')
    except Exception as e:
        g.db.rollback()
        flash(f'删除分类失败: {e}', 'error')
    return redirect(url_for('merchant.category_list'))

#=====================后台管理 - 订单信息========================
#把订单信息传给前端（搜索订单号、商品名称、用户名）
@merchant_bp.route("/orderinfo", methods=['GET', 'POST'])
@admin_required
def order_list():
    # 获取搜索关键词：用户在搜索框输入的内容（订单号/商品名/用户名）
    if request.method == 'POST':
        find_item = request.form.get('find_item')
    else:
        find_item = request.args.get('find_item')

    # 搜索逻辑：有关键词就搜，没关键词就查所有订单
    try:
        if find_item:
            # 搜：订单号、商品名称、用户名
            sql = "SELECT o.orders_id, p.produce_name, p.produce_price, o.purchase_date, o.quantity, u.user_id, o.total_amount, p.produce_image FROM orders o JOIN produce p ON o.produce_id = p.produce_id JOIN user u ON o.user_id = u.user_id WHERE o.orders_id LIKE ? OR p.produce_name LIKE ? OR u.USER_NAME LIKE ? ORDER BY o.purchase_date DESC"
            params = [f"%{find_item}%", f"%{find_item}%", f"%{find_item}%"]
            print(f"搜索参数: {find_item}")
        else:
            # 查所有订单，按下单时间倒序
            sql = "SELECT o.orders_id, p.produce_name, p.produce_price, o.purchase_date, o.quantity, u.user_id, o.total_amount, p.produce_image FROM orders o JOIN produce p ON o.produce_id = p.produce_id LEFT JOIN user u ON o.user_id = u.user_id ORDER BY o.purchase_date DESC"
            params = ()
    except Exception as e:
        return f"查询失败: {str(e)}"

    # 处理查询到的订单数据，补全【用户信息】和【收货地址】
    try:
        #如果param就执行搜索订单g.db.execute(sql, params)，否则执行查看全部订单
        c = g.db.execute(sql, params) if params else g.db.execute(sql)
        orders_data = []
        for row in c.fetchall():
            # 循环遍历每一个订单
            d = dict(order_id=row[0], order_name=row[1], order_price=row[2], order_time=row[3], quantity=row[4], user_id=row[5], produce_image=row[7])
            # 1. 查询【下单用户】的姓名、电话（买家信息）
            user_info = g.db.execute("SELECT USER_NAME, USER_REAL_NAME, MUSER_PHONE FROM user WHERE user_id=?", (d['user_id'],)).fetchone()
            user_info_dict = {'user_name': user_info[0], 'real_name': user_info[1], 'phone': user_info[2]} if user_info else {}
            d['user_info'] = user_info_dict
            
            # 2. 查询【订单的收货地址】
            order_address = g.db.execute("""
                SELECT delivery_address, address_id 
                FROM orders 
                WHERE orders_id = ?
            """, (d['order_id'],)).fetchone()

            # 补全地址、收货人姓名、电话
            if order_address:
                d['delivery_address'] = order_address[0] if order_address[0] else '未填写地址'
                d['address_id'] = order_address[1]

                # 补全地址、收货人姓名、电话
                if order_address[1]:
                    addr_info = g.db.execute("""
                        SELECT receiver_name, receiver_phone 
                        FROM addresses 
                        WHERE address_id = ?
                    """, (order_address[1],)).fetchone()
                    if addr_info:
                        d['receiver_name'] = addr_info[0]
                        d['receiver_phone'] = addr_info[1]
                    else:
                        d['receiver_name'] = '未知'
                        d['receiver_phone'] = '未知'
                else:
                    # 没有address_id，显示默认提示
                    d['receiver_name'] = '未知'
                    d['receiver_phone'] = '未知'
            else:
                d['delivery_address'] = '未填写地址'
                d['address_id'] = None
                d['receiver_name'] = '未知'
                d['receiver_phone'] = '未知'
                #  d = dict(order_id=row[0], order_name=row[1], order_price=row[2], order_time=row[3], quantity=row[4], user_id=row[5], produce_image=row[7])
            orders_data.append(d)
            # 渲染页面：把所有订单数据传给前端，展示订单列表 active_page='display‘点亮订单信息
        return render_template("merchantPage.html", orders=orders_data, active_page='display')
    except Exception as e:
        return f"查询失败: {str(e)}"

# 每日销售额趋势图
#折线图
@merchant_bp.route('/plot', methods=['GET', 'POST'])
@admin_required
def plot_orders():
    """
    商家后台：生成每日销售额的折线图。
    使用Matplotlib生成图表，并将其转换为Base64编码的图片直接嵌入到HTML中。
    """
    try:
        # 1. 查数据库：统计【每一天的总销售额】
        # 按日期分组，按时间排序
        sqluser = """
        SELECT DATE(purchase_date) AS day,
               SUM(total_amount) AS total_price
        FROM orders
        GROUP BY day  
        ORDER BY day 
        """
        a = g.db.execute(sqluser)
        data = a.fetchall()  # 获取查询结果：[('2025-01-01', 100), ('2025-01-02', 200)...] 列表[] 元组（）

        # 2. 整理图表数据
        days = [row[0] for row in data]  # 提取所有日期（X轴）
        totals = [float(row[1]) for row in data] # 提取每日销售额（Y轴）

        # 3. 生成折线图（Matplotlib画图）
        plt.rcParams['font.sans-serif'] = ['KaiTi']  # 设置中文显示（支持标题/坐标轴中文）
        fig = plt.figure(figsize=(10, 5))  # 设置图表大小
        x = days
        y = totals
        plt.title('每日销售额趋势')
        plt.xlabel('日期')
        plt.ylabel('销售额(元)')
        plt.plot(x, y, marker='o', linestyle='-')# 画折线图（带圆点）
        plt.grid(True)  # 显示网格线
        plt.xticks(rotation=45)  # 日期旋转45度，防止重叠
        plt.tight_layout()  # 自动调整布局，防止标签被截断

        # 4. 把图表转换成【网页能显示的格式】（Base64字符串）
        # 不用保存图片到电脑，直接嵌入网页显示
        # 1. 创建一个「内存里的虚拟图片盒子」
        img = io.BytesIO() #BytesIO：内存中的字节流容器，虚拟的、临时的，不存硬盘。
        # 2. 把画好的折线图，装进这个虚拟盒子里（格式是PNG图片）
        FigureCanvasAgg(fig).print_png(img)
        # 3. 把盒子的「读取指针」挪到最开头（准备读图片）
        img.seek(0)
        # 4. 把盒子里的图片，转成网页能识别的 Base64 字符串
        plot_url = base64.b64encode(img.getvalue()).decode()
        plt.close(fig) # 关闭图表，释放内存

        return render_template('merchantPage.html', plot_url=plot_url, active_page='plot1')
    except Exception as e:
        return f"失败: {str(e)}"

# 商品销售词云图
@merchant_bp.route('/image', methods=['GET', 'POST'])
@admin_required
def image_orders():
    """
    商家后台：根据订单中的商品名称生成词云图。
    使用jieba进行中文分词，使用wordcloud库生成图片。
    """
    try:
        # 1. 查数据库：拿到【所有被购买过的商品名称】
        # 订单表 + 商品表联查，买1次就拿1次名字（销量越高，名字出现次数越多）
        c = g.db.execute("""
            SELECT p.produce_name
            FROM orders o
            LEFT JOIN produce p ON o.produce_id = p.produce_id
        """)
        products = c.fetchall()  # 结果：[('红烧肉',), ('糖醋鱼',), ('红烧肉',)...]

        # 如果没卖过任何商品，直接提示
        if not products:
            return "没有找到商品数据"

        # 2. 把所有商品名字拼成一长串文字
        text_list = [str(p[0]) for p in products]
        text = " ".join(text_list) # 例："红烧肉 佛跳墙 红烧肉 宫保鸡丁..."

        # 1. 对商品名称做【中文分词】（英文直接空格分隔，中文必须用工具切分）
        words = jieba.cut(text)
        # 2. 创建空列表，存放筛选后的有效词语
        word_list = []
        # 3. 遍历分好的每一个词语
        for word in words:
            # 4. 只保留【2个字及以上】的词语（过滤掉单个字，比如“肉”“饭”）
            if len(word) > 1: # 只保留2个字以上的词语
                word_list.append(word)
        # 5. 把有效词语用【空格】连接成一长串文本（词云库要求的格式）
        word_text = " ".join(word_list)

        # 4. 生成词云图
        wc = WordCloud(
            font_path="C:/Windows/Fonts/simhei.ttf",  # 电脑黑体字体（保证中文显示）
            background_color="white",
            max_words=200,
            width=800, # 图片宽度
            height=600
        )
        wc.generate(word_text)

        # 5. 把词云图保存到服务器 static 文件夹
        img_path = "static/wordcloud.png"
        wc.to_file(img_path)

        # 6. 渲染页面：把图片路径传给前端
        # active_page='image1' = 点亮左侧「商品词云图」菜单
        return render_template("merchantPage.html", wordcloud_img=img_path, active_page='image1')

    except Exception as e:
        return f"生成词云图失败: {str(e)}"

# 产品销量统计柱状图
#统计图
@merchant_bp.route('/product_stats', methods=['GET', 'POST'])
@admin_required
def product_stats():
    """
    商家后台：生成各产品总销量的柱状图。
    """
    try:
        # 1. 核心SQL：统计【每个商品的总销量】
        #按商品分组，销量从高到低排序，有订单的的就可以进行数量添加
        #JOIN（内连接）：只显示有商品的订单（无商品的订单直接隐藏）
        sql_query = """
        SELECT 
            p.produce_name,
            SUM(o.quantity) AS total_quantity
        FROM 
            orders o
        JOIN 
            produce p ON o.produce_id = p.produce_id
        GROUP BY 
            p.produce_id, p.produce_name
        ORDER BY 
            total_quantity DESC;
        """
        s = g.db.execute(sql_query)  # 获取结果：[('红烧肉', 50), ('鱼香肉丝', 30), ...]
        data = s.fetchall()

        # 2. 整理绘图数据
        products = [row[0] for row in data]    # 提取所有商品名（X轴）
        quantities = [float(row[1]) for row in data] # 提取总销量（Y轴）

        # 3. 绘制柱状图
        plt.rcParams['font.sans-serif'] = ['KaiTi'] # 显示中文
        fig = plt.figure(figsize=(12, 6))# 设置图表大小
        plt.title('产品销量统计')
        plt.xlabel('产品名称')
        plt.ylabel('销售总数量')
        # 画柱状图  若想要画柱状图换颜色可以，默认蓝色：plt.bar(products, quantities, color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4'])
       #换成条形图 plt.barh（）
        #饼图 plt.pie() 这些图plot
        bars = plt.bar(products, quantities)

        # X轴商品名旋转45度，防止名字重叠看不清
        plt.xticks(rotation=45, ha='right')
        
      # 4. 在每个柱子上方标注【具体销量数字】
        for bar in bars:
            height = bar.get_height()
            #bar.get_x()获得x的坐标
            plt.text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(height)}',
                    ha='center', va='bottom')

        # 自动调整布局，不裁剪内容
        plt.tight_layout()

        # 4. 在每个柱子上方标注【具体销量数字】
        img = io.BytesIO()# 内存临时存储
        # 2. 把画好的统计图，装进这个虚拟盒子里（格式是PNG图片）
        FigureCanvasAgg(fig).print_png(img)
        # 3. 把盒子的「读取指针」挪到最开头（准备读图片）
        img.seek(0)
        # 4. 把盒子里的图片，转成网页能识别的 Base64 字符串
        plot_url = base64.b64encode(img.getvalue()).decode()
        plt.close(fig)

        return render_template('merchantPage.html', product_stats_url=plot_url, active_page='product_stats')
    except Exception as e:
        return f"生成统计图失败: {str(e)}"





