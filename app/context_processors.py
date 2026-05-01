from flask import current_app
from flask_login import current_user

def inject_permissions():
    """
    权限上下文处理器
    在模板中可以使用这些权限检查函数
    """
    def has_permission(permission_name):
        if not current_user.is_authenticated:
            return False
        return current_user.has_permission(permission_name)
    
    def has_any_permission(*permission_names):
        if not current_user.is_authenticated:
            return False
        for perm in permission_names:
            if current_user.has_permission(perm):
                return True
        return False
    
    def is_admin():
        if not current_user.is_authenticated:
            return False
        return current_user.is_admin()
    
    def is_approver():
        if not current_user.is_authenticated:
            return False
        return current_user.is_approver()
    
    def is_department_admin():
        if not current_user.is_authenticated:
            return False
        return current_user.is_department_admin()
    
    return {
        'has_permission': has_permission,
        'has_any_permission': has_any_permission,
        'is_admin': is_admin,
        'is_approver': is_approver,
        'is_department_admin': is_department_admin,
    }
