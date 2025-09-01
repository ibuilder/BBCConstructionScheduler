"""
File management blueprint for import/export functionality.
"""

import os
import tempfile
from flask import Blueprint, request, redirect, url_for, flash, send_file, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

file_manager_bp = Blueprint('file_manager', __name__, url_prefix='/file-manager')

ALLOWED_EXTENSIONS = {'mpp', 'xer', 'xml', 'xlsx'}

def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@file_manager_bp.route('/projects/<int:project_id>/import', methods=['POST'])
@login_required
def import_file(project_id):
    """Import project file (MPP or XER)."""
    from models import Project, ScheduleSnapshot
    from file_import_export import import_project_file, FileImportError
    from utils import create_schedule_snapshot
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to import files', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    file = request.files['file']
    
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    if not allowed_file(file.filename):
        flash('File type not supported. Please upload .mpp, .xer, .xml, or .xlsx files.', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    try:
        # Get database instance
        db = current_app.extensions['sqlalchemy']
        
        # Create snapshot before import for rollback capability
        snapshot_data = create_schedule_snapshot(project_id)
        backup_snapshot = ScheduleSnapshot()
        backup_snapshot.name = f"Pre-import backup - {file.filename}"
        backup_snapshot.description = f"Automatic backup before importing {file.filename}"
        backup_snapshot.project_id = project_id
        backup_snapshot.created_by_id = current_user.id
        backup_snapshot.is_baseline = False
        backup_snapshot.snapshot_data = snapshot_data
        db.session.add(backup_snapshot)
        db.session.commit()
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(tempfile.gettempdir(), filename)
        file.save(temp_path)
        
        # Import the file
        tasks_count, resources_count = import_project_file(temp_path, project_id, current_user.id)
        
        # Clean up temp file
        os.remove(temp_path)
        
        flash(f'Successfully imported {tasks_count} tasks and {resources_count} resources from {filename}', 'success')
        
    except FileImportError as e:
        flash(f'Import failed: {str(e)}', 'error')
    except Exception as e:
        flash(f'Unexpected error during import: {str(e)}', 'error')
    
    return redirect(url_for('projects.detail', id=project_id))

@file_manager_bp.route('/projects/<int:project_id>/export/<format_type>')
@login_required
def export_file(project_id, format_type):
    """Export project file in specified format."""
    from models import Project
    from file_import_export import export_project_file, FileImportError
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler', 'viewer']:
        flash('Insufficient permissions to export files', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    try:
        # Create temporary file for export
        if format_type == 'excel':
            filename = f"{project.name.replace(' ', '_')}_export.xlsx"
            temp_path = os.path.join(tempfile.gettempdir(), filename)
            export_project_file(project_id, temp_path, 'excel')
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        elif format_type == 'xml':
            filename = f"{project.name.replace(' ', '_')}_export.xml"
            temp_path = os.path.join(tempfile.gettempdir(), filename)
            export_project_file(project_id, temp_path, 'xml')
            mimetype = 'application/xml'
        else:
            flash('Export format not supported', 'error')
            return redirect(url_for('projects.detail', id=project_id))
        
        return send_file(temp_path, as_attachment=True, download_name=filename, mimetype=mimetype)
        
    except FileImportError as e:
        flash(f'Export failed: {str(e)}', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    except Exception as e:
        flash(f'Unexpected error during export: {str(e)}', 'error')
        return redirect(url_for('projects.detail', id=project_id))

@file_manager_bp.route('/projects/<int:project_id>/rollback/<int:snapshot_id>')
@login_required
def rollback_import(project_id, snapshot_id):
    """Rollback to a previous snapshot after failed import."""
    from models import Project, ScheduleSnapshot
    
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    snapshot = ScheduleSnapshot.query.filter_by(id=snapshot_id, project_id=project_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to rollback', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    try:
        # Import rollback functionality from utils
        from utils import restore_schedule_snapshot
        
        restore_schedule_snapshot(snapshot_id)
        flash(f'Successfully rolled back to snapshot: {snapshot.name}', 'success')
        
    except Exception as e:
        flash(f'Rollback failed: {str(e)}', 'error')
    
    return redirect(url_for('projects.detail', id=project_id))

@file_manager_bp.route('/api/validate-file', methods=['POST'])
@login_required
def validate_file():
    """Validate uploaded file before import."""
    if 'file' not in request.files:
        return jsonify({'valid': False, 'error': 'No file provided'})
    
    file = request.files['file']
    
    if not allowed_file(file.filename):
        return jsonify({'valid': False, 'error': 'File type not supported'})
    
    # Check file size (max 50MB)
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    
    if file_size > 50 * 1024 * 1024:  # 50MB
        return jsonify({'valid': False, 'error': 'File too large (max 50MB)'})
    
    return jsonify({'valid': True, 'filename': file.filename, 'size': file_size})