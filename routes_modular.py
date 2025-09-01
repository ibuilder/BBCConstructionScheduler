"""
Modular routes file using blueprints for improved performance and organization.
"""

from app import app
from blueprints.auth import auth_bp
from blueprints.main import main_bp
from blueprints.projects import projects_bp
from blueprints.tasks import tasks_bp
from blueprints.scheduling import scheduling_bp
from blueprints.resources import resources_bp
from blueprints.snapshots import snapshots_bp
from blueprints.api import api_bp

# Register all blueprints
app.register_blueprint(main_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(projects_bp)
app.register_blueprint(tasks_bp)
app.register_blueprint(scheduling_bp)
app.register_blueprint(resources_bp)
app.register_blueprint(snapshots_bp)
app.register_blueprint(api_bp)