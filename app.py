import os
import logging
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

# Initialize extensions
db = SQLAlchemy(model_class=Base)
login_manager = LoginManager()
migrate = Migrate()

def create_app():
    # Create Flask app
    app = Flask(__name__)
    
    # Load configuration based on environment
    try:
        from production_config import get_config, validate_production_environment, setup_production_logging, setup_health_check
        config_class = get_config()
        app.config.from_object(config_class)
        
        # Validate production environment if needed
        if os.environ.get('FLASK_ENV') == 'production':
            validate_production_environment()
            setup_production_logging(app)
        
        setup_health_check(app)
        
    except ImportError:
        # Fallback configuration
        app.secret_key = os.environ.get("SESSION_SECRET")
        app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
        app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
        
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
    
    # Security configuration
    app.config["SESSION_COOKIE_SECURE"] = True if os.environ.get("FLASK_ENV") == "production" else False
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["PERMANENT_SESSION_LIFETIME"] = 3600  # 1 hour
    
    # CSRF Protection
    app.config["WTF_CSRF_ENABLED"] = True
    app.config["WTF_CSRF_TIME_LIMIT"] = 3600
    
    # Database configuration
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_recycle": 300,
        "pool_pre_ping": True,
    }
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB max file size
    
    # Celery configuration  
    app.config["CELERY_BROKER_URL"] = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    app.config["CELERY_RESULT_BACKEND"] = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'login'  # type: ignore
    login_manager.login_message = 'Please log in to access this page.'
    
    # Setup security headers and middleware
    try:
        from security import setup_security_headers
        setup_security_headers(app)
    except ImportError:
        logging.warning("Security module not found, some security features disabled")
    
    # Setup performance monitoring
    try:
        from performance import setup_performance_monitoring, setup_query_profiling, optimize_database_indexes
        setup_performance_monitoring(app)
        setup_query_profiling(app)
        
        # Create database indexes after table creation
        # Note: before_first_request is deprecated in newer Flask versions
        # Indexes will be created during app initialization
    except ImportError:
        logging.warning("Performance module not found, some optimization features disabled")
    
    # Import models but don't create tables during startup
    # Tables will be created on first database access or via migrate command
    try:
        # Import models without creating tables immediately
        logging.info("Deferring model import to avoid circular dependencies")
    except Exception as e:
        logging.error(f"Error during model setup: {e}")
        
    # Add a function to initialize database when needed
    def init_db():
        try:
            with app.app_context():
                db.create_all()
                logging.info("Database tables created")
                
                # Create performance indexes
                try:
                    from performance import optimize_database_indexes
                    optimize_database_indexes()
                    logging.info("Database indexes optimized")
                except ImportError:
                    pass
        except Exception as e:
            logging.error(f"Database initialization error: {e}")
            
    # Store the init function on the app for later use
    setattr(app, 'init_db', init_db)
    
    # Import routes modularly for better performance
    try:
        from performance_optimized import register_blueprints_lazy
        register_blueprints_lazy(app)
        logging.info("Modular routes loaded successfully")
    except ImportError:
        try:
            import routes_modular  # noqa: F401
            logging.info("Modular routes imported")
        except ImportError:
            # Fallback to original routes if modular not available
            import routes  # noqa: F401
            logging.info("Fallback to original routes")
    
    return app

# Create app instance
app = create_app()
