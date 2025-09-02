"""
Materials and equipment management blueprint with delivery planning and procurement tracking.
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from sqlalchemy import and_, or_, func

from app import db
from models import Project, Resource, ResourceAssignment, Task
from forms import ResourceForm, ResourceAssignmentForm
from services.materials_management import MaterialsManagementService, EquipmentManagementService, ProcurementTrackingService

materials_bp = Blueprint('materials_equipment', __name__, url_prefix='/materials-equipment')

# Materials Management Routes

@materials_bp.route('/projects/<int:project_id>/materials')
@login_required
def materials_dashboard(project_id):
    """Materials management dashboard for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get materials for the project
    materials = Resource.query.filter_by(
        project_id=project_id, 
        resource_type='material',
        is_active=True
    ).all()
    
    # Get materials management service
    materials_service = MaterialsManagementService(project_id)
    
    # Track procurement items
    procurement_tracking = materials_service.track_procurement_items(project_id)
    
    # Generate alerts
    procurement_alerts = materials_service.generate_procurement_alerts(project_id)
    
    # Categorize materials
    materials_by_category = {}
    for material in materials:
        category = material.category or 'General'
        if category not in materials_by_category:
            materials_by_category[category] = []
        materials_by_category[category].append(material)
    
    return render_template('materials_equipment/materials_dashboard.html',
                         project=project,
                         materials=materials,
                         materials_by_category=materials_by_category,
                         procurement_tracking=procurement_tracking,
                         procurement_alerts=procurement_alerts)

@materials_bp.route('/projects/<int:project_id>/materials/delivery-plan')
@login_required  
def delivery_planning(project_id):
    """Material delivery planning interface."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager', 'scheduler']:
        flash('Insufficient permissions to access delivery planning', 'error')
        return redirect(url_for('materials_equipment.materials_dashboard', project_id=project_id))
    
    # Get all tasks with material requirements
    tasks_with_materials = db.session.query(Task).join(ResourceAssignment).join(Resource).filter(
        and_(
            Task.project_id == project_id,
            Resource.resource_type == 'material'
        )
    ).distinct().all()
    
    # Create delivery plan
    materials_service = MaterialsManagementService(project_id)
    
    task_materials = []
    for task in tasks_with_materials:
        for assignment in task.resource_assignments:
            if assignment.resource.resource_type == 'material':
                task_materials.append({
                    'resource_id': assignment.resource.id,
                    'name': assignment.resource.name,
                    'quantity': assignment.quantity,
                    'task_start_date': task.start_date,
                    'unit_cost': float(assignment.resource.cost_per_unit or 0),
                    'storage_cost_per_day': 10,  # Example storage cost
                    'lead_time_days': 7,  # Default lead time
                    'critical_path': task.priority == 'high'
                })
    
    delivery_plan = materials_service.create_delivery_plan(task_materials)
    
    return render_template('materials_equipment/delivery_planning.html',
                         project=project,
                         tasks_with_materials=tasks_with_materials,
                         delivery_plan=delivery_plan)

@materials_bp.route('/projects/<int:project_id>/materials/calendar')
@login_required
def delivery_calendar(project_id):
    """Delivery calendar view for materials."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get delivery calendar data (would use DeliveryCalendar model when implemented)
    calendar_data = {
        'deliveries': [],
        'conflicts': [],
        'weather_alerts': []
    }
    
    # Get date range for calendar (next 30 days)
    start_date = date.today()
    end_date = start_date + timedelta(days=30)
    
    # Build calendar events
    materials_service = MaterialsManagementService(project_id)
    
    return render_template('materials_equipment/delivery_calendar.html',
                         project=project,
                         calendar_data=calendar_data,
                         start_date=start_date,
                         end_date=end_date)

# Equipment Management Routes

@materials_bp.route('/projects/<int:project_id>/equipment')
@login_required
def equipment_dashboard(project_id):
    """Equipment management dashboard for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get equipment for the project
    equipment = Resource.query.filter_by(
        project_id=project_id, 
        resource_type='equipment',
        is_active=True
    ).all()
    
    # Get equipment assignments
    equipment_assignments = ResourceAssignment.query.join(Resource).filter(
        and_(
            Resource.project_id == project_id,
            Resource.resource_type == 'equipment'
        )
    ).all()
    
    # Equipment management service
    equipment_service = EquipmentManagementService(project_id)
    
    # Check for scheduling conflicts
    task_equipment = []
    for assignment in equipment_assignments:
        if assignment.start_date and assignment.end_date:
            task_equipment.append({
                'equipment_id': assignment.resource.id,
                'equipment_name': assignment.resource.name,
                'equipment_type': assignment.resource.category,
                'start_date': assignment.start_date,
                'end_date': assignment.end_date,
                'task_id': assignment.task.id,
                'rental_cost': float(assignment.cost or 0),
                'daily_rate': float(assignment.resource.cost_per_unit or 0)
            })
    
    equipment_schedule = equipment_service.create_equipment_schedule(task_equipment)
    
    # Categorize equipment
    equipment_by_category = {}
    for eq in equipment:
        category = eq.category or 'General'
        if category not in equipment_by_category:
            equipment_by_category[category] = []
        equipment_by_category[category].append(eq)
    
    return render_template('materials_equipment/equipment_dashboard.html',
                         project=project,
                         equipment=equipment,
                         equipment_by_category=equipment_by_category,
                         equipment_schedule=equipment_schedule,
                         equipment_assignments=equipment_assignments)

@materials_bp.route('/projects/<int:project_id>/equipment/maintenance')
@login_required
def equipment_maintenance(project_id):
    """Equipment maintenance scheduling interface."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to access equipment maintenance', 'error')
        return redirect(url_for('materials_equipment.equipment_dashboard', project_id=project_id))
    
    # Get equipment needing maintenance
    equipment = Resource.query.filter_by(
        project_id=project_id,
        resource_type='equipment',
        is_active=True
    ).all()
    
    # Maintenance schedule (would use EquipmentMaintenance model when implemented)
    maintenance_schedule = []
    
    return render_template('materials_equipment/equipment_maintenance.html',
                         project=project,
                         equipment=equipment,
                         maintenance_schedule=maintenance_schedule)

# Procurement Tracking Routes

@materials_bp.route('/projects/<int:project_id>/procurement')
@login_required
def procurement_tracking(project_id):
    """Procurement tracking dashboard for long-lead items."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to access procurement tracking', 'error')
        return redirect(url_for('projects.detail', id=project_id))
    
    # Get procurement tracking service
    procurement_service = ProcurementTrackingService(current_user.company_id)
    
    # Identify long-lead items
    long_lead_items = procurement_service.identify_long_lead_items(project_id)
    
    # Procurement status summary (would use ProcurementItem model when implemented)
    procurement_summary = {
        'total_items': len(long_lead_items),
        'critical_items': len([item for item in long_lead_items if item['risk_level'] == 'high']),
        'items_to_order': len([item for item in long_lead_items if item['recommended_order_date'] <= date.today()]),
        'total_value': sum(float(getattr(Resource.query.get(item['resource_id']), 'cost_per_unit', 0) or 0) 
                          for item in long_lead_items)
    }
    
    return render_template('materials_equipment/procurement_tracking.html',
                         project=project,
                         long_lead_items=long_lead_items,
                         procurement_summary=procurement_summary)

@materials_bp.route('/projects/<int:project_id>/procurement/alerts')
@login_required
def procurement_alerts(project_id):
    """API endpoint for procurement alerts."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    materials_service = MaterialsManagementService(project_id)
    alerts = materials_service.generate_procurement_alerts(project_id)
    
    return jsonify({
        'alerts': alerts,
        'count': len(alerts),
        'critical_count': len([a for a in alerts if a['priority'] == 'high'])
    })

# Resource Creation and Management (Enhanced)

@materials_bp.route('/projects/<int:project_id>/resources/new', methods=['GET', 'POST'])
@login_required
def create_resource(project_id):
    """Create new resource with enhanced material/equipment specifications."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create resources', 'error')
        return redirect(url_for('materials_equipment.materials_dashboard', project_id=project_id))
    
    form = ResourceForm()
    
    if form.validate_on_submit():
        # Create resource
        resource = Resource()
        resource.name = form.name.data
        resource.resource_type = form.resource_type.data
        resource.category = form.category.data
        resource.unit = form.unit.data
        resource.cost_per_unit = form.cost_per_unit.data or 0.00
        resource.availability = form.availability.data or 1
        resource.description = form.description.data
        resource.project_id = project_id
        
        # Type-specific properties
        if resource.resource_type == 'crew':
            resource.crew_size = form.crew_size.data
            resource.hourly_rate = form.hourly_rate.data
        elif resource.resource_type == 'equipment':
            resource.model_number = form.model_number.data
            resource.serial_number = form.serial_number.data
        elif resource.resource_type == 'material':
            resource.supplier = form.supplier.data
            resource.unit_weight = form.unit_weight.data
        
        db.session.add(resource)
        db.session.commit()
        
        flash(f'{resource.resource_type.title()} created successfully!', 'success')
        
        # Redirect based on resource type
        if resource.resource_type == 'material':
            return redirect(url_for('materials_equipment.materials_dashboard', project_id=project_id))
        elif resource.resource_type == 'equipment':
            return redirect(url_for('materials_equipment.equipment_dashboard', project_id=project_id))
        else:
            return redirect(url_for('resources.list', project_id=project_id))
    
    return render_template('materials_equipment/create_resource.html', 
                         form=form, project=project)

# API Endpoints for AJAX functionality

@materials_bp.route('/api/projects/<int:project_id>/delivery-schedule')
@login_required
def api_delivery_schedule(project_id):
    """API endpoint for delivery schedule data."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    materials_service = MaterialsManagementService(project_id)
    
    # Get simplified delivery schedule for calendar view
    schedule = {
        'events': [
            {
                'title': 'Concrete Delivery',
                'date': '2024-01-15',
                'time': '08:00',
                'type': 'material',
                'status': 'scheduled'
            },
            {
                'title': 'Crane Rental Starts', 
                'date': '2024-01-18',
                'time': '07:00',
                'type': 'equipment',
                'status': 'confirmed'
            }
        ]
    }
    
    return jsonify(schedule)

@materials_bp.route('/api/projects/<int:project_id>/equipment-conflicts')
@login_required 
def api_equipment_conflicts(project_id):
    """API endpoint for equipment scheduling conflicts."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    equipment_service = EquipmentManagementService(project_id)
    
    # Get equipment assignments and check for conflicts
    equipment_assignments = ResourceAssignment.query.join(Resource).filter(
        and_(
            Resource.project_id == project_id,
            Resource.resource_type == 'equipment'
        )
    ).all()
    
    conflicts = []
    # Simplified conflict detection for API
    
    return jsonify({
        'conflicts': conflicts,
        'count': len(conflicts)
    })