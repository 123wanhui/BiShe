from flask import Flask, g,session
from SQLiteOp import *
import os
from flask_cors import CORS

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from routes import auth, user_center, products, cart, orders, addresses, merchant, home, admin_manager, ai, knowledge

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.urandom(24))
UPLOAD_FOLDER = 'static/uploads'  # 定义文件上传的目录
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER  # 配置Flask应用的文件上传目录
CORS(app)  # 解除跨域错误

# 注册Blueprint
app.register_blueprint(auth.auth_bp)
app.register_blueprint(user_center.user_center_bp)
app.register_blueprint(products.products_bp)
app.register_blueprint(cart.cart_bp)
app.register_blueprint(orders.orders_bp)
app.register_blueprint(addresses.addresses_bp)
app.register_blueprint(merchant.merchant_bp)
app.register_blueprint(home.home_bp)
app.register_blueprint(admin_manager.admin_manager_bp)
app.register_blueprint(ai.ai_bp)
app.register_blueprint(knowledge.kb_bp)

#初始化数据库
def init_database():
    db = g.db
    db.execute('''
        CREATE TABLE IF NOT EXISTS user(
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            USER_NAME VARCHAR(50) NOT NULL,
            USER_REAL_NAME VARCHAR(50) NOT NULL,
            USER_PWD VARCHAR(100) NOT NULL,
            USER_EMAIL VARCHAR(100),
            USER_GENDER CHAR(1),
            MUSER_PHONE VARCHAR(15),
            avatar_url VARCHAR(200),
            user_status VARCHAR(20) DEFAULT 'approved',
            merchant_status VARCHAR(20) DEFAULT NULL
        )
    ''')
    db.commit()

    admin_password = os.getenv("DEFAULT_ADMIN_PASSWORD", "123456")
    manager_password = os.getenv("DEFAULT_MANAGER_PASSWORD", "123456789")

    admin_exists = db.execute("SELECT user_id FROM user WHERE USER_NAME = 'admin'").fetchone()
    if not admin_exists:
        db.execute(
            "INSERT INTO user (USER_NAME, USER_REAL_NAME, USER_PWD, USER_EMAIL, USER_GENDER, MUSER_PHONE) VALUES (?, ?, ?, ?, ?, ?)",
            ('admin', '商家', admin_password, 'admin@example.com', '1', '12345678912'))
        db.commit()

    manager_exists = db.execute("SELECT user_id FROM user WHERE USER_NAME = 'admin1'").fetchone()
    if not manager_exists:
        db.execute(
            "INSERT INTO user (USER_NAME, USER_REAL_NAME, USER_PWD, USER_EMAIL, USER_GENDER, MUSER_PHONE) VALUES (?, ?, ?, ?, ?, ?)",
            ('admin1', '管理员', manager_password, 'admin1@example.com', '1', '11111111111'))
        db.commit()


    # 商品分类表(categories)
    db.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_name VARCHAR(100) NOT NULL UNIQUE
        );
    ''')

    # 商品表(produce)
    db.execute('''
        CREATE TABLE IF NOT EXISTS produce (
            produce_id INTEGER PRIMARY KEY AUTOINCREMENT,
            produce_name VARCHAR(100) NOT NULL UNIQUE,
            produce_price DECIMAL(10,2) NOT NULL,
            produce_image VARCHAR(200),
            category_id INTEGER,
            produce_description TEXT,
            produce_specs TEXT,
            audit_status VARCHAR(20) DEFAULT 'pending',
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
        );
    ''')

    # 地址表(addresses)
    db.execute('''
        CREATE TABLE IF NOT EXISTS addresses (
            address_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            receiver_name VARCHAR(50) NOT NULL,
            receiver_phone VARCHAR(15) NOT NULL,
            province VARCHAR(50),
            city VARCHAR(50),
            district VARCHAR(50),
            street VARCHAR(200) NOT NULL,
            detail_address VARCHAR(200),
            is_default INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES user(user_id) ON DELETE CASCADE
        );
    ''')
    
    # 订单表(orders)
    db.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            orders_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            produce_id INTEGER NOT NULL,
            purchase_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            quantity INTEGER DEFAULT 1,
            total_amount DECIMAL(12,2),
            address_id INTEGER,
            delivery_address TEXT,
            FOREIGN KEY (user_id) REFERENCES user(user_id),
            FOREIGN KEY (produce_id) REFERENCES produce(produce_id),
            FOREIGN KEY (address_id) REFERENCES addresses(address_id)
        );
    ''')

    # 收藏表(favorites)
    db.execute('''
        CREATE TABLE IF NOT EXISTS favorites (
            favorite_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES user(user_id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES produce(produce_id) ON DELETE CASCADE,
            UNIQUE (user_id, product_id)
        );
    ''')
    
    # 商品评价表(reviews)
    db.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            produce_id INTEGER NOT NULL,
            order_id INTEGER,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            comment TEXT,
            review_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES user(user_id) ON DELETE CASCADE,
            FOREIGN KEY (produce_id) REFERENCES produce(produce_id) ON DELETE CASCADE,
            FOREIGN KEY (order_id) REFERENCES orders(orders_id) ON DELETE SET NULL
        );
    ''')
    
    # 审核记录表
    db.execute('''
        CREATE TABLE IF NOT EXISTS audit_records (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_type VARCHAR(20) NOT NULL,  -- merchant, product, user
            target_id INTEGER NOT NULL,  -- 被审核对象的ID
            auditor_id INTEGER,  -- 审核员ID（管理员）
            audit_result VARCHAR(20) NOT NULL,  -- approved, rejected
            audit_reason TEXT,  -- 拒绝原因
            audit_time DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (auditor_id) REFERENCES user(user_id)
        );
    ''')
    
    # 消息通知表
    db.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            notification_type VARCHAR(50) NOT NULL,  -- audit_approved, audit_rejected
            title VARCHAR(200) NOT NULL,
            content TEXT NOT NULL,
            related_id INTEGER,  -- 关联的审核记录ID或其他ID
            is_read INTEGER DEFAULT 0,  -- 0:未读, 1:已读
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES user(user_id) ON DELETE CASCADE
        );
    ''')
    
    db.commit()

 # ==================== 计算购物车商品总数量 ====================
# 上下文处理器，用于向所有模板注入变量
@app.context_processor
def inject_cart_quantity():
    """
    这个函数会计算购物车中的商品总数，并获取当前用户的头像URL。
    这些变量（cart_total_quantity, current_user_avatar）会被注入到所有模板中，
    这样就不需要在每个render_template调用中都手动传递它们。
    """
    total_quantity = 0
    if 'cart' in session:
        for item in session['cart'].values():
            total_quantity += item.get('quantity', 0)

    # ==================== 获取当前用户的头像URL ====================
    avatar_url = None
    if 'user_id' in session:
        user_a = g.db.execute("SELECT avatar_url FROM user WHERE user_id = ?", (session['user_id'],))
        result = user_a.fetchone()
        if result:
            avatar_url = result[0]

    return dict(cart_total_quantity=total_quantity, current_user_avatar=avatar_url)

# 请求前操作：连接数据库
@app.before_request
def before_request():
    g.db = connect_db()
    init_database()

# 请求后操作：关闭数据库连接
@app.teardown_request
def teardown_request(exception):
    """
    在每次HTTP请求处理之后执行（即使发生了异常）。
    主要用于关闭数据库连接，释放资源。
    """
    g.db.close()



# 应用入口点
if __name__ == '__main__':
    # 启动Flask开发服务器
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)
