"""
Advanced cost tracking with budget integration and real-time updates.
"""

from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import func, and_
import json

from app import db
from models import Project, Task, Phase, Company, User

cost_tracking_bp = Blueprint('cost_tracking', __name__, url_prefix='/cost-tracking')

# Add new models for cost tracking
class CostCategory(db.Model):
    __tablename__ = 'cost_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CostEntry(db.Model):
    __tablename__ = 'cost_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('cost_categories.id'), nullable=False)
    
    description = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    entry_date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    
    # Cost types: labor, material, equipment, subcontractor, overhead
    cost_type = db.Column(db.String(50), nullable=False)
    
    # Invoice/receipt information
    invoice_number = db.Column(db.String(100))
    vendor = db.Column(db.String(100))
    
    # Approval workflow
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    approved_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = db.relationship('Project', backref='cost_entries')
    task = db.relationship('Task', backref='cost_entries')
    category = db.relationship('CostCategory', backref='cost_entries')
    created_by = db.relationship('User', foreign_keys=[created_by_id], backref='created_cost_entries')
    approved_by = db.relationship('User', foreign_keys=[approved_by_id], backref='approved_cost_entries')

class Budget(db.Model):
    __tablename__ = 'budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('cost_categories.id'), nullable=False)
    
    budgeted_amount = db.Column(db.Numeric(12, 2), nullable=False)
    consumed_amount = db.Column(db.Numeric(12, 2), default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = db.relationship('Project', backref='budgets')
    category = db.relationship('CostCategory', backref='budgets')

@cost_tracking_bp.route('/projects/<int:project_id>')
@login_required
def project_costs(project_id):
    """Cost tracking dashboard for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get cost summary by category
    cost_summary = db.session.query(
        CostCategory.name,
        CostCategory.id,
        func.sum(CostEntry.amount).label('total_spent'),
        func.sum(Budget.budgeted_amount).label('total_budget')
    ).join(
        CostEntry, CostEntry.category_id == CostCategory.id
    ).outerjoin(
        Budget, and_(Budget.category_id == CostCategory.id, Budget.project_id == project_id)
    ).filter(
        CostEntry.project_id == project_id,
        CostEntry.status == 'approved'
    ).group_by(CostCategory.id, CostCategory.name).all()
    
    # Get recent cost entries
    recent_entries = CostEntry.query.filter_by(project_id=project_id)\
        .order_by(CostEntry.created_at.desc())\
        .limit(20).all()
    
    # Get monthly spending trend
    monthly_spending = db.session.query(
        func.date_trunc('month', CostEntry.entry_date).label('month'),
        func.sum(CostEntry.amount).label('amount')
    ).filter(
        CostEntry.project_id == project_id,
        CostEntry.status == 'approved',
        CostEntry.entry_date >= datetime.now() - timedelta(days=365)
    ).group_by(func.date_trunc('month', CostEntry.entry_date))\
     .order_by(func.date_trunc('month', CostEntry.entry_date)).all()
    
    # Calculate key metrics
    total_spent = sum(entry.total_spent or 0 for entry in cost_summary)
    total_budget = sum(entry.total_budget or 0 for entry in cost_summary)
    budget_variance = total_budget - total_spent if total_budget else 0
    
    return render_template('cost_tracking/dashboard.html',
                         project=project,
                         cost_summary=cost_summary,
                         recent_entries=recent_entries,
                         monthly_spending=monthly_spending,
                         total_spent=total_spent,
                         total_budget=total_budget,
                         budget_variance=budget_variance)

@cost_tracking_bp.route('/projects/<int:project_id>/entries', methods=['GET', 'POST'])
@login_required
def cost_entries(project_id):
    """Manage cost entries for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if request.method == 'POST':
        data = request.get_json()
        
        # Create new cost entry
        entry = CostEntry()
        entry.project_id = project_id
        entry.task_id = data.get('task_id') if data.get('task_id') else None
        entry.category_id = data['category_id']
        entry.description = data['description']
        entry.amount = float(data['amount'])
        entry.cost_type = data['cost_type']
        entry.invoice_number = data.get('invoice_number', '')
        entry.vendor = data.get('vendor', '')
        entry.entry_date = datetime.strptime(data['entry_date'], '%Y-%m-%d').date()
        entry.created_by_id = current_user.id
        
        # Auto-approve for managers and above
        if current_user.role in ['admin', 'manager']:
            entry.status = 'approved'
            entry.approved_by_id = current_user.id
            entry.approved_at = datetime.utcnow()
        
        db.session.add(entry)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Cost entry created successfully',
            'entry_id': entry.id
        })
    
    # GET request - return cost entries
    entries = CostEntry.query.filter_by(project_id=project_id)\
        .order_by(CostEntry.entry_date.desc()).all()
    
    return jsonify({
        'entries': [{
            'id': entry.id,
            'description': entry.description,
            'amount': float(entry.amount),
            'cost_type': entry.cost_type,
            'entry_date': entry.entry_date.isoformat(),
            'status': entry.status,
            'vendor': entry.vendor,
            'invoice_number': entry.invoice_number,
            'category': entry.category.name,
            'created_by': entry.created_by.first_name + ' ' + entry.created_by.last_name
        } for entry in entries]
    })

@cost_tracking_bp.route('/entries/<int:entry_id>/approve', methods=['POST'])
@login_required
def approve_entry(entry_id):
    """Approve a cost entry."""
    entry = CostEntry.query.join(Project).filter(
        CostEntry.id == entry_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    entry.status = 'approved'
    entry.approved_by_id = current_user.id
    entry.approved_at = datetime.utcnow()
    
    # Update budget consumption
    budget = Budget.query.filter_by(
        project_id=entry.project_id,
        category_id=entry.category_id
    ).first()
    
    if budget:
        budget.consumed_amount = (budget.consumed_amount or 0) + entry.amount
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Cost entry approved successfully'
    })

@cost_tracking_bp.route('/entries/<int:entry_id>/reject', methods=['POST'])
@login_required
def reject_entry(entry_id):
    """Reject a cost entry."""
    entry = CostEntry.query.join(Project).filter(
        CostEntry.id == entry_id,
        Project.company_id == current_user.company_id
    ).first_or_404()
    
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    data = request.get_json()
    rejection_reason = data.get('reason', '')
    
    entry.status = 'rejected'
    entry.approved_by_id = current_user.id
    entry.approved_at = datetime.utcnow()
    
    # Store rejection reason in description or separate field
    if rejection_reason:
        entry.description = f"{entry.description} [REJECTED: {rejection_reason}]"
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Cost entry rejected'
    })

@cost_tracking_bp.route('/projects/<int:project_id>/budget', methods=['GET', 'POST'])
@login_required
def project_budget(project_id):
    """Manage project budget."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    if request.method == 'POST':
        if current_user.role not in ['admin', 'manager']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        data = request.get_json()
        
        for budget_item in data.get('budget_items', []):
            budget = Budget.query.filter_by(
                project_id=project_id,
                category_id=budget_item['category_id']
            ).first()
            
            if budget:
                budget.budgeted_amount = float(budget_item['amount'])
            else:
                budget = Budget()
                budget.project_id = project_id
                budget.category_id = budget_item['category_id']
                budget.budgeted_amount = float(budget_item['amount'])
                db.session.add(budget)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Budget updated successfully'
        })
    
    # GET request - return budget data
    budgets = Budget.query.filter_by(project_id=project_id).all()
    categories = CostCategory.query.filter_by(company_id=current_user.company_id, is_active=True).all()
    
    return jsonify({
        'budgets': [{
            'category_id': budget.category_id,
            'category_name': budget.category.name,
            'budgeted_amount': float(budget.budgeted_amount),
            'consumed_amount': float(budget.consumed_amount or 0),
            'remaining_amount': float(budget.budgeted_amount - (budget.consumed_amount or 0))
        } for budget in budgets],
        'categories': [{
            'id': cat.id,
            'name': cat.name,
            'description': cat.description
        } for cat in categories]
    })

@cost_tracking_bp.route('/projects/<int:project_id>/forecast')
@login_required
def cost_forecast(project_id):
    """Generate cost forecast for a project."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Get historical spending data
    monthly_spending = db.session.query(
        func.date_trunc('month', CostEntry.entry_date).label('month'),
        func.sum(CostEntry.amount).label('amount')
    ).filter(
        CostEntry.project_id == project_id,
        CostEntry.status == 'approved'
    ).group_by(func.date_trunc('month', CostEntry.entry_date))\
     .order_by(func.date_trunc('month', CostEntry.entry_date)).all()
    
    # Simple forecast calculation
    if len(monthly_spending) >= 2:
        recent_months = monthly_spending[-3:]  # Last 3 months
        avg_monthly_spending = sum(float(month.amount) for month in recent_months) / len(recent_months)
        
        # Project remaining months
        if project.end_date:
            remaining_months = max(1, (project.end_date.year - datetime.now().year) * 12 + 
                                     (project.end_date.month - datetime.now().month))
            projected_total = sum(float(month.amount) for month in monthly_spending) + (avg_monthly_spending * remaining_months)
        else:
            projected_total = sum(float(month.amount) for month in monthly_spending) + avg_monthly_spending * 6  # Default 6 months
    else:
        avg_monthly_spending = 0
        projected_total = 0
    
    # Get budget variance by category
    budget_analysis = db.session.query(
        CostCategory.name,
        Budget.budgeted_amount,
        func.sum(CostEntry.amount).label('spent_amount')
    ).join(
        Budget, Budget.category_id == CostCategory.id
    ).outerjoin(
        CostEntry, and_(CostEntry.category_id == CostCategory.id, CostEntry.project_id == project_id)
    ).filter(
        Budget.project_id == project_id
    ).group_by(CostCategory.name, Budget.budgeted_amount).all()
    
    return jsonify({
        'forecast': {
            'projected_total_cost': projected_total,
            'average_monthly_spending': avg_monthly_spending,
            'budget_variance': project.budget - projected_total if project.budget else 0,
            'completion_percentage': project.progress or 0
        },
        'budget_analysis': [{
            'category': analysis.name,
            'budgeted': float(analysis.budgeted_amount),
            'spent': float(analysis.spent_amount or 0),
            'variance': float(analysis.budgeted_amount) - float(analysis.spent_amount or 0),
            'variance_percentage': ((float(analysis.budgeted_amount) - float(analysis.spent_amount or 0)) / float(analysis.budgeted_amount) * 100) if analysis.budgeted_amount else 0
        } for analysis in budget_analysis],
        'monthly_trend': [{
            'month': month.month.isoformat() if hasattr(month.month, 'isoformat') else str(month.month),
            'amount': float(month.amount)
        } for month in monthly_spending]
    })

@cost_tracking_bp.route('/categories', methods=['GET', 'POST'])
@login_required
def cost_categories():
    """Manage cost categories."""
    if request.method == 'POST':
        if current_user.role not in ['admin', 'manager']:
            return jsonify({'error': 'Insufficient permissions'}), 403
        
        data = request.get_json()
        
        category = CostCategory()
        category.name = data['name']
        category.description = data.get('description', '')
        category.company_id = current_user.company_id
        
        db.session.add(category)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Cost category created successfully',
            'category_id': category.id
        })
    
    # GET request
    categories = CostCategory.query.filter_by(
        company_id=current_user.company_id,
        is_active=True
    ).all()
    
    return jsonify({
        'categories': [{
            'id': cat.id,
            'name': cat.name,
            'description': cat.description,
            'created_at': cat.created_at.isoformat()
        } for cat in categories]
    })

@cost_tracking_bp.route('/reports/summary/<int:project_id>')
@login_required
def cost_summary_report(project_id):
    """Generate comprehensive cost summary report."""
    project = Project.query.filter_by(id=project_id, company_id=current_user.company_id).first_or_404()
    
    # Summary by cost type
    cost_type_summary = db.session.query(
        CostEntry.cost_type,
        func.sum(CostEntry.amount).label('total_amount'),
        func.count(CostEntry.id).label('entry_count')
    ).filter(
        CostEntry.project_id == project_id,
        CostEntry.status == 'approved'
    ).group_by(CostEntry.cost_type).all()
    
    # Summary by phase/task
    task_summary = db.session.query(
        Task.name,
        func.sum(CostEntry.amount).label('total_cost')
    ).join(
        CostEntry, CostEntry.task_id == Task.id
    ).filter(
        Task.project_id == project_id,
        CostEntry.status == 'approved'
    ).group_by(Task.name).all()
    
    # Top vendors by spend
    vendor_summary = db.session.query(
        CostEntry.vendor,
        func.sum(CostEntry.amount).label('total_amount')
    ).filter(
        CostEntry.project_id == project_id,
        CostEntry.status == 'approved',
        CostEntry.vendor != ''
    ).group_by(CostEntry.vendor)\
     .order_by(func.sum(CostEntry.amount).desc())\
     .limit(10).all()
    
    return jsonify({
        'project': {
            'id': project.id,
            'name': project.name,
            'budget': float(project.budget) if project.budget else 0
        },
        'cost_by_type': [{
            'type': summary.cost_type,
            'amount': float(summary.total_amount),
            'count': summary.entry_count
        } for summary in cost_type_summary],
        'cost_by_task': [{
            'task': summary.name,
            'amount': float(summary.total_cost)
        } for summary in task_summary],
        'top_vendors': [{
            'vendor': summary.vendor,
            'amount': float(summary.total_amount)
        } for summary in vendor_summary],
        'generated_at': datetime.now().isoformat()
    })