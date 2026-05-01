#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据库初始化脚本
用于创建初始的角色、权限、部门和管理员用户
"""

from app import create_app, db
from app.models import Role, Department, Permission, RolePermission, User

def init_database():
    app = create_app('development')
    
    with app.app_context():
        print('='*60)
        print('开始初始化数据库...')
        print('='*60)
        
        print('\n1. 创建数据库表...')
        db.create_all()
        print('   ✓ 数据库表创建完成')
        
        print('\n2. 初始化权限...')
        permissions_data = [
            # 用户管理权限
            {'name': 'view_users', 'description': '查看用户列表', 'module': '用户管理'},
            {'name': 'create_users', 'description': '创建用户', 'module': '用户管理'},
            {'name': 'edit_users', 'description': '编辑用户', 'module': '用户管理'},
            {'name': 'delete_users', 'description': '删除用户', 'module': '用户管理'},
            
            # 角色管理权限
            {'name': 'view_roles', 'description': '查看角色列表', 'module': '角色管理'},
            {'name': 'manage_roles', 'description': '管理角色权限', 'module': '角色管理'},
            
            # 部门管理权限
            {'name': 'view_departments', 'description': '查看部门列表', 'module': '部门管理'},
            {'name': 'create_departments', 'description': '创建部门', 'module': '部门管理'},
            {'name': 'edit_departments', 'description': '编辑部门', 'module': '部门管理'},
            {'name': 'delete_departments', 'description': '删除部门', 'module': '部门管理'},
            
            # 文档管理权限
            {'name': 'view_all_documents', 'description': '查看所有文档', 'module': '文档管理'},
            {'name': 'upload_documents', 'description': '上传文档', 'module': '文档管理'},
            {'name': 'edit_documents', 'description': '编辑文档', 'module': '文档管理'},
            {'name': 'delete_documents', 'description': '删除文档', 'module': '文档管理'},
            {'name': 'download_documents', 'description': '下载文档', 'module': '文档管理'},
            {'name': 'manage_categories', 'description': '管理文档分类', 'module': '文档管理'},
            
            # 借阅管理权限
            {'name': 'view_borrow_requests', 'description': '查看借阅申请', 'module': '借阅管理'},
            {'name': 'create_borrow_requests', 'description': '创建借阅申请', 'module': '借阅管理'},
            {'name': 'approve_borrow_requests', 'description': '审批借阅申请', 'module': '借阅管理'},
            {'name': 'cancel_borrow_requests', 'description': '取消借阅申请', 'module': '借阅管理'},
            
            # 归档管理权限
            {'name': 'archive_documents', 'description': '归档文档', 'module': '归档管理'},
            {'name': 'unarchive_documents', 'description': '取消归档', 'module': '归档管理'},
            
            # 系统管理权限
            {'name': 'view_logs', 'description': '查看操作日志', 'module': '系统管理'},
            {'name': 'system_settings', 'description': '系统设置', 'module': '系统管理'},
        ]
        
        for perm_data in permissions_data:
            existing = Permission.query.filter_by(name=perm_data['name']).first()
            if not existing:
                perm = Permission(**perm_data)
                db.session.add(perm)
                print(f'   + 添加权限: {perm_data["name"]}')
        
        db.session.commit()
        print('   ✓ 权限初始化完成')
        
        print('\n3. 初始化角色...')
        roles_data = [
            {'name': 'admin', 'description': '系统管理员，拥有所有权限'},
            {'name': 'approver', 'description': '审批人，可以审批借阅申请'},
            {'name': 'department_admin', 'description': '部门管理员，管理本部门文档'},
            {'name': 'user', 'description': '普通用户，基本操作权限'},
        ]
        
        created_roles = {}
        for role_data in roles_data:
            existing = Role.query.filter_by(name=role_data['name']).first()
            if not existing:
                role = Role(**role_data)
                db.session.add(role)
                created_roles[role_data['name']] = role
                print(f'   + 添加角色: {role_data["name"]}')
            else:
                created_roles[role_data['name']] = existing
        
        db.session.commit()
        print('   ✓ 角色初始化完成')
        
        print('\n4. 初始化部门...')
        departments_data = [
            {'name': '技术部', 'description': '技术开发部门'},
            {'name': '市场部', 'description': '市场营销部门'},
            {'name': '人事部', 'description': '人力资源部门'},
            {'name': '财务部', 'description': '财务部门'},
            {'name': '行政部', 'description': '行政部门'},
        ]
        
        created_depts = {}
        for dept_data in departments_data:
            existing = Department.query.filter_by(name=dept_data['name']).first()
            if not existing:
                dept = Department(**dept_data)
                db.session.add(dept)
                created_depts[dept_data['name']] = dept
                print(f'   + 添加部门: {dept_data["name"]}')
            else:
                created_depts[dept_data['name']] = existing
        
        db.session.commit()
        print('   ✓ 部门初始化完成')
        
        print('\n5. 分配角色权限...')
        
        all_permissions = Permission.query.all()
        perm_map = {p.name: p for p in all_permissions}
        
        admin_role = created_roles.get('admin')
        if admin_role:
            for perm in all_permissions:
                existing = RolePermission.query.filter_by(
                    role_id=admin_role.id, permission_id=perm.id
                ).first()
                if not existing:
                    rp = RolePermission(role_id=admin_role.id, permission_id=perm.id)
                    db.session.add(rp)
            print('   ✓ 管理员权限分配完成')
        
        approver_role = created_roles.get('approver')
        if approver_role:
            approver_perms = [
                'view_users', 'view_all_documents', 'view_borrow_requests',
                'approve_borrow_requests', 'archive_documents', 'unarchive_documents',
                'manage_categories'
            ]
            for perm_name in approver_perms:
                if perm_name in perm_map:
                    existing = RolePermission.query.filter_by(
                        role_id=approver_role.id, permission_id=perm_map[perm_name].id
                    ).first()
                    if not existing:
                        rp = RolePermission(role_id=approver_role.id, permission_id=perm_map[perm_name].id)
                        db.session.add(rp)
            print('   ✓ 审批人权限分配完成')
        
        dept_admin_role = created_roles.get('department_admin')
        if dept_admin_role:
            dept_admin_perms = [
                'view_all_documents', 'upload_documents', 'edit_documents',
                'download_documents', 'view_borrow_requests', 'create_borrow_requests',
                'cancel_borrow_requests', 'manage_categories'
            ]
            for perm_name in dept_admin_perms:
                if perm_name in perm_map:
                    existing = RolePermission.query.filter_by(
                        role_id=dept_admin_role.id, permission_id=perm_map[perm_name].id
                    ).first()
                    if not existing:
                        rp = RolePermission(role_id=dept_admin_role.id, permission_id=perm_map[perm_name].id)
                        db.session.add(rp)
            print('   ✓ 部门管理员权限分配完成')
        
        user_role = created_roles.get('user')
        if user_role:
            user_perms = [
                'upload_documents', 'download_documents', 'create_borrow_requests',
                'cancel_borrow_requests'
            ]
            for perm_name in user_perms:
                if perm_name in perm_map:
                    existing = RolePermission.query.filter_by(
                        role_id=user_role.id, permission_id=perm_map[perm_name].id
                    ).first()
                    if not existing:
                        rp = RolePermission(role_id=user_role.id, permission_id=perm_map[perm_name].id)
                        db.session.add(rp)
            print('   ✓ 普通用户权限分配完成')
        
        db.session.commit()
        
        print('\n6. 创建管理员用户...')
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@example.com',
                password='admin123',
                full_name='系统管理员',
                role_id=admin_role.id if admin_role else None,
                is_active=True
            )
            db.session.add(admin_user)
            db.session.commit()
            print('   ✓ 管理员用户创建成功')
            print('     用户名: admin')
            print('     密码: admin123')
        else:
            print('   ✓ 管理员用户已存在')
        
        print('\n' + '='*60)
        print('数据库初始化完成！')
        print('='*60)
        print('\n默认管理员账户信息：')
        print('  用户名: admin')
        print('  密码: admin123')
        print('\n请务必在登录后修改密码！')

if __name__ == '__main__':
    init_database()
