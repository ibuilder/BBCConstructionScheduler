"""
Celery configuration for background task processing.
"""
import os
from celery import Celery

# Celery configuration
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')

def make_celery():
    """Create and configure Celery instance."""
    celery = Celery('construction_scheduler')
    
    # Update configuration
    celery.conf.update(
        broker_url=CELERY_BROKER_URL,
        result_backend=CELERY_RESULT_BACKEND,
        task_serializer='json',
        accept_content=['json'],
        result_serializer='json',
        timezone='UTC',
        enable_utc=True,
        result_expires=3600,  # Results expire after 1 hour
        task_routes={
            'tasks.file_processing.*': {'queue': 'file_processing'},
            'tasks.ai_analysis.*': {'queue': 'ai_analysis'},
            'tasks.reports.*': {'queue': 'reports'},
            'tasks.sync.*': {'queue': 'sync'},
            'tasks.notifications.*': {'queue': 'notifications'},
        },
        worker_prefetch_multiplier=1,
        task_acks_late=True,
        worker_max_tasks_per_child=50,
    )
    
    # Bind task context to Flask app context
    class ContextTask(celery.Task):
        """Make celery tasks work with Flask app context."""
        def __call__(self, *args, **kwargs):
            from app import app
            with app.app_context():
                return self.run(*args, **kwargs)
    
    celery.Task = ContextTask
    return celery

# Create Celery instance
celery = make_celery()

# Import task modules to register tasks
try:
    import tasks.file_processing
    import tasks.ai_analysis  
    import tasks.reports
    import tasks.sync
    import tasks.notifications
except ImportError as e:
    print(f"Warning: Could not import task modules: {e}")