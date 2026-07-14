"""
通用功能和装饰器
包含商家权限装饰器、辅助函数等
"""
# 导入工具：wraps用来保护装饰器不破坏原函数，flask相关模块用来做会话、跳转、提示
from functools import wraps
from flask import session, redirect, url_for, flash, g

# ====================== 1. 商家权限校验装饰器 ======================
# 作用：给商家后台的路由加锁，只有【商家】能访问
def admin_required(f):
    """
    装饰器：保护需要商家权限的路由
    未登录 / 不是商家 → 强制跳登录页
    """
    @wraps(f) # 固定语法：保留原函数的名称/属性，避免报错
    def decorated_function(*args, **kwargs):
        # 核心判断：检查会话中是否标记为【商家】
        # session['is_admin'] = True 是登录时后端设置的
        if not session.get('is_admin'):
            # 没有商家权限 → 弹出提示
            flash('此页面需要商家权限才能访问。', 'warning')
            # 强制跳转到登录页
            return redirect(url_for('auth.login_page'))
        # 有权限 → 正常访问目标页面
        return f(*args, **kwargs)
    return decorated_function


# ====================== 2. 管理员权限校验装饰器 ======================
# 作用：给超级管理员页面加锁，只有【平台管理员】能访问
def manager_required(f):
    """
    装饰器：保护需要管理员权限的路由
    未登录 / 不是管理员 → 强制跳登录页
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 核心判断：检查会话中是否标记为【管理员】
        if not session.get('is_manager'):
            flash('此页面需要管理员权限才能访问。', 'warning')
            return redirect(url_for('auth.login_page'))
        # 有权限 → 放行
        return f(*args, **kwargs)
    return decorated_function


