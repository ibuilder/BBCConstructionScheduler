"""
Import/Export blueprint for Microsoft Project (.mpp) and Primavera (.xer) file support.
"""

from flask import Blueprint, request, jsonify, send_file, flash, redirect, url_for
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
import json
import tempfile
from datetime import datetime
import xml.etree.ElementTree as ET

from app import db
from models import Project, Task, Phase, TaskDependency

import_export_bp = Blueprint('import_export', __name__, url_prefix='/import-export')

ALLOWED_EXTENSIONS = {'mpp', 'xer', 'xml', 'mpx'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@import_export_bp.route('/projects/<int:project_id>/import', methods=['GET', 'POST'])
@login_required
def import_schedule(project_id):
    """Import schedule from external file formats."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to import schedules', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    if request.method == 'POST':
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_ext = filename.rsplit('.', 1)[1].lower()
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_ext}') as temp_file:
                file.save(temp_file.name)
                temp_path = temp_file.name
            
            try:
                # Parse based on file type
                if file_ext == 'mpp':
                    result = import_mpp_file(temp_path, project)
                elif file_ext == 'xer':
                    result = import_xer_file(temp_path, project)
                elif file_ext in ['xml', 'mpx']:
                    result = import_xml_file(temp_path, project)
                else:
                    return jsonify({'error': 'Unsupported file format'}), 400
                
                if result['success']:
                    return jsonify({
                        'success': True,
                        'message': f'Successfully imported {result["tasks_imported"]} tasks and {result["phases_imported"]} phases',
                        'tasks_imported': result['tasks_imported'],
                        'phases_imported': result['phases_imported']
                    })
                else:
                    return jsonify({'error': result['error']}), 400
                    
            except Exception as e:
                return jsonify({'error': f'Import failed: {str(e)}'}), 500
            finally:
                # Clean up temporary file
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
        
        return jsonify({'error': 'Invalid file format'}), 400
    
    # GET request - show import form
    return render_template('import_export/import.html', project=project)

@import_export_bp.route('/projects/<int:project_id>/export/<format>')
@login_required
def export_schedule(project_id, format):
    """Export schedule to external file formats."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if format not in ['mpp', 'xer', 'xml', 'json']:
        return jsonify({'error': 'Unsupported export format'}), 400
    
    try:
        if format == 'mpp':
            file_path = export_to_mpp(project)
            mimetype = 'application/vnd.ms-project'
        elif format == 'xer':
            file_path = export_to_xer(project)
            mimetype = 'application/octet-stream'
        elif format == 'xml':
            file_path = export_to_xml(project)
            mimetype = 'application/xml'
        elif format == 'json':
            file_path = export_to_json(project)
            mimetype = 'application/json'
        
        filename = f"{project.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{format}"
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype=mimetype
        )
        
    except Exception as e:
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

def import_mpp_file(file_path, project):
    """Import Microsoft Project .mpp file."""
    try:
        # Note: This would require a library like python-msp or calling external tools
        # For now, we'll provide a placeholder implementation
        
        # In a real implementation, you would:
        # 1. Use a library like python-msp to read .mpp files
        # 2. Parse the project structure, tasks, dependencies
        # 3. Convert to our internal format
        
        return {
            'success': False,
            'error': 'MPP import requires additional libraries. Please convert to XML format first.'
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': f'Failed to import MPP file: {str(e)}'
        }

def import_xer_file(file_path, project):
    """Import Primavera .xer file."""
    try:
        tasks_imported = 0
        phases_imported = 0
        
        with open(file_path, 'r', encoding='utf-8') as file:
            lines = file.readlines()
        
        current_table = None
        task_data = []
        
        # Parse XER format (simplified)
        for line in lines:
            line = line.strip()
            
            if line.startswith('%T'):
                current_table = line[2:]
            elif line.startswith('%F'):
                # Field definitions
                continue
            elif line.startswith('%R'):
                # Data records
                if current_table == 'TASK':
                    fields = line[2:].split('\t')
                    if len(fields) >= 6:
                        task_data.append({
                            'id': fields[0],
                            'name': fields[1],
                            'start_date': fields[2] if fields[2] else None,
                            'end_date': fields[3] if fields[3] else None,
                            'duration': int(fields[4]) if fields[4].isdigit() else 0,
                            'progress': float(fields[5]) if fields[5] else 0.0
                        })
        
        # Create phases and tasks
        phase_map = {}
        
        for task in task_data:
            # Create phase if needed
            phase_name = f"Phase {len(phase_map) + 1}"
            if phase_name not in phase_map:
                phase = Phase()
                phase.name = phase_name
                phase.project_id = project.id
                db.session.add(phase)
                db.session.flush()
                phase_map[phase_name] = phase.id
                phases_imported += 1
            
            # Create task
            new_task = Task()
            new_task.name = task['name']
            new_task.project_id = project.id
            new_task.phase_id = phase_map[phase_name]
            new_task.duration = task['duration']
            new_task.progress = task['progress']
            
            if task['start_date']:
                try:
                    new_task.start_date = datetime.strptime(task['start_date'], '%Y-%m-%d')
                except:
                    pass
            
            if task['end_date']:
                try:
                    new_task.end_date = datetime.strptime(task['end_date'], '%Y-%m-%d')
                except:
                    pass
            
            db.session.add(new_task)
            tasks_imported += 1
        
        db.session.commit()
        
        return {
            'success': True,
            'tasks_imported': tasks_imported,
            'phases_imported': phases_imported
        }
        
    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'error': f'Failed to import XER file: {str(e)}'
        }

def import_xml_file(file_path, project):
    """Import Microsoft Project XML file."""
    try:
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        tasks_imported = 0
        phases_imported = 0
        
        # Define namespace for MS Project XML
        ns = {'msp': 'http://schemas.microsoft.com/project'}
        
        # Find all tasks
        tasks = root.findall('.//msp:Task', ns)
        if not tasks:
            # Try without namespace
            tasks = root.findall('.//Task')
        
        phase_map = {}
        
        for task_elem in tasks:
            # Extract task data
            task_id = task_elem.find('.//UID') or task_elem.find('.//ID')
            task_name = task_elem.find('.//Name')
            task_start = task_elem.find('.//Start')
            task_finish = task_elem.find('.//Finish')
            task_duration = task_elem.find('.//Duration')
            task_progress = task_elem.find('.//PercentComplete')
            
            if task_name is not None and task_name.text:
                # Create phase if needed
                phase_name = "Imported Phase"
                if phase_name not in phase_map:
                    phase = Phase()
                    phase.name = phase_name
                    phase.project_id = project.id
                    db.session.add(phase)
                    db.session.flush()
                    phase_map[phase_name] = phase.id
                    phases_imported += 1
                
                # Create task
                new_task = Task()
                new_task.name = task_name.text
                new_task.project_id = project.id
                new_task.phase_id = phase_map[phase_name]
                
                if task_duration is not None and task_duration.text:
                    # Parse duration (format: PT<hours>H<minutes>M)
                    duration_text = task_duration.text
                    if 'PT' in duration_text:
                        duration_text = duration_text.replace('PT', '').replace('H', ':').replace('M', '')
                        try:
                            hours = int(duration_text.split(':')[0]) if ':' in duration_text else int(duration_text.replace('H', ''))
                            new_task.duration = max(1, hours // 8)  # Convert hours to days
                        except:
                            new_task.duration = 1
                    else:
                        new_task.duration = 1
                
                if task_progress is not None and task_progress.text:
                    try:
                        new_task.progress = float(task_progress.text)
                    except:
                        new_task.progress = 0.0
                
                if task_start is not None and task_start.text:
                    try:
                        new_task.start_date = datetime.fromisoformat(task_start.text.replace('Z', '+00:00'))
                    except:
                        pass
                
                if task_finish is not None and task_finish.text:
                    try:
                        new_task.end_date = datetime.fromisoformat(task_finish.text.replace('Z', '+00:00'))
                    except:
                        pass
                
                db.session.add(new_task)
                tasks_imported += 1
        
        db.session.commit()
        
        return {
            'success': True,
            'tasks_imported': tasks_imported,
            'phases_imported': phases_imported
        }
        
    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'error': f'Failed to import XML file: {str(e)}'
        }

def export_to_mpp(project):
    """Export to Microsoft Project .mpp format."""
    # Note: Direct .mpp export would require commercial libraries
    # Instead, we'll export to XML format that can be opened by MS Project
    return export_to_xml(project)

def export_to_xer(project):
    """Export to Primavera .xer format."""
    temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.xer')
    
    try:
        # Write XER header
        temp_file.write('%T\tERR\n')
        temp_file.write('%F\ttab_name\terr_count\terr_text\n')
        temp_file.write('%R\tERR\t0\t\n')
        temp_file.write('%T\tPROJ\n')
        temp_file.write('%F\tproj_id\tproj_short_name\tproj_name\n')
        temp_file.write(f'%R\tPROJ\t{project.id}\t{project.name[:10]}\t{project.name}\n')
        
        # Write task table header
        temp_file.write('%T\tTASK\n')
        temp_file.write('%F\ttask_id\ttask_name\ttask_start_date\ttask_end_date\ttask_dur\tpct_comp\n')
        
        # Write tasks
        tasks = Task.query.filter_by(project_id=project.id).all()
        for task in tasks:
            start_date = task.start_date.strftime('%Y-%m-%d') if task.start_date else ''
            end_date = task.end_date.strftime('%Y-%m-%d') if task.end_date else ''
            temp_file.write(f'%R\tTASK\t{task.id}\t{task.name}\t{start_date}\t{end_date}\t{task.duration or 0}\t{task.progress or 0.0}\n')
        
        temp_file.write('%E\n')
        temp_file.close()
        
        return temp_file.name
        
    except Exception as e:
        temp_file.close()
        if os.path.exists(temp_file.name):
            os.unlink(temp_file.name)
        raise e

def export_to_xml(project):
    """Export to Microsoft Project XML format."""
    temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.xml', encoding='utf-8')
    
    try:
        # Create XML structure
        root = ET.Element('Project', xmlns='http://schemas.microsoft.com/project')
        
        # Project info
        ET.SubElement(root, 'Name').text = project.name
        ET.SubElement(root, 'CreationDate').text = datetime.now().isoformat()
        
        # Tasks
        tasks_elem = ET.SubElement(root, 'Tasks')
        
        tasks = Task.query.filter_by(project_id=project.id).all()
        for i, task in enumerate(tasks, 1):
            task_elem = ET.SubElement(tasks_elem, 'Task')
            ET.SubElement(task_elem, 'UID').text = str(task.id)
            ET.SubElement(task_elem, 'ID').text = str(i)
            ET.SubElement(task_elem, 'Name').text = task.name
            
            if task.start_date:
                ET.SubElement(task_elem, 'Start').text = task.start_date.isoformat()
            if task.end_date:
                ET.SubElement(task_elem, 'Finish').text = task.end_date.isoformat()
            
            # Duration in MS Project format (PT<hours>H)
            duration_hours = (task.duration or 1) * 8
            ET.SubElement(task_elem, 'Duration').text = f'PT{duration_hours}H0M0S'
            
            ET.SubElement(task_elem, 'PercentComplete').text = str(int(task.progress or 0))
        
        # Write XML to file
        tree = ET.ElementTree(root)
        tree.write(temp_file.name, encoding='utf-8', xml_declaration=True)
        temp_file.close()
        
        return temp_file.name
        
    except Exception as e:
        temp_file.close()
        if os.path.exists(temp_file.name):
            os.unlink(temp_file.name)
        raise e

def export_to_json(project):
    """Export to JSON format."""
    temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json')
    
    try:
        # Gather project data
        tasks = Task.query.filter_by(project_id=project.id).all()
        phases = Phase.query.filter_by(project_id=project.id).all()
        dependencies = TaskDependency.query.join(Task).filter(Task.project_id == project.id).all()
        
        project_data = {
            'project': {
                'id': project.id,
                'name': project.name,
                'description': project.description,
                'start_date': project.start_date.isoformat() if project.start_date else None,
                'end_date': project.end_date.isoformat() if project.end_date else None,
                'created_at': project.created_at.isoformat()
            },
            'phases': [{
                'id': phase.id,
                'name': phase.name,
                'description': phase.description
            } for phase in phases],
            'tasks': [{
                'id': task.id,
                'name': task.name,
                'description': task.description,
                'phase_id': task.phase_id,
                'start_date': task.start_date.isoformat() if task.start_date else None,
                'end_date': task.end_date.isoformat() if task.end_date else None,
                'duration': task.duration,
                'progress': task.progress,
                'status': task.status,
                'priority': task.priority,
                'assignee': task.assignee
            } for task in tasks],
            'dependencies': [{
                'id': dep.id,
                'predecessor_id': dep.predecessor_id,
                'successor_id': dep.successor_id,
                'dependency_type': dep.dependency_type,
                'lag': dep.lag
            } for dep in dependencies]
        }
        
        json.dump(project_data, temp_file, indent=2, default=str)
        temp_file.close()
        
        return temp_file.name
        
    except Exception as e:
        temp_file.close()
        if os.path.exists(temp_file.name):
            os.unlink(temp_file.name)
        raise e