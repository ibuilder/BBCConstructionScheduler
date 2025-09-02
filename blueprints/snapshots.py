"""
Snapshots blueprint for schedule snapshot management.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
import json

from app import db
from models import Project, Task, ScheduleSnapshot
from forms import ScheduleSnapshotForm
# Removed import that doesn't exist yet

snapshots_bp = Blueprint('snapshots', __name__, url_prefix='/snapshots')

@snapshots_bp.route('/projects/<int:project_id>/snapshots')
@login_required
def list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    snapshots = ScheduleSnapshot.query.filter_by(project_id=project_id).order_by(ScheduleSnapshot.created_at.desc()).all()
    return render_template('snapshots/list.html', project=project, snapshots=snapshots)

@snapshots_bp.route('/projects/<int:project_id>/snapshots/create', methods=['POST'])
@login_required
def create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to create snapshots', 'error')
        return redirect(url_for('snapshots.list', project_id=project_id))
    
    form = ScheduleSnapshotForm()
    if form.validate_on_submit():
        # Get current project data for snapshot
        tasks = Task.query.filter_by(project_id=project_id).all()
        snapshot_data = {
            'tasks': [{
                'id': task.id,
                'name': task.name,
                'start_date': task.start_date.isoformat() if task.start_date else None,
                'end_date': task.end_date.isoformat() if task.end_date else None,
                'duration': task.duration,
                'progress': task.progress,
                'status': task.status
            } for task in tasks]
        }
        
        # If this is set as baseline, remove baseline flag from other snapshots
        if form.is_baseline.data:
            ScheduleSnapshot.query.filter_by(project_id=project_id, is_baseline=True).update({'is_baseline': False})
        
        snapshot = ScheduleSnapshot()
        snapshot.name = form.name.data
        snapshot.description = form.description.data
        snapshot.project_id = project_id
        snapshot.created_by_id = current_user.id
        snapshot.is_baseline = form.is_baseline.data
        snapshot.snapshot_data = json.dumps(snapshot_data)
        db.session.add(snapshot)
        db.session.commit()
        flash('Schedule snapshot created successfully!', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'error')
    
    return redirect(url_for('snapshots.list', project_id=project_id))

@snapshots_bp.route('/<int:snapshot_id>/compare')
@login_required
def compare(snapshot_id):
    snapshot = ScheduleSnapshot.query.join(Project).filter(
        ScheduleSnapshot.id == snapshot_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    # Get baseline for comparison
    baseline = ScheduleSnapshot.query.filter_by(
        project_id=snapshot.project_id,
        is_baseline=True
    ).first()
    
    current_tasks = Task.query.filter_by(project_id=snapshot.project_id).all()
    
    return render_template('snapshots/compare.html', 
                         snapshot=snapshot,
                         baseline=baseline,
                         current_tasks=current_tasks)