from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from app.main import main
from app.models import Document, BorrowRequest, User, Department
from app import db
from datetime import datetime, timedelta
from sqlalchemy import desc

@main.route('/')
@main.route('/index')
@login_required
def index():
    recent_documents = Document.query.filter_by(status='active')\
        .order_by(desc(Document.created_at)).limit(10).all()
    
    my_documents = Document.query.filter_by(owner_id=current_user.id, status='active')\
        .order_by(desc(Document.created_at)).limit(5).all()
    
    pending_approvals = []
    if current_user.role and current_user.role.name in ['admin', 'approver', 'department_admin']:
        pending_approvals = BorrowRequest.query.filter_by(status='pending')\
            .order_by(desc(BorrowRequest.created_at)).limit(10).all()
    
    my_borrow_requests = BorrowRequest.query.filter_by(requester_id=current_user.id)\
        .order_by(desc(BorrowRequest.created_at)).limit(5).all()
    
    total_documents = Document.query.filter_by(status='active').count()
    total_users = User.query.filter_by(is_active=True).count()
    total_borrow_requests = BorrowRequest.query.count()
    pending_count = BorrowRequest.query.filter_by(status='pending').count()
    
    return render_template('index.html',
                          recent_documents=recent_documents,
                          my_documents=my_documents,
                          pending_approvals=pending_approvals,
                          my_borrow_requests=my_borrow_requests,
                          total_documents=total_documents,
                          total_users=total_users,
                          total_borrow_requests=total_borrow_requests,
                          pending_count=pending_count)

@main.route('/dashboard')
@login_required
def dashboard():
    return redirect(url_for('main.index'))

@main.route('/search')
@login_required
def search():
    query = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    if not query:
        flash('请输入搜索关键词', 'warning')
        return redirect(url_for('main.index'))
    
    documents = Document.query.filter(
        Document.status == 'active',
        (Document.title.contains(query)) | 
        (Document.description.contains(query)) |
        (Document.file_name.contains(query))
    ).order_by(desc(Document.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('search_results.html',
                          documents=documents,
                          query=query)

@main.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user)

@main.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        current_user.full_name = request.form.get('full_name', '')
        current_user.phone = request.form.get('phone', '')
        current_user.email = request.form.get('email', current_user.email)
        
        password = request.form.get('password')
        if password:
            confirm_password = request.form.get('confirm_password')
            if password == confirm_password:
                current_user.password = password
            else:
                flash('两次输入的密码不一致', 'danger')
                return redirect(url_for('main.edit_profile'))
        
        db.session.commit()
        flash('个人信息已更新', 'success')
        return redirect(url_for('main.profile'))
    
    return render_template('edit_profile.html', user=current_user)
