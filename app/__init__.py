from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager, current_user
from flask_bcrypt import Bcrypt
from flask_principal import Principal, Permission, RoleNeed, UserNeed, identity_loaded
from config import config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.session_protection = 'strong'

bcrypt = Bcrypt()
principals = Principal()

admin_permission = Permission(RoleNeed('admin'))
approver_permission = Permission(RoleNeed('approver'))
department_admin_permission = Permission(RoleNeed('department_admin'))

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    principals.init_app(app)
    
    from .main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from .auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from .documents import documents as documents_blueprint
    app.register_blueprint(documents_blueprint, url_prefix='/documents')
    
    from .borrow import borrow as borrow_blueprint
    app.register_blueprint(borrow_blueprint, url_prefix='/borrow')
    
    from .admin import admin as admin_blueprint
    app.register_blueprint(admin_blueprint, url_prefix='/admin')
    
    from .context_processors import inject_permissions
    app.context_processor(inject_permissions)
    
    return app

@identity_loaded.connect
def on_identity_loaded(sender, identity):
    if hasattr(current_user, 'id'):
        identity.provides.add(UserNeed(current_user.id))
    
    if hasattr(current_user, 'role') and current_user.role:
        identity.provides.add(RoleNeed(current_user.role.name))

from app import models
