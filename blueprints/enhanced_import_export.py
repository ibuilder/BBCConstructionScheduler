"""
Enhanced Import/Export Blueprint
Comprehensive file processing with Pandas integration and project management tools.
"""

from flask import Blueprint, request, jsonify, render_template, send_file, flash, redirect, url_for
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
import json
import tempfile
from datetime import datetime
from pathlib import Path

from app import db
from models import Project, Task, Phase, Resource
from file_import_enhanced import (
    enhanced_import_file, enhanced_export_data,
    import_from_project_management_tool, data_transformation_pipeline,
    ProjectManagementIntegrator
)

enhanced_import_export_bp = Blueprint('enhanced_import_export', __name__, url_prefix='/enhanced-import-export')

ALLOWED_EXTENSIONS = {
    'csv', 'json', 'xlsx', 'xls', 'parquet', 'tsv', 'html', 'xml'
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@enhanced_import_export_bp.route('/')
@login_required
def index():
    """Enhanced import/export dashboard."""
    integrator = ProjectManagementIntegrator()
    available_tools = integrator.list_available_integrations()
    
    return render_template('enhanced_import_export/index.html', 
                         available_tools=available_tools)

@enhanced_import_export_bp.route('/upload-advanced', methods=['POST'])
@login_required
def upload_advanced():
    """Advanced file upload with comprehensive processing."""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '' or not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file'}), 400
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(tempfile.gettempdir(), filename)
        file.save(temp_path)
        
        # Process file with enhanced importer
        df = enhanced_import_file(temp_path)
        
        # Apply transformations if provided
        transformations = request.form.get('transformations')
        if transformations:
            transformations = json.loads(transformations)
            df = data_transformation_pipeline(df, transformations)
        
        # Get project ID if provided
        project_id = request.form.get('project_id')
        if project_id:
            project = Project.query.filter_by(
                id=project_id,
                company_id=current_user.company_id
            ).first_or_404()
            
            # Import data to project
            import_result = import_dataframe_to_project(df, project)
            
            # Clean up temp file
            os.remove(temp_path)
            
            return jsonify({
                'success': True,
                'message': f'Successfully imported {import_result["imported"]} records',
                'details': import_result
            })
        else:
            # Return preview data
            preview_data = df.head(10).to_dict('records')
            column_info = {
                'columns': list(df.columns),
                'dtypes': df.dtypes.to_dict(),
                'shape': df.shape,
                'null_counts': df.isnull().sum().to_dict()
            }
            
            # Clean up temp file
            os.remove(temp_path)
            
            return jsonify({
                'success': True,
                'preview': preview_data,
                'info': column_info
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@enhanced_import_export_bp.route('/export-advanced/<int:project_id>/<format_type>')
@login_required
def export_advanced(project_id, format_type):
    """Advanced export with multiple format support."""
    try:
        project = Project.query.filter_by(
            id=project_id,
            company_id=current_user.company_id
        ).first_or_404()
        
        # Get export options from query parameters
        include_tasks = request.args.get('include_tasks', 'true').lower() == 'true'
        include_resources = request.args.get('include_resources', 'true').lower() == 'true'
        include_phases = request.args.get('include_phases', 'true').lower() == 'true'
        
        # Collect data
        data = {'project': project_to_dict(project)}
        
        if include_phases:
            phases = Phase.query.filter_by(project_id=project_id).all()
            data['phases'] = [phase_to_dict(phase) for phase in phases]
        
        if include_tasks:
            tasks = Task.query.filter_by(project_id=project_id).all()
            data['tasks'] = [task_to_dict(task) for task in tasks]
        
        if include_resources:
            resources = Resource.query.filter_by(project_id=project_id).all()
            data['resources'] = [resource_to_dict(resource) for resource in resources]
        
        # Generate filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{project.name}_{timestamp}.{format_type}"
        file_path = os.path.join(tempfile.gettempdir(), filename)
        
        # Export with advanced options
        export_options = {
            'format_table': True if format_type == 'excel' else False,
            'orient': 'records' if format_type == 'json' else None
        }
        
        enhanced_export_data(data, format_type, file_path, **export_options)
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype=get_mimetype(format_type)
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@enhanced_import_export_bp.route('/import-from-tool', methods=['POST'])
@login_required
def import_from_tool():
    """Import data from external project management tools."""
    try:
        tool_name = request.json.get('tool_name')
        resource_id = request.json.get('resource_id')
        api_credentials = request.json.get('api_credentials', {})
        project_id = request.json.get('project_id')
        
        if not tool_name or not resource_id:
            return jsonify({'error': 'Tool name and resource ID required'}), 400
        
        # Import from external tool
        df = import_from_project_management_tool(tool_name, resource_id, api_credentials)
        
        if project_id:
            project = Project.query.filter_by(
                id=project_id,
                company_id=current_user.company_id
            ).first_or_404()
            
            # Import to project
            result = import_dataframe_to_project(df, project)
            
            return jsonify({
                'success': True,
                'message': f'Successfully imported from {tool_name}',
                'imported': result['imported']
            })
        else:
            # Return preview
            preview = df.head(10).to_dict('records')
            return jsonify({
                'success': True,
                'preview': preview,
                'columns': list(df.columns),
                'shape': df.shape
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@enhanced_import_export_bp.route('/data-transformation-preview', methods=['POST'])
@login_required
def data_transformation_preview():
    """Preview data transformations."""
    try:
        # Get file data (from session or upload)
        file_data = request.json.get('file_data')
        transformations = request.json.get('transformations', [])
        
        if not file_data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Convert to DataFrame
        import pandas as pd
        df = pd.DataFrame(file_data)
        
        # Apply transformations
        if transformations:
            df = data_transformation_pipeline(df, transformations)
        
        # Return transformed preview
        preview = df.head(10).to_dict('records')
        
        return jsonify({
            'success': True,
            'preview': preview,
            'columns': list(df.columns),
            'shape': df.shape,
            'dtypes': df.dtypes.to_dict()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@enhanced_import_export_bp.route('/bulk-operations/<int:project_id>')
@login_required
def bulk_operations(project_id):
    """Bulk operations interface."""
    project = Project.query.filter_by(
        id=project_id,
        company_id=current_user.company_id
    ).first_or_404()
    
    return render_template('enhanced_import_export/bulk_operations.html', project=project)

@enhanced_import_export_bp.route('/bulk-update-tasks', methods=['POST'])
@login_required
def bulk_update_tasks():
    """Bulk update tasks from uploaded data."""
    try:
        project_id = request.form.get('project_id')
        file = request.files.get('file')
        
        if not file or not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file'}), 400
        
        project = Project.query.filter_by(
            id=project_id,
            company_id=current_user.company_id
        ).first_or_404()
        
        # Process uploaded file
        temp_path = os.path.join(tempfile.gettempdir(), secure_filename(file.filename))
        file.save(temp_path)
        
        df = enhanced_import_file(temp_path)
        os.remove(temp_path)
        
        # Update tasks based on ID or name matching
        updated_count = 0
        for _, row in df.iterrows():
            task = None
            
            # Try to match by ID first
            if 'id' in row and row['id']:
                task = Task.query.filter_by(id=row['id'], project_id=project_id).first()
            
            # Try to match by name
            if not task and 'name' in row:
                task = Task.query.filter_by(name=row['name'], project_id=project_id).first()
            
            if task:
                # Update task properties
                updateable_fields = ['description', 'progress', 'status', 'priority', 'budgeted_cost']
                for field in updateable_fields:
                    if field in row and row[field] is not None:
                        setattr(task, field, row[field])
                
                # Handle dates
                for date_field in ['start_date', 'end_date']:
                    if date_field in row and row[date_field]:
                        setattr(task, date_field, pd.to_datetime(row[date_field]).date())
                
                updated_count += 1
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Successfully updated {updated_count} tasks'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# Helper functions

def import_dataframe_to_project(df, project):
    """Import DataFrame data to project."""
    imported_tasks = 0
    imported_resources = 0
    
    # Try to identify data type based on columns
    columns = [col.lower() for col in df.columns]
    
    if any(col in columns for col in ['task', 'name', 'activity', 'duration']):
        # Import as tasks
        for _, row in df.iterrows():
            task = Task(
                project_id=project.id,
                name=row.get('name') or row.get('task') or f"Task {len(project.tasks) + 1}",
                description=row.get('description', ''),
                start_date=pd.to_datetime(row.get('start_date', datetime.now())).date(),
                end_date=pd.to_datetime(row.get('end_date', datetime.now())).date(),
                duration=int(row.get('duration', 1)),
                progress=float(row.get('progress', 0)),
                status=row.get('status', 'not_started'),
                priority=row.get('priority', 'medium'),
                budgeted_cost=float(row.get('budgeted_cost', 0))
            )
            db.session.add(task)
            imported_tasks += 1
    
    elif any(col in columns for col in ['resource', 'equipment', 'material']):
        # Import as resources
        for _, row in df.iterrows():
            resource = Resource(
                project_id=project.id,
                name=row.get('name') or row.get('resource') or f"Resource {len(project.resources) + 1}",
                resource_type=row.get('type', 'material'),
                unit=row.get('unit', 'each'),
                cost_per_unit=float(row.get('cost_per_unit', 0)),
                quantity_available=float(row.get('quantity_available', 1)),
                description=row.get('description', '')
            )
            db.session.add(resource)
            imported_resources += 1
    
    db.session.commit()
    
    return {
        'imported': imported_tasks + imported_resources,
        'tasks': imported_tasks,
        'resources': imported_resources
    }

def project_to_dict(project):
    """Convert project to dictionary."""
    return {
        'id': project.id,
        'name': project.name,
        'description': project.description,
        'start_date': project.start_date.isoformat(),
        'end_date': project.end_date.isoformat(),
        'budget': float(project.budget),
        'status': project.status
    }

def task_to_dict(task):
    """Convert task to dictionary."""
    return {
        'id': task.id,
        'name': task.name,
        'description': task.description,
        'start_date': task.start_date.isoformat(),
        'end_date': task.end_date.isoformat(),
        'duration': task.duration,
        'progress': task.progress,
        'status': task.status,
        'priority': task.priority,
        'budgeted_cost': float(task.budgeted_cost),
        'actual_cost': float(task.actual_cost)
    }

def phase_to_dict(phase):
    """Convert phase to dictionary."""
    return {
        'id': phase.id,
        'name': phase.name,
        'description': phase.description,
        'start_date': phase.start_date.isoformat(),
        'end_date': phase.end_date.isoformat(),
        'order_index': phase.order_index
    }

def resource_to_dict(resource):
    """Convert resource to dictionary."""
    return {
        'id': resource.id,
        'name': resource.name,
        'type': resource.resource_type,
        'unit': resource.unit,
        'cost_per_unit': float(resource.cost_per_unit),
        'quantity_available': float(resource.quantity_available)
    }

def get_mimetype(format_type):
    """Get MIME type for format."""
    mimetypes = {
        'csv': 'text/csv',
        'json': 'application/json',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'excel': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'html': 'text/html',
        'xml': 'application/xml',
        'parquet': 'application/octet-stream'
    }
    return mimetypes.get(format_type, 'application/octet-stream')