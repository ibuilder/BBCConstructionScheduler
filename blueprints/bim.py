"""
BIM Integration Blueprint
Handles 3D model upload, visualization, and construction project integration
"""

from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
import json
from datetime import datetime
import uuid
from pathlib import Path

from app import db
from models import Project, Phase, Task, BIMModel, BIMAnnotation

bim_bp = Blueprint('bim', __name__, url_prefix='/bim')

# Configuration
UPLOAD_FOLDER = 'static/uploads/bim'
ALLOWED_EXTENSIONS = {'gltf', 'glb', 'fbx', 'obj', 'dae', 'json', '3ds', 'ply', 'stl'}

def ensure_upload_dir():
    """Ensure the upload directory exists."""
    Path(UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

@bim_bp.route('/')
@login_required
def index():
    """BIM models dashboard."""
    models = BIMModel.query.join(Project).filter(
        Project.company_id == current_user.company_id
    ).all()
    
    return render_template('bim/index.html', models=models)

@bim_bp.route('/viewer')
@bim_bp.route('/viewer/<int:project_id>')
@login_required
def viewer(project_id=None):
    """BIM 3D viewer page."""
    project = None
    if project_id:
        project = Project.query.filter_by(
            id=project_id, 
            company_id=current_user.company_id
        ).first_or_404()
    
    return render_template('bim/viewer.html', project=project)

@bim_bp.route('/project/<int:project_id>/models')
@login_required
def project_models(project_id):
    """Get all BIM models for a project."""
    project = Project.query.filter_by(
        id=project_id, 
        company_id=current_user.company_id
    ).first_or_404()
    
    models = BIMModel.query.filter_by(project_id=project_id).all()
    
    return jsonify({
        'models': [{
            'id': m.id,
            'name': m.name,
            'file_path': url_for('static', filename=m.file_path.replace('static/', '')),
            'file_type': m.file_type,
            'position': m.position,
            'rotation': m.rotation,
            'scale': m.scale,
            'created_at': m.created_at.isoformat()
        } for m in models]
    })

@bim_bp.route('/upload-model', methods=['POST'])
@login_required
def upload_model():
    """Upload a new BIM model file."""
    try:
        ensure_upload_dir()
        
        if 'model' not in request.files:
            return jsonify({'error': 'No model file provided'}), 400
        
        file = request.files['model']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not file or not allowed_bim_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400
        
        # Generate unique filename
        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())[:8]
        name, ext = os.path.splitext(filename)
        filename = f"{name}_{unique_id}{ext}"
        
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)
        
        # Get additional data from form
        model_name = request.form.get('name', filename)
        description = request.form.get('description', '')
        project_id = request.form.get('project_id')
        
        # Validate project access if provided
        if project_id:
            project = Project.query.filter_by(
                id=project_id, 
                company_id=current_user.company_id
            ).first()
            if not project:
                os.remove(file_path)  # Clean up uploaded file
                return jsonify({'error': 'Invalid project'}), 403
        
        # Parse position, rotation, scale from form data
        position = parse_transform_data(request.form.get('position', '0,0,0'))
        rotation = parse_transform_data(request.form.get('rotation', '0,0,0'))
        scale = parse_transform_data(request.form.get('scale', '1,1,1'))
        
        # Create database record
        bim_model = BIMModel(
            name=model_name,
            description=description,
            file_path=file_path,
            file_type=ext.lower().replace('.', ''),
            project_id=project_id if project_id else None,
            created_by=current_user.id,
            position=position,
            rotation=rotation,
            scale=scale
        )
        
        db.session.add(bim_model)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'id': bim_model.id,
            'name': bim_model.name,
            'url': url_for('static', filename=bim_model.file_path.replace('static/', '')),
            'message': 'Model uploaded successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bim_bp.route('/models/<int:model_id>', methods=['DELETE'])
@login_required
def delete_model(model_id):
    """Delete a BIM model."""
    try:
        # Find model and verify access
        model = BIMModel.query.join(Project).filter(
            BIMModel.id == model_id,
            Project.company_id == current_user.company_id
        ).first()
        
        if not model:
            # Try to find model without project (personal models)
            model = BIMModel.query.filter(
                BIMModel.id == model_id,
                BIMModel.created_by == current_user.id,
                BIMModel.project_id.is_(None)
            ).first()
        
        if not model:
            return jsonify({'error': 'Model not found'}), 404
        
        # Delete file from filesystem
        if os.path.exists(model.file_path):
            os.remove(model.file_path)
        
        # Delete associated annotations
        BIMAnnotation.query.filter_by(model_id=model_id).delete()
        
        # Delete model record
        db.session.delete(model)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Model deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bim_bp.route('/models/<int:model_id>/annotations', methods=['GET', 'POST'])
@login_required
def model_annotations(model_id):
    """Get or create annotations for a BIM model."""
    # Verify model access
    model = BIMModel.query.join(Project).filter(
        BIMModel.id == model_id,
        Project.company_id == current_user.company_id
    ).first()
    
    if not model:
        # Try personal models
        model = BIMModel.query.filter(
            BIMModel.id == model_id,
            BIMModel.created_by == current_user.id,
            BIMModel.project_id.is_(None)
        ).first()
    
    if not model:
        return jsonify({'error': 'Model not found'}), 404
    
    if request.method == 'GET':
        annotations = BIMAnnotation.query.filter_by(model_id=model_id).all()
        return jsonify({
            'annotations': [{
                'id': a.id,
                'position': a.position,
                'text': a.text,
                'type': a.annotation_type,
                'task_id': a.task_id,
                'created_at': a.created_at.isoformat()
            } for a in annotations]
        })
    
    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            annotation = BIMAnnotation(
                model_id=model_id,
                position=data.get('position', [0, 0, 0]),
                text=data.get('text', ''),
                annotation_type=data.get('type', 'info'),
                task_id=data.get('task_id'),
                created_by=current_user.id
            )
            
            db.session.add(annotation)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'annotation': {
                    'id': annotation.id,
                    'position': annotation.position,
                    'text': annotation.text,
                    'type': annotation.annotation_type,
                    'task_id': annotation.task_id
                }
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500

@bim_bp.route('/annotations/<int:annotation_id>', methods=['DELETE'])
@login_required
def delete_annotation(annotation_id):
    """Delete a BIM annotation."""
    try:
        annotation = BIMAnnotation.query.join(BIMModel).join(Project).filter(
            BIMAnnotation.id == annotation_id,
            Project.company_id == current_user.company_id
        ).first()
        
        if not annotation:
            # Try personal models
            annotation = BIMAnnotation.query.join(BIMModel).filter(
                BIMAnnotation.id == annotation_id,
                BIMModel.created_by == current_user.id,
                BIMModel.project_id.is_(None)
            ).first()
        
        if not annotation:
            return jsonify({'error': 'Annotation not found'}), 404
        
        db.session.delete(annotation)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Annotation deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bim_bp.route('/project/<int:project_id>/bim-data')
@login_required
def project_bim_data(project_id):
    """Get complete BIM data for a project (models, phases, tasks with locations)."""
    project = Project.query.filter_by(
        id=project_id,
        company_id=current_user.company_id
    ).first_or_404()
    
    # Get models
    models = BIMModel.query.filter_by(project_id=project_id).all()
    
    # Get phases with location data
    phases = Phase.query.filter_by(project_id=project_id).order_by(Phase.order_index).all()
    
    # Get tasks with location data
    tasks = Task.query.filter_by(project_id=project_id).all()
    
    # Get annotations
    annotations = BIMAnnotation.query.join(BIMModel).filter(
        BIMModel.project_id == project_id
    ).all()
    
    return jsonify({
        'project': {
            'id': project.id,
            'name': project.name,
            'description': project.description
        },
        'models': [{
            'id': m.id,
            'name': m.name,
            'url': url_for('static', filename=m.file_path.replace('static/', '')),
            'file_type': m.file_type,
            'position': m.position,
            'rotation': m.rotation,
            'scale': m.scale
        } for m in models],
        'phases': [{
            'id': p.id,
            'name': p.name,
            'description': p.description,
            'order_index': p.order_index,
            'location': {
                'x': p.start_location,
                'y': 0,  # Height can be calculated based on phase
                'z': p.end_location,
                'width': abs(p.end_location - p.start_location) if p.end_location != p.start_location else 10,
                'height': 5,
                'depth': 10
            }
        } for p in phases if p.start_location is not None and p.end_location is not None],
        'tasks': [{
            'id': t.id,
            'name': t.name,
            'status': t.status,
            'progress': t.progress,
            'phase_id': t.phase_id,
            'location': get_task_location(t)
        } for t in tasks],
        'annotations': [{
            'id': a.id,
            'position': a.position,
            'text': a.text,
            'type': a.annotation_type,
            'model_id': a.model_id,
            'task_id': a.task_id
        } for a in annotations]
    })

@bim_bp.route('/drawing-integration/<int:project_id>')
@login_required
def drawing_integration(project_id):
    """Construction drawing integration with 3D models."""
    project = Project.query.filter_by(
        id=project_id,
        company_id=current_user.company_id
    ).first_or_404()
    
    # Get project drawings and models
    models = BIMModel.query.filter_by(project_id=project_id).all()
    
    return render_template('bim/drawing_integration.html', 
                         project=project, models=models)

# Utility functions

def allowed_bim_file(filename):
    """Check if file extension is allowed for BIM models."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_transform_data(data_str):
    """Parse comma-separated transform data (position, rotation, scale)."""
    try:
        if isinstance(data_str, str):
            parts = [float(x.strip()) for x in data_str.split(',')]
            if len(parts) == 3:
                return parts
    except (ValueError, AttributeError):
        pass
    
    return [0, 0, 0]  # Default fallback

def get_task_location(task):
    """Calculate 3D location for a task based on its phase and properties."""
    if not task.phase:
        return None
    
    # Basic location calculation - can be enhanced with more sophisticated logic
    base_x = task.phase.start_location or 0
    phase_length = abs((task.phase.end_location or 10) - base_x)
    
    # Distribute tasks within phase location
    task_offset = hash(str(task.id)) % max(1, int(phase_length))
    
    return {
        'x': base_x + task_offset,
        'y': 2,  # Standard height for task markers
        'z': task.phase.order_index * 5  # Spread phases along Z-axis
    }