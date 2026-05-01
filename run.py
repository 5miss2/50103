import os
from flask_migrate import upgrade
from app import create_app, db
from app.models import User, Role, Department, Permission, RolePermission

app = create_app(os.getenv('FLASK_CONFIG') or 'default')

@app.shell_context_processor
def make_shell_context():
    return dict(db=db, User=User, Role=Role, Department=Department, 
                Permission=Permission, RolePermission=RolePermission)

@app.cli.command()
def deploy():
    upgrade()
    Role.insert_roles()
    Department.insert_departments()
    Permission.insert_permissions()

@app.cli.command()
def init_data():
    admin_role = Role.query.filter_by(name='admin').first()
    if not admin_role:
        admin_role = Role(name='admin', description='系统管理员')
        db.session.add(admin_role)
    
    approver_role = Role.query.filter_by(name='approver').first()
    if not approver_role:
        approver_role = Role(name='approver', description='审批人')
        db.session.add(approver_role)
    
    dept_admin_role = Role.query.filter_by(name='department_admin').first()
    if not dept_admin_role:
        dept_admin_role = Role(name='department_admin', description='部门管理员')
        db.session.add(dept_admin_role)
    
    user_role = Role.query.filter_by(name='user').first()
    if not user_role:
        user_role = Role(name='user', description='普通用户')
        db.session.add(user_role)
    
    db.session.commit()
    
    admin_user = User.query.filter_by(username='admin').first()
    if not admin_user:
        admin_user = User(
            username='admin',
            email='admin@example.com',
            password='admin123',
            full_name='系统管理员',
            role_id=admin_role.id,
            is_active=True
        )
        db.session.add(admin_user)
        db.session.commit()
        print('管理员用户已创建: admin / admin123')
    
    print('初始化数据完成')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
