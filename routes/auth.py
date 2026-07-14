from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g

auth_bp = Blueprint('auth', __name__)

# 首页路由 - 默认主页，判断user_id有无在session里，有的话跳转到餐品页面，没有的话跳转到首页
@auth_bp.route("/")
def index():
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))
    if session.get('is_manager'):
        return redirect(url_for('admin_manager.dashboard'))
    elif session.get('is_admin'):
        return redirect(url_for('merchant.userlist'))
    else:
        return redirect(url_for('home.home'))

# 登录页面
@auth_bp.route("/login")
def login_page():
    return render_template("loginpage.html")

# 处理登录表单提交
@auth_bp.route("/login_post", methods=['POST'])
def loginop():
    if request.method == "POST":
        no = request.form.get("no")
        pwd = request.form.get("password")
        phone = request.form.get("phone")
        role = request.form.get("role")

        if role == 'admin':
            if no == 'admin' and pwd == '123456' and phone == '12345678912':
                session.clear() #登录新账号前，先把旧的登录信息删干净，避免串号、出错！
                admin_user = g.db.execute("SELECT user_id, USER_NAME from user where USER_NAME = 'admin'").fetchone()
                if admin_user:
                    # 把 用户编号 存到session（标记已登录）
                    session['user_id'] = admin_user[0]
                    session['user_name'] = admin_user[1]
                    # 手动把用户名设为 admin
                else:
                    session['user_name'] = 'admin'
                #  核心标记：告诉系统【当前登录的是管理员】
                session['is_admin'] = True
                flash('欢迎你, 商家 admin', 'success')
                return redirect(url_for('merchant.userlist'))
            else:
                flash('商家凭据错误', 'error')
                return redirect(url_for('auth.login_page'))

        elif role == 'manager':
            if no == 'admin1' and pwd == '123456789' and phone == '11111111111':
                session.clear()
                manager_user = g.db.execute("SELECT user_id, USER_NAME from user where USER_NAME = 'admin1'").fetchone()
                if manager_user:
                    session['user_id'] = manager_user[0]
                    session['user_name'] = manager_user[1]
                else:
                    session['user_name'] = 'admin1'
                session['is_manager'] = True
                flash('欢迎你, 管理员 admin1', 'success')
                return redirect(url_for('admin_manager.dashboard'))
            else:
                flash('管理员凭据错误', 'error')
                return redirect(url_for('auth.login_page'))

        elif role == 'user':
            if no == 'admin' or no == 'admin1':
                flash("无法使用商家或管理员账号登录普通用户", "error")
                return redirect(url_for('auth.login_page'))
            
            user_a = g.db.execute("SELECT user_id, USER_NAME, USER_REAL_NAME, USER_PWD, USER_EMAIL, USER_GENDER, MUSER_PHONE from user where USER_NAME = ?", (no,))
            user = user_a.fetchone()

            if not user:
                flash("用户不存在", "error")
                return redirect(url_for('auth.login_page'))

            pwddb = user[3]
            phonedb = user[6]

            if pwd == pwddb and phone == phonedb:
                session.clear()
                session['user_id'] = user[0]
                session['user_name'] = user[1]
                flash(f'欢迎你, {user[1]}', 'success')
                return redirect(url_for('home.home'))
            else:
                flash("账号、密码或手机号错误", "error")
                return redirect(url_for('auth.login_page'))
        
        else:
            flash("请选择一个有效的身份角色。", "error")
            return redirect(url_for('auth.login_page'))

# 展示注册页面
@auth_bp.route("/zhuce", methods=['GET', 'POST'])
def zhuce():
    return render_template("registerpage.html")

# 处理POST请求的注册操作
@auth_bp.route("/register", methods=['POST'])
def handle_registration():
    if request.method == "POST":
        username = request.form.get("username")
        realname = request.form.get("realname")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")
        gender = request.form.get("gender")
        email = request.form.get("email")
        phone = request.form.get("phone")

        if password != confirm_password:
            flash("两次输入的密码不一致，请重新输入。", "error")
            return redirect(url_for('auth.zhuce'))

        user_exists = g.db.execute("SELECT user_id FROM user WHERE USER_NAME = ?", (username,)).fetchone()
        if user_exists:
            flash("用户名已存在，请选择其他用户名。", "error")
            return redirect(url_for('auth.zhuce'))

        try:
            sql = '''
                INSERT INTO user (USER_NAME, USER_REAL_NAME, USER_PWD, USER_GENDER, USER_EMAIL, MUSER_PHONE, user_status)
                VALUES (?, ?, ?, ?, ?, ?, 'approved')
            '''
            g.db.execute(sql, (username, realname, password, gender, email, phone))
            g.db.commit()
            flash("注册成功！现在您可以登录了。", "success")
            return redirect(url_for('auth.login_page'))
        except Exception as e:
            g.db.rollback()
            flash(f"注册失败，发生错误: {str(e)}", "error")
            return redirect(url_for('auth.zhuce'))

# 退出登录
@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('您已成功退出登录。', 'success')
    return redirect(url_for('auth.login_page'))
