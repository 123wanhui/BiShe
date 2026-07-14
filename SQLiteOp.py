import sqlite3,os

#连接数据库
def connect_db():
    src = os.path.abspath((os.path.dirname(__file__)))#获取当前代码文件所在文件夹[绝对路径] abpath绝对路径
    dburl = os.path.join(src,"swepy.db")#拼接路径：数据库文件 = 代码文件夹+swepy.db
    return sqlite3.connect(dburl)#链接数据库（不存在则创建），返回连接对象

#创建用户表
def create_table_user(sql):
    try:
        db = connect_db()#连接数据库
        db.execute(sql)
        db.commit()
        db.close()
    except BaseException as e:
        print("提示信息：", e)


#向用户表插入数据
def insert_data2user(sql):
    try:
        db = connect_db()#连接数据库
        db.execute(sql)
        db.commit()
        db.close()
    except BaseException as e:
        print("提示信息：", e)

#创建商品表
def create_table_produce(sql):
    try:
        db = connect_db()#连接数据库
        db.execute(sql)
        db.commit()
        db.close()
    except BaseException as e:
        print("提示信息：", e)

#创建订单表
def create_table_order(sql):
    try:
        db = connect_db()#连接数据库
        db.execute(sql)
        db.commit()
        db.close()
    except BaseException as e:
        print("提示信息：", e)