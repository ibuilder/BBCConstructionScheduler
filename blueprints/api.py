"""
API blueprint for AJAX endpoints.
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user

from app import db
from models import Project, Task

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/tasks/<int:task_id>/update-status', methods=['POST'])
@login_required
def update_task_status(task_id):
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    json_data = request.json or {}
    status = json_data.get('status')
    progress = json_data.get('progress', 0)
    
    if status in ['not_started', 'in_progress', 'completed', 'on_hold']:
        task.status = status
        task.progress = float(progress)
        
        # Auto-update pull planning status
        if status == 'completed':
            task.did_do = True
        elif status == 'in_progress':
            task.will_do = True
        
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'error': 'Invalid status'}), 400

@api_bp.route('/pull-planning/<int:task_id>/update', methods=['POST'])
@login_required
def update_pull_planning(task_id):
    task = Task.query.join(Project).filter(
        Task.id == task_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    data = request.json or {}
    task.can_do = data.get('can_do', task.can_do)
    task.will_do = data.get('will_do', task.will_do)
    task.did_do = data.get('did_do', task.did_do)
    
    if 'constraints' in data and data['constraints'] is not None:
        task.constraints = data['constraints']
    
    db.session.commit()
    return jsonify({'success': True})