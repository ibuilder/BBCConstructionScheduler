"""
Resources blueprint for resource management functionality.
"""

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from app import db
from models import Project, Resource
from forms import ResourceForm

resources_bp = Blueprint('resources', __name__, url_prefix='/resources')

@resources_bp.route('/projects/<int:project_id>/resources')
@login_required
def list(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    resources = Resource.query.filter_by(project_id=project_id, is_active=True).all()
    
    # Categorize resources
    crews = [r for r in resources if r.resource_type == 'crew']
    materials = [r for r in resources if r.resource_type == 'material']
    equipment = [r for r in resources if r.resource_type == 'equipment']
    
    return render_template('resources/list.html', 
                         project=project,
                         crews=crews,
                         materials=materials,
                         equipment=equipment)

@resources_bp.route('/projects/<int:project_id>/resources/new', methods=['GET', 'POST'])
@login_required
def create(project_id):
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to create resources', 'error')
        return redirect(url_for('resources.list', project_id=project_id))
    
    form = ResourceForm()
    
    if form.validate_on_submit():
        resource = Resource()
        resource.name = form.name.data
        resource.resource_type = form.resource_type.data
        resource.category = form.category.data
        resource.unit = form.unit.data
        resource.cost_per_unit = form.cost_per_unit.data or 0.00
        resource.availability = form.availability.data or 1
        resource.description = form.description.data
        resource.crew_size = form.crew_size.data
        resource.hourly_rate = form.hourly_rate.data
        resource.model_number = form.model_number.data
        resource.serial_number = form.serial_number.data
        resource.supplier = form.supplier.data
        resource.unit_weight = form.unit_weight.data
        resource.project_id = project_id
        db.session.add(resource)
        db.session.commit()
        flash('Resource created successfully!', 'success')
        return redirect(url_for('resources.list', project_id=project_id))
    
    return render_template('resources/create.html', form=form, project=project)