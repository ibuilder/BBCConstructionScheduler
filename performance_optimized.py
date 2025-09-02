"""
Performance optimization module with lazy loading and caching.
"""

import functools
from flask import g
from werkzeug.local import LocalProxy

# Lazy import helpers
def lazy_import(module_name):
    """Lazy import decorator for heavy modules."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not hasattr(g, f'_lazy_{module_name}'):
                if module_name == 'plotly':
                    import plotly.graph_objects as go
                    import plotly.express as px
                    setattr(g, f'_lazy_{module_name}', {'go': go, 'px': px})
                elif module_name == 'pandas':
                    import pandas as pd
                    setattr(g, f'_lazy_{module_name}', pd)
                elif module_name == 'numpy':
                    import numpy as np
                    setattr(g, f'_lazy_{module_name}', np)
            return func(*args, **kwargs)
        return wrapper
    return decorator

# Lazy loading proxies
@lazy_import('plotly')
def get_plotly():
    return getattr(g, '_lazy_plotly', None)

@lazy_import('pandas')
def get_pandas():
    return getattr(g, '_lazy_pandas', None)

@lazy_import('numpy')
def get_numpy():
    return getattr(g, '_lazy_numpy', None)

# Performance monitoring decorator
def monitor_performance(func):
    """Monitor function execution time."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        import time
        start_time = time.time()
        result = func(*args, **kwargs)
        execution_time = time.time() - start_time
        
        # Log slow operations (> 1 second)
        if execution_time > 1.0:
            import logging
            logging.warning(f"Slow operation detected: {func.__name__} took {execution_time:.2f}s")
        
        return result
    return wrapper

# Cache configuration
class CacheConfig:
    """Cache configuration settings for improved performance."""
    
    # Query result cache timeout (in seconds)
    QUERY_CACHE_TIMEOUT = 300  # 5 minutes
    
    # Template cache settings
    TEMPLATE_CACHE_ENABLED = True
    
    # Static file cache settings
    STATIC_CACHE_MAX_AGE = 3600  # 1 hour

# Database query optimization
def optimize_db_query(query):
    """Optimize database queries for better performance."""
    # Add eager loading for commonly accessed relationships
    from sqlalchemy.orm import joinedload
    from models import Task, Project, User, Resource
    
    if hasattr(query, 'options'):
        # Common eager loading patterns
        if 'Task' in str(query):
            query = query.options(
                joinedload(Task.assigned_to),
                joinedload(Task.phase),
                joinedload(Task.project)
            )
        elif 'Project' in str(query):
            query = query.options(
                joinedload(Project.project_manager),
                joinedload(Project.company)
            )
    
    return query

# Memory usage optimization
def optimize_memory_usage():
    """Optimize memory usage by cleaning up unused objects."""
    import gc
    gc.collect()

# Blueprint lazy loading
def register_blueprints_lazy(app):
    """Register blueprints with lazy loading."""
    
    # Import and register blueprints only when needed
    from blueprints.auth import auth_bp
    from blueprints.main import main_bp
    from blueprints.projects import projects_bp
    from blueprints.tasks import tasks_bp
    from blueprints.scheduling import scheduling_bp
    from blueprints.resources import resources_bp
    from blueprints.snapshots import snapshots_bp
    from blueprints.api import api_bp
    from blueprints.reports import reports_bp
    from blueprints.file_manager import file_manager_bp
    from blueprints.bim import bim_bp
    from blueprints.enhanced_import_export import enhanced_import_export_bp
    from blueprints.enhanced_api import enhanced_api_bp
    from blueprints.api_docs import api_docs_bp
    from blueprints.predictive_scheduling import predictive_bp
    from blueprints.admin import admin_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(scheduling_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(snapshots_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(file_manager_bp)
    app.register_blueprint(bim_bp)
    app.register_blueprint(enhanced_import_export_bp)
    app.register_blueprint(enhanced_api_bp)
    app.register_blueprint(api_docs_bp)
    app.register_blueprint(predictive_bp)
    app.register_blueprint(admin_bp)