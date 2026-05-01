from datetime import datetime
from flask import render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.admin import admin
from app.models import User, Role, Department, Document, DocumentArchive, ActivityLog, Permission, RolePermission
from app import db, bcrypt
from sqlalchemy import desc, or_

def log_activity(user_id, action, target_type, target_id, details=None, ip_address=None):
    log = ActivityLog(
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=details,
        ip_address=ip_address
    )
    db.session.add(log)
    db.session.commit()

@admin.route('/')
@login_required
def index():
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限访问管理后台', 'danger')
        return redirect(url_for('main.index'))
    
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    total_documents = Document.query.filter_by(status='active').count()
    archived_documents = Document.query.filter_by(status='archived').count()
    
    recent_activities = ActivityLog.query.order_by(desc(ActivityLog.created_at)).limit(20).all()
    
    return render_template('admin/index.html',
                          total_users=total_users,
                          active_users=active_users,
                          total_documents=total_documents,
                          archived_documents=archived_documents,
                          recent_activities=recent_activities)

@admin.route('/users')
@login_required
def users():
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '').strip()
    department_id = request.args.get('department_id', type=int)
    role_id = request.args.get('role_id', type=int)
    is_active = request.args.get('is_active', '')
    
    query = User.query
    
    if search:
        query = query.filter(
            or_(
                User.username.contains(search),
                User.email.contains(search),
                User.full_name.contains(search)
            )
        )
    
    if department_id:
        query = query.filter_by(department_id=department_id)
    
    if role_id:
        query = query.filter_by(role_id=role_id)
    
    if is_active:
        query = query.filter_by(is_active=(is_active == 'true'))
    
    pagination = query.order_by(desc(User.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    departments = Department.query.all()
    roles = Role.query.all()
    
    return render_template('admin/users.html',
                          pagination=pagination,
                          departments=departments,
                          roles=roles,
                          search=search,
                          department_id=department_id,
                          role_id=role_id,
                          is_active=is_active)

@admin.route('/users/create', methods=['GET', 'POST'])
@login_required
def create_user():
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限创建用户', 'danger')
        return redirect(url_for('admin.users'))
    
    departments = Department.query.all()
    roles = Role.query.all()
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        department_id = request.form.get('department_id', type=int)
        role_id = request.form.get('role_id', type=int)
        is_active = request.form.get('is_active') == 'on'
        
        if not username or not email or not password:
            flash('用户名、邮箱和密码为必填项', 'danger')
            return redirect(request.url)
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(request.url)
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(request.url)
        
        user = User(
            username=username,
            email=email,
            password=password,
            full_name=full_name,
            phone=phone,
            department_id=department_id if department_id else None,
            role_id=role_id if role_id else None,
            is_active=is_active
        )
        
        db.session.add(user)
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='create_user',
            target_type='user',
            target_id=user.id,
            details=f"创建用户: {user.username}",
            ip_address=request.remote_addr
        )
        
        flash('用户创建成功', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/create_user.html',
                          departments=departments,
                          roles=roles)

@admin.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限编辑用户', 'danger')
        return redirect(url_for('admin.users'))
    
    departments = Department.query.all()
    roles = Role.query.all()
    
    if request.method == 'POST':
        user.username = request.form.get('username', user.username).strip()
        user.email = request.form.get('email', user.email).strip()
        user.full_name = request.form.get('full_name', user.full_name).strip()
        user.phone = request.form.get('phone', user.phone).strip()
        user.department_id = request.form.get('department_id', user.department_id, type=int)
        user.role_id = request.form.get('role_id', user.role_id, type=int)
        user.is_active = request.form.get('is_active') == 'on'
        
        password = request.form.get('password', '')
        if password:
            user.password = password
        
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='edit_user',
            target_type='user',
            target_id=user.id,
            details=f"编辑用户: {user.username}",
            ip_address=request.remote_addr
        )
        
        flash('用户信息已更新', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/edit_user.html',
                          user=user,
                          departments=departments,
                          roles=roles)

@admin.route('/users/<int:user_id>/toggle_active', methods=['POST'])
@login_required
def toggle_user_active(user_id):
    user = User.query.get_or_404(user_id)
    
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('admin.users'))
    
    if user.id == current_user.id:
        flash('不能禁用自己的账户', 'danger')
        return redirect(url_for('admin.edit_user', user_id=user_id))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='toggle_user_active',
        target_type='user',
        target_id=user.id,
        details=f"{'启用' if user.is_active else '禁用'}用户: {user.username}",
        ip_address=request.remote_addr
    )
    
    flash(f'用户已{"启用" if user.is_active else "禁用"}', 'success')
    return redirect(url_for('admin.edit_user', user_id=user_id))

@admin.route('/departments')
@login_required
def departments():
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    departments = Department.query.order_by(Department.name).all()
    return render_template('admin/departments.html', departments=departments)

@admin.route('/departments/create', methods=['GET', 'POST'])
@login_required
def create_department():
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限创建部门', 'danger')
        return redirect(url_for('admin.departments'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        
        if not name:
            flash('部门名称不能为空', 'danger')
            return redirect(request.url)
        
        if Department.query.filter_by(name=name).first():
            flash('部门名称已存在', 'danger')
            return redirect(request.url)
        
        department = Department(name=name, description=description)
        db.session.add(department)
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='create_department',
            target_type='department',
            target_id=department.id,
            details=f"创建部门: {department.name}",
            ip_address=request.remote_addr
        )
        
        flash('部门创建成功', 'success')
        return redirect(url_for('admin.departments'))
    
    return render_template('admin/create_department.html')

@admin.route('/departments/<int:department_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_department(department_id):
    department = Department.query.get_or_404(department_id)
    
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限编辑部门', 'danger')
        return redirect(url_for('admin.departments'))
    
    if request.method == 'POST':
        name = request.form.get('name', department.name).strip()
        description = request.form.get('description', department.description).strip()
        
        if not name:
            flash('部门名称不能为空', 'danger')
            return redirect(request.url)
        
        existing = Department.query.filter_by(name=name).first()
        if existing and existing.id != department_id:
            flash('部门名称已存在', 'danger')
            return redirect(request.url)
        
        department.name = name
        department.description = description
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='edit_department',
            target_type='department',
            target_id=department.id,
            details=f"编辑部门: {department.name}",
            ip_address=request.remote_addr
        )
        
        flash('部门信息已更新', 'success')
        return redirect(url_for('admin.departments'))
    
    return render_template('admin/edit_department.html', department=department)

@admin.route('/roles')
@login_required
def roles():
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    roles = Role.query.all()
    return render_template('admin/roles.html', roles=roles)

@admin.route('/roles/<int:role_id>')
@login_required
def role_detail(role_id):
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    role = Role.query.get_or_404(role_id)
    all_permissions = Permission.query.all()
    role_permission_ids = [rp.permission_id for rp in role.permissions]
    
    return render_template('admin/role_detail.html',
                          role=role,
                          all_permissions=all_permissions,
                          role_permission_ids=role_permission_ids)

@admin.route('/roles/<int:role_id>/permissions', methods=['POST'])
@login_required
def update_role_permissions(role_id):
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('admin.roles'))
    
    role = Role.query.get_or_404(role_id)
    
    RolePermission.query.filter_by(role_id=role_id).delete()
    
    permission_ids = request.form.getlist('permissions')
    for pid in permission_ids:
        rp = RolePermission(role_id=role_id, permission_id=int(pid))
        db.session.add(rp)
    
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='update_role_permissions',
        target_type='role',
        target_id=role.id,
        details=f"更新角色权限: {role.name}",
        ip_address=request.remote_addr
    )
    
    flash('角色权限已更新', 'success')
    return redirect(url_for('admin.role_detail', role_id=role_id))

@admin.route('/documents')
@login_required
def documents():
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', 'active')
    search = request.args.get('search', '').strip()
    
    query = Document.query.filter_by(status=status)
    
    if search:
        query = query.filter(
            or_(
                Document.title.contains(search),
                Document.file_name.contains(search)
            )
        )
    
    pagination = query.order_by(desc(Document.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/documents.html',
                          pagination=pagination,
                          status=status,
                          search=search)

@admin.route('/documents/<int:document_id>/archive', methods=['POST'])
@login_required
def archive_document(document_id):
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('admin.documents'))
    
    document = Document.query.get_or_404(document_id)
    
    if document.status == 'archived':
        flash('文档已归档', 'warning')
        return redirect(url_for('admin.documents'))
    
    archive_reason = request.form.get('archive_reason', '').strip()
    
    archive = DocumentArchive(
        document_id=document_id,
        archive_reason=archive_reason,
        archived_by=current_user.id
    )
    db.session.add(archive)
    
    document.status = 'archived'
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='archive_document',
        target_type='document',
        target_id=document.id,
        details=f"归档文档: {document.title}",
        ip_address=request.remote_addr
    )
    
    flash('文档已归档', 'success')
    return redirect(url_for('admin.documents'))

@admin.route('/documents/<int:document_id>/unarchive', methods=['POST'])
@login_required
def unarchive_document(document_id):
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('admin.documents'))
    
    document = Document.query.get_or_404(document_id)
    
    if document.status != 'archived':
        flash('文档未归档', 'warning')
        return redirect(url_for('admin.documents'))
    
    document.status = 'active'
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='unarchive_document',
        target_type='document',
        target_id=document.id,
        details=f"取消归档文档: {document.title}",
        ip_address=request.remote_addr
    )
    
    flash('文档已取消归档', 'success')
    return redirect(url_for('admin.documents', status='archived'))

@admin.route('/logs')
@login_required
def logs():
    if not (current_user.role and current_user.role.name == 'admin'):
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    user_id = request.args.get('user_id', type=int)
    action = request.args.get('action', '').strip()
    
    query = ActivityLog.query
    
    if user_id:
        query = query.filter_by(user_id=user_id)
    
    if action:
        query = query.filter(ActivityLog.action.contains(action))
    
    pagination = query.order_by(desc(ActivityLog.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/logs.html',
                          pagination=pagination,
                          user_id=user_id,
                          action=action)
