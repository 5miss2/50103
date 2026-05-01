from datetime import datetime, timedelta
from flask import render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from app.borrow import borrow
from app.models import BorrowRequest, Approval, Document, User, Department, ActivityLog
from app import db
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

@borrow.route('/')
@borrow.route('/list')
@login_required
def list():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    is_my_requests = request.args.get('my', 'false') == 'true'
    
    query = BorrowRequest.query
    
    if is_my_requests:
        query = query.filter_by(requester_id=current_user.id)
    elif current_user.role and current_user.role.name in ['admin', 'approver', 'department_admin']:
        pass
    else:
        query = query.filter_by(requester_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(desc(BorrowRequest.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('borrow/list.html',
                          pagination=pagination,
                          status=status,
                          is_my_requests=is_my_requests)

@borrow.route('/my')
@login_required
def my_requests():
    return redirect(url_for('borrow.list', my='true'))

@borrow.route('/pending')
@login_required
def pending_approvals():
    if not (current_user.role and current_user.role.name in ['admin', 'approver', 'department_admin']):
        flash('您没有审批权限', 'danger')
        return redirect(url_for('borrow.list'))
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    query = BorrowRequest.query.filter_by(status='pending')
    
    if current_user.role and current_user.role.name == 'department_admin':
        query = query.join(Document).filter(
            Document.department_id == current_user.department_id
        )
    
    pagination = query.order_by(desc(BorrowRequest.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('borrow/pending.html', pagination=pagination)

@borrow.route('/create/<int:document_id>', methods=['GET', 'POST'])
@login_required
def create(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_view(current_user):
        flash('您没有权限借阅此文档', 'danger')
        return redirect(url_for('documents.list'))
    
    existing_request = BorrowRequest.query.filter(
        BorrowRequest.document_id == document_id,
        BorrowRequest.requester_id == current_user.id,
        BorrowRequest.status.in_(['pending', 'approved'])
    ).first()
    
    if existing_request:
        flash('您已有待处理或已批准的借阅申请', 'warning')
        return redirect(url_for('borrow.detail', request_id=existing_request.id))
    
    if request.method == 'POST':
        purpose = request.form.get('purpose', '').strip()
        borrow_type = request.form.get('borrow_type', 'view')
        start_date_str = request.form.get('start_date')
        end_date_str = request.form.get('end_date')
        
        if not purpose:
            flash('请填写借阅目的', 'danger')
            return redirect(request.url)
        
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d') if start_date_str else datetime.now()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d') if end_date_str else start_date + timedelta(days=7)
        except ValueError:
            flash('日期格式错误，请使用 YYYY-MM-DD 格式', 'danger')
            return redirect(request.url)
        
        borrow_request = BorrowRequest(
            document_id=document_id,
            requester_id=current_user.id,
            purpose=purpose,
            borrow_type=borrow_type,
            start_date=start_date,
            end_date=end_date,
            status='pending'
        )
        
        db.session.add(borrow_request)
        db.session.flush()
        
        approvers = User.query.join(User.role).filter(
            User.is_active == True,
            (User.role.has(name='admin')) | 
            (User.role.has(name='approver')) |
            (
                (User.role.has(name='department_admin')) &
                (User.department_id == document.department_id)
            )
        ).all()
        
        for i, approver in enumerate(approvers[:3], 1):
            approval = Approval(
                borrow_request_id=borrow_request.id,
                approver_id=approver.id,
                approval_order=i,
                status='pending'
            )
            db.session.add(approval)
        
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='create_borrow_request',
            target_type='borrow_request',
            target_id=borrow_request.id,
            details=f"申请借阅: {document.title}",
            ip_address=request.remote_addr
        )
        
        flash('借阅申请已提交，请等待审批', 'success')
        return redirect(url_for('borrow.detail', request_id=borrow_request.id))
    
    return render_template('borrow/create.html', document=document)

@borrow.route('/<int:request_id>')
@login_required
def detail(request_id):
    borrow_request = BorrowRequest.query.get_or_404(request_id)
    
    if not (current_user.id == borrow_request.requester_id or
            (current_user.role and current_user.role.name in ['admin', 'approver']) or
            (current_user.role and current_user.role.name == 'department_admin' and
             borrow_request.document.department_id == current_user.department_id)):
        flash('您没有权限查看此申请', 'danger')
        return redirect(url_for('borrow.list'))
    
    approvals = Approval.query.filter_by(borrow_request_id=request_id)\
        .order_by(Approval.approval_order).all()
    
    return render_template('borrow/detail.html',
                          borrow_request=borrow_request,
                          approvals=approvals)

@borrow.route('/<int:request_id>/approve', methods=['POST'])
@login_required
def approve(request_id):
    borrow_request = BorrowRequest.query.get_or_404(request_id)
    
    if borrow_request.status != 'pending':
        flash('此申请已被处理', 'warning')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    my_approval = Approval.query.filter_by(
        borrow_request_id=request_id,
        approver_id=current_user.id,
        status='pending'
    ).first()
    
    if not my_approval:
        flash('您没有权限审批此申请', 'danger')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    comment = request.form.get('comment', '').strip()
    
    my_approval.status = 'approved'
    my_approval.comment = comment
    my_approval.approved_at = datetime.utcnow()
    
    all_approvals = Approval.query.filter_by(borrow_request_id=request_id).all()
    pending_approvals = [a for a in all_approvals if a.status == 'pending']
    
    if not pending_approvals:
        borrow_request.status = 'approved'
    
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='approve_borrow_request',
        target_type='borrow_request',
        target_id=borrow_request.id,
        details=f"批准借阅申请: {borrow_request.document.title}",
        ip_address=request.remote_addr
    )
    
    flash('借阅申请已批准', 'success')
    return redirect(url_for('borrow.detail', request_id=request_id))

@borrow.route('/<int:request_id>/reject', methods=['POST'])
@login_required
def reject(request_id):
    borrow_request = BorrowRequest.query.get_or_404(request_id)
    
    if borrow_request.status != 'pending':
        flash('此申请已被处理', 'warning')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    my_approval = Approval.query.filter_by(
        borrow_request_id=request_id,
        approver_id=current_user.id,
        status='pending'
    ).first()
    
    if not my_approval:
        flash('您没有权限审批此申请', 'danger')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    comment = request.form.get('comment', '').strip()
    
    if not comment:
        flash('请填写拒绝原因', 'danger')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    my_approval.status = 'rejected'
    my_approval.comment = comment
    my_approval.approved_at = datetime.utcnow()
    
    borrow_request.status = 'rejected'
    
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='reject_borrow_request',
        target_type='borrow_request',
        target_id=borrow_request.id,
        details=f"拒绝借阅申请: {borrow_request.document.title}",
        ip_address=request.remote_addr
    )
    
    flash('借阅申请已拒绝', 'warning')
    return redirect(url_for('borrow.detail', request_id=request_id))

@borrow.route('/<int:request_id>/cancel', methods=['POST'])
@login_required
def cancel(request_id):
    borrow_request = BorrowRequest.query.get_or_404(request_id)
    
    if borrow_request.requester_id != current_user.id:
        flash('您没有权限取消此申请', 'danger')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    if borrow_request.status not in ['pending']:
        flash('此申请无法取消', 'warning')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    borrow_request.status = 'cancelled'
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='cancel_borrow_request',
        target_type='borrow_request',
        target_id=borrow_request.id,
        details=f"取消借阅申请: {borrow_request.document.title}",
        ip_address=request.remote_addr
    )
    
    flash('借阅申请已取消', 'info')
    return redirect(url_for('borrow.my_requests'))

@borrow.route('/<int:request_id>/return', methods=['POST'])
@login_required
def return_document(request_id):
    borrow_request = BorrowRequest.query.get_or_404(request_id)
    
    if borrow_request.requester_id != current_user.id and \
       not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    if borrow_request.status != 'approved':
        flash('此申请状态不支持归还操作', 'warning')
        return redirect(url_for('borrow.detail', request_id=request_id))
    
    borrow_request.status = 'returned'
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='return_document',
        target_type='borrow_request',
        target_id=borrow_request.id,
        details=f"归还文档: {borrow_request.document.title}",
        ip_address=request.remote_addr
    )
    
    flash('文档已归还', 'success')
    return redirect(url_for('borrow.detail', request_id=request_id))
