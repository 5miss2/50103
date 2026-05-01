import os
import uuid
from datetime import datetime
from flask import render_template, redirect, url_for, request, flash, send_file, jsonify, Response
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.documents import documents
from app.models import Document, DocumentVersion, DocumentCategory, Tag, DocumentTag, Department, ActivityLog
from app import db
from config import Config
from sqlalchemy import desc, or_

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

def get_file_type(filename):
    if '.' in filename:
        ext = filename.rsplit('.', 1)[1].lower()
        if ext in ['pdf']:
            return 'pdf'
        elif ext in ['doc', 'docx']:
            return 'word'
        elif ext in ['xls', 'xlsx']:
            return 'excel'
        elif ext in ['ppt', 'pptx']:
            return 'ppt'
        elif ext in ['txt']:
            return 'text'
        elif ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
            return 'image'
    return 'other'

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

@documents.route('/')
@documents.route('/list')
@login_required
def list():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    category_id = request.args.get('category_id', type=int)
    search = request.args.get('search', '').strip()
    sort_by = request.args.get('sort_by', 'created_at')
    sort_order = request.args.get('sort_order', 'desc')
    
    query = Document.query.filter_by(status='active')
    
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        query = query.filter(
            or_(
                Document.is_public == True,
                Document.owner_id == current_user.id,
                Document.department_id == current_user.department_id
            )
        )
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    if search:
        query = query.filter(
            or_(
                Document.title.contains(search),
                Document.description.contains(search),
                Document.file_name.contains(search)
            )
        )
    
    if sort_order == 'asc':
        query = query.order_by(getattr(Document, sort_by))
    else:
        query = query.order_by(desc(getattr(Document, sort_by)))
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    categories = DocumentCategory.query.filter_by(parent_id=None).all()
    
    return render_template('documents/list.html',
                          pagination=pagination,
                          categories=categories,
                          current_category=category_id,
                          search=search,
                          sort_by=sort_by,
                          sort_order=sort_order)

@documents.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    categories = DocumentCategory.query.all()
    departments = Department.query.all()
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category_id = request.form.get('category_id', type=int)
        department_id = request.form.get('department_id', type=int)
        is_public = request.form.get('is_public') == 'on'
        tags_input = request.form.get('tags', '').strip()
        
        if 'file' not in request.files:
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('请选择要上传的文件', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            original_filename = secure_filename(file.filename)
            file_ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
            unique_filename = f"{uuid.uuid4()}.{file_ext}" if file_ext else str(uuid.uuid4())
            
            upload_dir = Config.UPLOAD_FOLDER
            if not os.path.exists(upload_dir):
                os.makedirs(upload_dir)
            
            file_path = os.path.join(upload_dir, unique_filename)
            file.save(file_path)
            
            file_size = os.path.getsize(file_path)
            file_type = get_file_type(original_filename)
            
            document = Document(
                title=title if title else original_filename,
                description=description,
                file_name=original_filename,
                file_path=file_path,
                file_size=file_size,
                file_type=file_type,
                category_id=category_id,
                owner_id=current_user.id,
                department_id=department_id if department_id else current_user.department_id,
                is_public=is_public
            )
            
            db.session.add(document)
            db.session.flush()
            
            version = DocumentVersion(
                document_id=document.id,
                version_number=1,
                file_path=file_path,
                file_size=file_size,
                change_description='初始版本',
                uploader_id=current_user.id
            )
            db.session.add(version)
            
            if tags_input:
                tag_names = [t.strip() for t in tags_input.split(',') if t.strip()]
                for tag_name in tag_names:
                    tag = Tag.query.filter_by(name=tag_name).first()
                    if not tag:
                        tag = Tag(name=tag_name)
                        db.session.add(tag)
                        db.session.flush()
                    
                    doc_tag = DocumentTag(document_id=document.id, tag_id=tag.id)
                    db.session.add(doc_tag)
            
            db.session.commit()
            
            log_activity(
                user_id=current_user.id,
                action='upload_document',
                target_type='document',
                target_id=document.id,
                details=f"上传文档: {document.title}",
                ip_address=request.remote_addr
            )
            
            flash('文档上传成功', 'success')
            return redirect(url_for('documents.detail', document_id=document.id))
        
        else:
            flash('不支持的文件格式', 'danger')
            return redirect(request.url)
    
    return render_template('documents/upload.html',
                          categories=categories,
                          departments=departments)

@documents.route('/<int:document_id>')
@login_required
def detail(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_view(current_user):
        flash('您没有权限查看此文档', 'danger')
        return redirect(url_for('documents.list'))
    
    document.view_count += 1
    db.session.commit()
    
    versions = DocumentVersion.query.filter_by(document_id=document.id)\
        .order_by(desc(DocumentVersion.version_number)).all()
    
    tags = [dt.tag for dt in document.tags]
    
    return render_template('documents/detail.html',
                          document=document,
                          versions=versions,
                          tags=tags)

@documents.route('/<int:document_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_edit(current_user):
        flash('您没有权限编辑此文档', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    categories = DocumentCategory.query.all()
    departments = Department.query.all()
    tags = [dt.tag.name for dt in document.tags]
    
    if request.method == 'POST':
        document.title = request.form.get('title', document.title).strip()
        document.description = request.form.get('description', document.description).strip()
        document.category_id = request.form.get('category_id', document.category_id, type=int)
        document.department_id = request.form.get('department_id', document.department_id, type=int)
        document.is_public = request.form.get('is_public') == 'on'
        
        tags_input = request.form.get('tags', '').strip()
        if tags_input:
            DocumentTag.query.filter_by(document_id=document.id).delete()
            tag_names = [t.strip() for t in tags_input.split(',') if t.strip()]
            for tag_name in tag_names:
                tag = Tag.query.filter_by(name=tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name)
                    db.session.add(tag)
                    db.session.flush()
                
                doc_tag = DocumentTag(document_id=document.id, tag_id=tag.id)
                db.session.add(doc_tag)
        
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='edit_document',
            target_type='document',
            target_id=document.id,
            details=f"编辑文档: {document.title}",
            ip_address=request.remote_addr
        )
        
        flash('文档信息已更新', 'success')
        return redirect(url_for('documents.detail', document_id=document.id))
    
    return render_template('documents/edit.html',
                          document=document,
                          categories=categories,
                          departments=departments,
                          tags=','.join(tags))

@documents.route('/<int:document_id>/new_version', methods=['POST'])
@login_required
def new_version(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_edit(current_user):
        flash('您没有权限更新此文档', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    if 'file' not in request.files:
        flash('请选择要上传的文件', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    file = request.files['file']
    
    if file.filename == '':
        flash('请选择要上传的文件', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    if file and allowed_file(file.filename):
        original_filename = secure_filename(file.filename)
        file_ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        unique_filename = f"{uuid.uuid4()}.{file_ext}" if file_ext else str(uuid.uuid4())
        
        upload_dir = Config.UPLOAD_FOLDER
        if not os.path.exists(upload_dir):
            os.makedirs(upload_dir)
        
        file_path = os.path.join(upload_dir, unique_filename)
        file.save(file_path)
        
        file_size = os.path.getsize(file_path)
        change_description = request.form.get('change_description', '').strip()
        
        new_version_number = document.current_version + 1
        
        version = DocumentVersion(
            document_id=document.id,
            version_number=new_version_number,
            file_path=file_path,
            file_size=file_size,
            change_description=change_description if change_description else f'版本 {new_version_number}',
            uploader_id=current_user.id
        )
        db.session.add(version)
        
        document.current_version = new_version_number
        document.file_path = file_path
        document.file_size = file_size
        document.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='new_version',
            target_type='document',
            target_id=document.id,
            details=f"创建新版本: {new_version_number}",
            ip_address=request.remote_addr
        )
        
        flash(f'新版本 {new_version_number} 已上传', 'success')
        return redirect(url_for('documents.detail', document_id=document.id))
    
    else:
        flash('不支持的文件格式', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))

@documents.route('/<int:document_id>/download')
@login_required
def download(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_view(current_user):
        flash('您没有权限下载此文档', 'danger')
        return redirect(url_for('documents.list'))
    
    document.download_count += 1
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='download_document',
        target_type='document',
        target_id=document.id,
        details=f"下载文档: {document.title}",
        ip_address=request.remote_addr
    )
    
    return send_file(
        document.file_path,
        download_name=document.file_name,
        as_attachment=True
    )

@documents.route('/<int:document_id>/version/<int:version_id>/download')
@login_required
def download_version(document_id, version_id):
    document = Document.query.get_or_404(document_id)
    version = DocumentVersion.query.get_or_404(version_id)
    
    if version.document_id != document_id:
        flash('版本信息不匹配', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    if not document.can_view(current_user):
        flash('您没有权限下载此文档', 'danger')
        return redirect(url_for('documents.list'))
    
    log_activity(
        user_id=current_user.id,
        action='download_version',
        target_type='document_version',
        target_id=version.id,
        details=f"下载版本 {version.version_number}: {document.title}",
        ip_address=request.remote_addr
    )
    
    return send_file(
        version.file_path,
        download_name=f"v{version.version_number}_{document.file_name}",
        as_attachment=True
    )

@documents.route('/<int:document_id>/preview')
@login_required
def preview(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_view(current_user):
        flash('您没有权限预览此文档', 'danger')
        return redirect(url_for('documents.list'))
    
    return render_template('documents/preview.html', document=document)

@documents.route('/<int:document_id>/preview_content')
@login_required
def preview_content(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not document.can_view(current_user):
        return jsonify({'error': '没有权限'}), 403
    
    file_ext = document.get_file_extension()
    
    if file_ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
        return send_file(document.file_path, mimetype=f'image/{file_ext}')
    
    elif file_ext == 'txt':
        with open(document.file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        return Response(content, mimetype='text/plain')
    
    elif file_ext == 'pdf':
        return send_file(document.file_path, mimetype='application/pdf')
    
    else:
        return jsonify({
            'error': '不支持的文件格式',
            'message': f'{file_ext.upper()} 文件请下载后查看'
        }), 400

@documents.route('/<int:document_id>/delete', methods=['POST'])
@login_required
def delete(document_id):
    document = Document.query.get_or_404(document_id)
    
    if not (current_user.role and current_user.role.name in ['admin', 'approver']) and \
       document.owner_id != current_user.id:
        flash('您没有权限删除此文档', 'danger')
        return redirect(url_for('documents.detail', document_id=document_id))
    
    document.status = 'deleted'
    db.session.commit()
    
    log_activity(
        user_id=current_user.id,
        action='delete_document',
        target_type='document',
        target_id=document.id,
        details=f"删除文档: {document.title}",
        ip_address=request.remote_addr
    )
    
    flash('文档已删除', 'success')
    return redirect(url_for('documents.list'))

@documents.route('/categories')
@login_required
def categories():
    parent_categories = DocumentCategory.query.filter_by(parent_id=None).all()
    return render_template('documents/categories.html', categories=parent_categories)

@documents.route('/categories/create', methods=['GET', 'POST'])
@login_required
def create_category():
    if not (current_user.role and current_user.role.name in ['admin', 'approver']):
        flash('您没有权限创建分类', 'danger')
        return redirect(url_for('documents.categories'))
    
    parent_categories = DocumentCategory.query.filter_by(parent_id=None).all()
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        parent_id = request.form.get('parent_id', type=int)
        description = request.form.get('description', '').strip()
        
        if not name:
            flash('分类名称不能为空', 'danger')
            return redirect(request.url)
        
        category = DocumentCategory(
            name=name,
            parent_id=parent_id if parent_id else None,
            description=description
        )
        
        db.session.add(category)
        db.session.commit()
        
        log_activity(
            user_id=current_user.id,
            action='create_category',
            target_type='category',
            target_id=category.id,
            details=f"创建分类: {category.name}",
            ip_address=request.remote_addr
        )
        
        flash('分类创建成功', 'success')
        return redirect(url_for('documents.categories'))
    
    return render_template('documents/create_category.html', parent_categories=parent_categories)
