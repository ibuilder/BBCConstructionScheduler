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
ALLOWED_EXTENSIONS = {
    # 3D model formats
    'gltf', 'glb', 'fbx', 'obj', 'dae', '3ds', 'ply', 'stl',
    # BIM and CAD formats
    'rvt',  # Autodesk Revit files
    'ifc', 'ifcxml',  # Industry Foundation Classes (open BIM standard)
    'json', 'geojson',  # BIM data and geometric data
    'dwg', 'dxf',  # AutoCAD formats
    'step', 'stp', 'iges', 'igs',  # CAD exchange formats
    'nwd', 'nwc', 'nwf',  # Navisworks formats
    'skp',  # SketchUp files
    '3dm', 'rhino',  # Rhino 3D files
    'rfa',  # Revit families
    'dgn',  # MicroStation files
    'max',  # 3ds Max files
    'blend',  # Blender files
    'c4d'   # Cinema 4D files
}

# File size limits for different file types (in bytes)
FILE_SIZE_LIMITS = {
    # Large BIM files
    'rvt': 1024 * 1024 * 1024,  # 1GB for Revit files
    'ifc': 512 * 1024 * 1024,   # 512MB for IFC files
    'ifcxml': 512 * 1024 * 1024,
    'nwd': 512 * 1024 * 1024,   # 512MB for Navisworks files
    'nwc': 512 * 1024 * 1024,
    'nwf': 256 * 1024 * 1024,
    # Medium files
    'dwg': 256 * 1024 * 1024,   # 256MB for CAD files
    'dxf': 256 * 1024 * 1024,
    'step': 256 * 1024 * 1024,
    'stp': 256 * 1024 * 1024,
    'iges': 256 * 1024 * 1024,
    'igs': 256 * 1024 * 1024,
    # Standard 3D files
    'default': 100 * 1024 * 1024  # 100MB for other formats
}

def ensure_upload_dir():
    """Ensure the upload directory exists."""
    Path(UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_size_limit(file_extension):
    """Get file size limit based on file extension."""
    return FILE_SIZE_LIMITS.get(file_extension.lower(), FILE_SIZE_LIMITS['default'])

def is_large_bim_file(file_extension):
    """Check if file is a large BIM file that needs special processing."""
    large_formats = {'rvt', 'ifc', 'ifcxml', 'nwd', 'nwc', 'dwg', 'step', 'stp', 'iges', 'igs'}
    return file_extension.lower() in large_formats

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
            'file_size': m.file_size,
            'file_size_mb': round(m.file_size / (1024*1024), 2) if m.file_size else 0,
            'position': m.position,
            'rotation': m.rotation,
            'scale': m.scale,
            'metadata': m.bim_metadata,
            'is_large_bim_file': is_large_bim_file(m.file_type),
            'created_at': m.created_at.isoformat(),
            'created_by': m.creator.full_name if m.creator else 'Unknown'
        } for m in models]
    })

@bim_bp.route('/upload-model', methods=['POST'])
@login_required
def upload_model():
    """Upload a new BIM model file with background processing."""
    try:
        ensure_upload_dir()
        
        if 'model' not in request.files:
            return jsonify({'error': 'No model file provided'}), 400
        
        file = request.files['model']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not file or not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Supported formats: ' + ', '.join(sorted(ALLOWED_EXTENSIONS))}), 400
        
        # Generate unique filename
        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())[:8]
        name, ext = os.path.splitext(filename)
        filename = f"{name}_{unique_id}{ext}"
        
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        # Handle large BIM files with streaming
        file_extension = ext.lower().replace('.', '')
        max_size = get_file_size_limit(file_extension)
        
        # For large files, save to temporary location and process in background
        if is_large_bim_file(file_extension):
            # Stream large files to avoid memory issues
            total_size = 0
            with open(file_path, 'wb') as f:
                while True:
                    chunk = file.stream.read(8192)  # 8KB chunks
                    if not chunk:
                        break
                    total_size += len(chunk)
                    if total_size > max_size:
                        f.close()
                        os.remove(file_path)
                        return jsonify({
                            'error': f'File too large. Maximum size for .{file_extension} files is {max_size // (1024*1024)}MB'
                        }), 413
                    f.write(chunk)
            file_size = total_size
        else:
            file.save(file_path)
            file_size = os.path.getsize(file_path)
            
            if file_size > max_size:
                os.remove(file_path)
                return jsonify({
                    'error': f'File too large. Maximum size for .{file_extension} files is {max_size // (1024*1024)}MB'
                }), 413
        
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
        
        # Create metadata object
        metadata = {
            'file_extension': file_extension,
            'position': position,
            'rotation': rotation,
            'scale': scale,
            'upload_timestamp': datetime.now().isoformat()
        }
        
        # For large BIM files or complex processing, use background task
        if is_large_bim_file(file_extension) or file_size > 50 * 1024 * 1024:  # 50MB threshold
            try:
                from tasks.file_processing import process_bim_upload
                
                # Start background processing task
                task = process_bim_upload.delay(
                    file_path=file_path,
                    filename=filename, 
                    model_name=model_name,
                    description=description,
                    project_id=project_id,
                    user_id=current_user.id,
                    metadata=metadata
                )
                
                return jsonify({
                    'success': True,
                    'message': f'BIM model "{model_name}" is being processed in the background',
                    'task_id': task.id,
                    'processing_mode': 'background',
                    'file_size_mb': round(file_size / (1024*1024), 2),
                    'estimated_time': estimate_processing_time(file_size, file_extension)
                })
                
            except ImportError:
                # Fallback to synchronous processing if Celery not available
                pass
        
        # Synchronous processing for smaller files
        # Process file metadata based on type
        if file_extension == 'json':
            # Parse JSON BIM data for metadata
            try:
                with open(file_path, 'r') as f:
                    json_data = json.load(f)
                    metadata.update({
                        'type': 'bim_data',
                        'has_geometry': 'geometry' in json_data or 'meshes' in json_data,
                        'has_materials': 'materials' in json_data,
                        'object_count': len(json_data.get('objects', []))
                    })
            except:
                metadata.update({'type': 'generic_json'})
        elif file_extension in ['rvt', 'rfa']:
            metadata.update({
                'type': 'revit_model',
                'requires_conversion': True,
                'bim_authoring_tool': 'Autodesk Revit',
                'supports_parametric_modeling': True
            })
        elif file_extension in ['ifc', 'ifcxml']:
            metadata.update({
                'type': 'ifc_model',
                'standard': 'Industry Foundation Classes',
                'interoperable': True,
                'open_standard': True
            })
        elif file_extension in ['nwd', 'nwc', 'nwf']:
            metadata.update({
                'type': 'navisworks_model',
                'bim_authoring_tool': 'Autodesk Navisworks',
                'supports_clash_detection': True,
                'supports_4d_simulation': True
            })
        elif file_extension in ['dwg', 'dxf']:
            metadata.update({
                'type': 'cad_model',
                'bim_authoring_tool': 'AutoCAD',
                'format_type': '2d_3d_cad'
            })
        else:
            metadata.update({'type': '3d_model'})

        # Create database record
        bim_model = BIMModel(
            name=model_name,
            description=description,
            file_path=file_path,
            filename=filename,
            file_size=file_size,
            file_type=file_extension,
            project_id=project_id,
            uploaded_by_id=current_user.id,
            position=json.dumps(position),
            rotation=json.dumps(rotation),
            scale=json.dumps(scale),
            bim_metadata=json.dumps(metadata)
        )
        
        db.session.add(bim_model)
        db.session.commit()
        
        # Provide response with file type specific guidance
        response_data = {
            'success': True,
            'id': bim_model.id,
            'name': bim_model.name,
            'file_type': file_extension,
            'file_size_mb': round(file_size / (1024*1024), 2),
            'url': url_for('static', filename=bim_model.file_path.replace('static/', '')),
            'message': f'{file_extension.upper()} file uploaded successfully'
        }
        
        # Add specific guidance for large BIM files
        if is_large_bim_file(file_extension):
            if file_extension in ['rvt', 'rfa']:
                response_data['note'] = 'Revit file uploaded. For web viewing, consider exporting to glTF format from Revit.'
                response_data['conversion_needed'] = True
            elif file_extension in ['ifc', 'ifcxml']:
                response_data['note'] = 'IFC file uploaded. This open BIM format supports interoperability across all major BIM platforms.'
                response_data['interoperable'] = True
            elif file_extension in ['nwd', 'nwc']:
                response_data['note'] = 'Navisworks file uploaded. Includes clash detection and 4D simulation capabilities.'
                response_data['advanced_features'] = ['clash_detection', '4d_simulation']
            elif file_extension in ['dwg', 'dxf']:
                response_data['note'] = 'CAD file uploaded. Consider linking with BIM models for comprehensive project views.'
        
        return jsonify({
            'success': True,
            'processing_mode': 'synchronous',
            'model': {
                'id': bim_model.id,
                'name': bim_model.name,
                'file_path': url_for('static', filename=bim_model.file_path.replace('static/', '')),
                'file_type': bim_model.file_type,
                'file_size': bim_model.file_size,
                'file_size_mb': round(bim_model.file_size / (1024*1024), 2),
                'is_large_file': is_large_bim_file(bim_model.file_type),
                'metadata': bim_model.bim_metadata
            },
            'message': f'BIM model "{model_name}" uploaded successfully'
        })
        
    except Exception as e:
        # Clean up file on error
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)
        return jsonify({'error': str(e)}), 500

def estimate_processing_time(file_size, file_extension):
    """Estimate processing time based on file size and type."""
    # Processing speed estimates (MB per minute)
    processing_speeds = {
        'rvt': 10,    # Revit files are complex
        'ifc': 20,    # IFC files are structured
        'dwg': 30,    # CAD files are simpler
        'default': 25
    }
    
    speed = processing_speeds.get(file_extension, processing_speeds['default'])
    file_size_mb = file_size / (1024 * 1024)
    estimated_minutes = max(1, int(file_size_mb / speed))
    
    if estimated_minutes < 2:
        return "1-2 minutes"
    elif estimated_minutes < 5:
        return "2-5 minutes"
    elif estimated_minutes < 10:
        return "5-10 minutes"
    else:
        return f"{estimated_minutes} minutes"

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