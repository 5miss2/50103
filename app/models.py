from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class Department(db.Model):
    __tablename__ = 'departments'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    users = db.relationship('User', backref='department', lazy='dynamic')
    documents = db.relationship('Document', backref='department', lazy='dynamic')
    
    def __repr__(self):
        return f'<Department {self.name}>'

class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    users = db.relationship('User', backref='role', lazy='dynamic')
    permissions = db.relationship('RolePermission', backref='role', lazy='dynamic')
    
    def __repr__(self):
        return f'<Role {self.name}>'

class Permission(db.Model):
    __tablename__ = 'permissions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    module = db.Column(db.String(50))  # 权限所属模块：用户管理、文档管理等
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    roles = db.relationship('RolePermission', backref='permission', lazy='dynamic')
    
    def __repr__(self):
        return f'<Permission {self.name}>'

class RolePermission(db.Model):
    __tablename__ = 'role_permissions'
    
    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    permission_id = db.Column(db.Integer, db.ForeignKey('permissions.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('role_id', 'permission_id'),)
    
    def __repr__(self):
        return f'<RolePermission role_id={self.role_id}, permission_id={self.permission_id}>'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    documents = db.relationship('Document', backref='owner', lazy='dynamic')
    versions = db.relationship('DocumentVersion', backref='uploader', lazy='dynamic')
    borrow_requests = db.relationship('BorrowRequest', backref='requester', lazy='dynamic')
    approvals = db.relationship('Approval', backref='approver', lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_permission(self, permission_name):
        if not self.role:
            return False
        
        from app.models import RolePermission, Permission
        
        result = db.session.query(Permission).join(
            RolePermission,
            RolePermission.permission_id == Permission.id
        ).filter(
            RolePermission.role_id == self.role_id,
            Permission.name == permission_name
        ).first()
        
        return result is not None
    
    def get_all_permissions(self):
        if not self.role:
            return []
        
        from app.models import RolePermission, Permission
        
        permissions = db.session.query(Permission).join(
            RolePermission,
            RolePermission.permission_id == Permission.id
        ).filter(
            RolePermission.role_id == self.role_id
        ).all()
        
        return [p.name for p in permissions]
    
    def is_admin(self):
        return self.role and self.role.name == 'admin'
    
    def is_approver(self):
        return self.role and self.role.name in ['admin', 'approver']
    
    def is_department_admin(self):
        return self.role and self.role.name in ['admin', 'approver', 'department_admin']
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class DocumentCategory(db.Model):
    __tablename__ = 'document_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('document_categories.id'))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    parent = db.relationship('DocumentCategory', remote_side=[id], backref='children')
    documents = db.relationship('Document', backref='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<DocumentCategory {self.name}>'

class Document(db.Model):
    __tablename__ = 'documents'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    file_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)  # 字节数
    file_type = db.Column(db.String(50))  # pdf, docx, jpg等
    category_id = db.Column(db.Integer, db.ForeignKey('document_categories.id'))
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'))
    is_public = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='active')  # active, archived, deleted
    current_version = db.Column(db.Integer, default=1)
    view_count = db.Column(db.Integer, default=0)
    download_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    versions = db.relationship('DocumentVersion', backref='document', lazy='dynamic', order_by='DocumentVersion.version_number.desc()')
    tags = db.relationship('DocumentTag', backref='document', lazy='dynamic')
    borrow_requests = db.relationship('BorrowRequest', backref='document', lazy='dynamic')
    
    def get_file_extension(self):
        return self.file_name.split('.')[-1].lower() if '.' in self.file_name else ''
    
    def can_view(self, user):
        if not user.is_authenticated:
            return False
        
        if self.is_public:
            return True
        
        if user.id == self.owner_id:
            return True
        
        if user.is_approver():
            return True
        
        if user.department_id == self.department_id and user.is_department_admin():
            return True
        
        if user.has_permission('view_all_documents'):
            return True
        
        return False
    
    def can_edit(self, user):
        if not user.is_authenticated:
            return False
        
        if user.id == self.owner_id:
            return True
        
        if user.is_approver():
            return True
        
        if user.department_id == self.department_id and user.is_department_admin():
            return True
        
        if user.has_permission('edit_documents'):
            return True
        
        return False
    
    def can_download(self, user):
        if not user.is_authenticated:
            return False
        
        if self.can_view(user):
            return True
        
        if user.has_permission('download_documents'):
            return True
        
        return False
    
    def __repr__(self):
        return f'<Document {self.title}>'

class DocumentVersion(db.Model):
    __tablename__ = 'document_versions'
    
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    version_number = db.Column(db.Integer, nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    change_description = db.Column(db.Text)
    uploader_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('document_id', 'version_number'),)
    
    def __repr__(self):
        return f'<DocumentVersion document_id={self.document_id}, version={self.version_number}>'

class Tag(db.Model):
    __tablename__ = 'tags'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    documents = db.relationship('DocumentTag', backref='tag', lazy='dynamic')
    
    def __repr__(self):
        return f'<Tag {self.name}>'

class DocumentTag(db.Model):
    __tablename__ = 'document_tags'
    
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    tag_id = db.Column(db.Integer, db.ForeignKey('tags.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('document_id', 'tag_id'),)
    
    def __repr__(self):
        return f'<DocumentTag document_id={self.document_id}, tag_id={self.tag_id}>'

class BorrowRequest(db.Model):
    __tablename__ = 'borrow_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    purpose = db.Column(db.Text, nullable=False)
    borrow_type = db.Column(db.String(20), default='view')  # view, download, edit
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected, returned
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    approvals = db.relationship('Approval', backref='borrow_request', lazy='dynamic')
    
    def __repr__(self):
        return f'<BorrowRequest id={self.id}, status={self.status}>'

class Approval(db.Model):
    __tablename__ = 'approvals'
    
    id = db.Column(db.Integer, primary_key=True)
    borrow_request_id = db.Column(db.Integer, db.ForeignKey('borrow_requests.id'), nullable=False)
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    approval_order = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    comment = db.Column(db.Text)
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Approval id={self.id}, status={self.status}>'

class DocumentArchive(db.Model):
    __tablename__ = 'document_archives'
    
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    archive_reason = db.Column(db.Text)
    archived_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    archived_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<DocumentArchive document_id={self.document_id}>'

class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(100), nullable=False)
    target_type = db.Column(db.String(50))  # document, user, borrow_request等
    target_id = db.Column(db.Integer)
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ActivityLog user_id={self.user_id}, action={self.action}>'
