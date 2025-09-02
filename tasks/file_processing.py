"""
File processing background tasks for BIM uploads, data import/export, and transformations.
"""
import os
import tempfile
import json
from datetime import datetime
from pathlib import Path
import pandas as pd

from celery import current_task
from celery_app import celery
from app import db
from models import Project, Task, Resource, BIMModel, Company, User
from file_import_enhanced import EnhancedDataProcessor, data_transformation_pipeline
# Legacy file_import_export removed - functionality moved to file_import_enhanced


@celery.task(bind=True, name='tasks.file_processing.process_bim_upload')
def process_bim_upload(self, file_path, filename, model_name, description, project_id, user_id, metadata):
    """Process BIM file upload in background."""
    try:
        # Update task progress
        self.update_state(state='PROGRESS', meta={'stage': 'Processing file', 'progress': 10})
        
        # Get file info
        file_size = os.path.getsize(file_path)
        file_extension = Path(filename).suffix.lower().replace('.', '')
        
        # Process file based on type
        processing_result = None
        if file_extension in ['rvt', 'ifc', 'ifcxml']:
            self.update_state(state='PROGRESS', meta={'stage': 'Extracting BIM metadata', 'progress': 30})
            processing_result = extract_bim_metadata(file_path, file_extension)
        elif file_extension in ['json', 'geojson']:
            self.update_state(state='PROGRESS', meta={'stage': 'Processing geometry data', 'progress': 40})
            processing_result = process_geometry_data(file_path)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Saving to database', 'progress': 70})
        
        # Create BIM model record
        bim_model = BIMModel()
        bim_model.name = model_name
        bim_model.description = description
        bim_model.file_path = file_path
        bim_model.filename = filename
        bim_model.file_size = file_size
        bim_model.file_type = file_extension
        bim_model.project_id = project_id
        bim_model.created_by = user_id  # Use created_by instead of uploaded_by_id
        bim_model.uploaded_by_id = user_id
        bim_model.file_metadata = metadata  # Store as JSON object directly
        
        if processing_result:
            bim_model.processing_status = 'completed'
            bim_model.processing_result = processing_result  # Store as JSON object directly
        else:
            bim_model.processing_status = 'uploaded'
            
        db.session.add(bim_model)
        db.session.commit()
        
        self.update_state(state='PROGRESS', meta={'stage': 'Complete', 'progress': 100})
        
        return {
            'status': 'success',
            'model_id': bim_model.id,
            'message': f'BIM model "{model_name}" processed successfully',
            'processing_result': processing_result
        }
        
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise Exception(f'BIM processing failed: {str(e)}')


@celery.task(bind=True, name='tasks.file_processing.process_data_import')
def process_data_import(self, file_path, project_id, user_id, transformations=None):
    """Process data file import with transformations."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Reading file', 'progress': 10})
        
        # Process file with enhanced importer
        processor = EnhancedDataProcessor()
        df = processor.process_file(file_path)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Applying transformations', 'progress': 30})
        
        # Apply transformations if provided
        if transformations:
            df = data_transformation_pipeline(df, transformations)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Importing to project', 'progress': 60})
        
        # Import data to project
        project = Project.query.get(project_id)
        if not project:
            raise Exception('Project not found')
            
        import_result = import_dataframe_to_project(df, project)
        
        # Clean up temp file
        os.remove(file_path)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Complete', 'progress': 100})
        
        return {
            'status': 'success',
            'imported_records': import_result['imported'],
            'message': f'Successfully imported {import_result["imported"]} records to project {project.name}'
        }
        
    except Exception as e:
        # Clean up temp file
        if os.path.exists(file_path):
            os.remove(file_path)
        raise Exception(f'Data import failed: {str(e)}')


@celery.task(bind=True, name='tasks.file_processing.process_bulk_update')
def process_bulk_update(self, file_path, project_id, user_id):
    """Process bulk task updates from uploaded file."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Processing file', 'progress': 10})
        
        # Read and process file
        processor = EnhancedDataProcessor()
        df = processor.process_file(file_path)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Updating tasks', 'progress': 30})
        
        # Update tasks based on ID or name matching
        updated_count = 0
        total_rows = len(df)
        
        for index, row in df.iterrows():
            # Update progress
            progress = 30 + (index / total_rows * 60)
            self.update_state(state='PROGRESS', meta={'stage': f'Updating task {index+1}/{total_rows}', 'progress': progress})
            
            task = None
            
            # Try to match by ID first
            if 'id' in row and row['id']:
                task = Task.query.filter_by(id=row['id'], project_id=project_id).first()
            
            # Try to match by name
            if not task and 'name' in row:
                task = Task.query.filter_by(name=row['name'], project_id=project_id).first()
            
            if task:
                # Update task properties
                updateable_fields = ['description', 'progress', 'status', 'priority', 'budgeted_cost', 'actual_cost']
                for field in updateable_fields:
                    if field in row and row[field] is not None:
                        setattr(task, field, row[field])
                
                # Handle dates
                for date_field in ['start_date', 'end_date']:
                    if date_field in row and row[date_field]:
                        setattr(task, date_field, pd.to_datetime(row[date_field]).date())
                
                updated_count += 1
        
        db.session.commit()
        os.remove(file_path)
        
        self.update_state(state='PROGRESS', meta={'stage': 'Complete', 'progress': 100})
        
        return {
            'status': 'success',
            'updated_tasks': updated_count,
            'total_rows': total_rows,
            'message': f'Successfully updated {updated_count} tasks from {total_rows} rows'
        }
        
    except Exception as e:
        db.session.rollback()
        if os.path.exists(file_path):
            os.remove(file_path)
        raise Exception(f'Bulk update failed: {str(e)}')


@celery.task(bind=True, name='tasks.file_processing.export_project_data')
def export_project_data(self, project_id, format_type, user_id):
    """Export project data to specified format."""
    try:
        self.update_state(state='PROGRESS', meta={'stage': 'Initializing export', 'progress': 10})
        
        # Create exporter
        exporter = FileExporter(project_id)
        
        # Generate unique filename
        project = Project.query.get(project_id)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{project.name}_{timestamp}.{format_type}"
        export_path = os.path.join(tempfile.gettempdir(), filename)
        
        self.update_state(state='PROGRESS', meta={'stage': f'Exporting to {format_type.upper()}', 'progress': 40})
        
        # Export based on format
        if format_type == 'excel':
            exporter.export_to_excel(export_path)
        elif format_type == 'xml':
            exporter.export_to_xml(export_path)
        elif format_type == 'json':
            exporter.export_to_json(export_path)
        elif format_type == 'csv':
            exporter.export_to_csv(export_path)
        else:
            raise Exception(f'Unsupported export format: {format_type}')
        
        self.update_state(state='PROGRESS', meta={'stage': 'Export complete', 'progress': 100})
        
        return {
            'status': 'success',
            'file_path': export_path,
            'filename': filename,
            'message': f'Project data exported to {format_type.upper()} successfully'
        }
        
    except Exception as e:
        raise Exception(f'Export failed: {str(e)}')


# Helper functions
def extract_bim_metadata(file_path, file_extension):
    """Extract metadata from BIM files."""
    try:
        if file_extension == 'ifc':
            # Basic IFC header parsing
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()[:50]  # Read first 50 lines for header
                metadata = {'elements': [], 'version': 'Unknown'}
                for line in lines:
                    if line.startswith('FILE_SCHEMA'):
                        metadata['version'] = line.strip()
                        break
                return metadata
        elif file_extension in ['json', 'geojson']:
            with open(file_path, 'r') as f:
                data = json.load(f)
                return {'type': 'geometry_data', 'features': len(data.get('features', []))}
        
        return {'type': 'processed', 'timestamp': datetime.now().isoformat()}
    except Exception as e:
        return {'error': str(e), 'type': 'error'}


def process_geometry_data(file_path):
    """Process geometric data files."""
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        return {
            'type': 'geometry',
            'features_count': len(data.get('features', [])),
            'processed_at': datetime.now().isoformat()
        }
    except Exception as e:
        return {'error': str(e)}


def import_dataframe_to_project(df, project):
    """Import DataFrame data to project as tasks."""
    imported = 0
    
    for _, row in df.iterrows():
        if 'name' in row and row['name']:
            # Check if task already exists
            existing_task = Task.query.filter_by(
                name=row['name'], 
                project_id=project.id
            ).first()
            
            if not existing_task:
                task = Task()
                task.name = row['name']
                task.description = row.get('description', '')
                task.project_id = project.id
                task.duration = row.get('duration', 1)
                task.progress = row.get('progress', 0)
                task.status = row.get('status', 'not_started')
                task.priority = row.get('priority', 'medium')
                
                # Handle dates
                if 'start_date' in row and row['start_date']:
                    task.start_date = pd.to_datetime(row['start_date']).date()
                if 'end_date' in row and row['end_date']:
                    task.end_date = pd.to_datetime(row['end_date']).date()
                
                # Handle costs
                task.budgeted_cost = row.get('budgeted_cost', 0)
                task.actual_cost = row.get('actual_cost', 0)
                
                db.session.add(task)
                imported += 1
    
    db.session.commit()
    return {'imported': imported}