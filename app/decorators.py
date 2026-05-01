from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user
from functools import wraps

def permission_required(permission_name):
    """
    权限检查装饰器
    检查当前用户是否具有指定的权限
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('请先登录', 'warning')
                return redirect(url_for('auth.login'))
            
            if not current_user.has_permission(permission_name):
                flash('您没有权限执行此操作', 'danger')
                abort(403)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def role_required(*role_names):
    """
    角色检查装饰器
    检查当前用户是否具有指定的角色之一
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('请先登录', 'warning')
                return redirect(url_for('auth.login'))
            
            if not current_user.role:
                flash('您没有权限执行此操作', 'danger')
                abort(403)
            
            if current_user.role.name not in role_names:
                flash('您没有权限执行此操作', 'danger')
                abort(403)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def admin_required(f):
    """
    管理员权限装饰器
    仅允许管理员访问
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login'))
        
        if not current_user.role or current_user.role.name != 'admin':
            flash('您没有权限执行此操作', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function

def approver_required(f):
    """
    审批人权限装饰器
    允许管理员、审批人访问
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login'))
        
        if not current_user.role:
            flash('您没有权限执行此操作', 'danger')
            abort(403)
        
        if current_user.role.name not in ['admin', 'approver']:
            flash('您没有权限执行此操作', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function

def department_admin_required(f):
    """
    部门管理员权限装饰器
    允许管理员、审批人、部门管理员访问
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login'))
        
        if not current_user.role:
            flash('您没有权限执行此操作', 'danger')
            abort(403)
        
        if current_user.role.name not in ['admin', 'approver', 'department_admin']:
            flash('您没有权限执行此操作', 'danger')
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function
