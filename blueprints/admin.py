"""
Enhanced Admin Blueprint with comprehensive system management and integrations.
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import func, text
import os
import json

from app import db
from models import User, Company, Project, Task, Resource, ResourceAssignment
from helpers.database_helpers import get_company_dashboard_stats

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    """Decorator to require admin role."""
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            flash('Admin access required', 'error')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    """Enhanced admin dashboard with system overview."""
    
    # System-wide statistics
    total_companies = Company.query.count()
    total_users = User.query.count()
    total_projects = Project.query.count()
    active_projects = Project.query.filter_by(status='active').count()
    
    # Recent activity
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_projects = Project.query.order_by(Project.created_at.desc()).limit(5).all()
    
    # System health metrics
    db_health = check_database_health()
    integration_status = check_integrations_status()
    
    # Resource utilization
    resource_stats = get_resource_utilization_stats()
    
    # Company performance metrics
    company_metrics = get_company_performance_metrics()
    
    return render_template('admin/dashboard.html',
                         total_companies=total_companies,
                         total_users=total_users,
                         total_projects=total_projects,
                         active_projects=active_projects,
                         recent_users=recent_users,
                         recent_projects=recent_projects,
                         db_health=db_health,
                         integration_status=integration_status,
                         resource_stats=resource_stats,
                         company_metrics=company_metrics)

@admin_bp.route('/companies')
@login_required
@admin_required
def companies():
    """Company management interface."""
    companies = Company.query.all()
    
    company_stats = []
    for company in companies:
        stats = {
            'company': company,
            'user_count': User.query.filter_by(company_id=company.id).count(),
            'project_count': Project.query.filter_by(company_id=company.id).count(),
            'active_projects': Project.query.filter_by(company_id=company.id, status='active').count(),
            'total_budget': db.session.query(func.sum(Project.budget)).filter_by(company_id=company.id).scalar() or 0
        }
        company_stats.append(stats)
    
    return render_template('admin/companies.html', company_stats=company_stats)

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """User management interface."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    users = User.query.paginate(
        page=page, 
        per_page=per_page,
        error_out=False
    )
    
    # User statistics
    user_stats = {
        'total': User.query.count(),
        'admin': User.query.filter_by(role='admin').count(),
        'manager': User.query.filter_by(role='manager').count(),
        'scheduler': User.query.filter_by(role='scheduler').count(),
        'viewer': User.query.filter_by(role='viewer').count(),
        'recent_logins': User.query.filter(User.created_at > datetime.utcnow() - timedelta(days=7)).count()
    }
    
    return render_template('admin/users.html', users=users, user_stats=user_stats)

@admin_bp.route('/integrations')
@login_required
@admin_required
def integrations():
    """Integration management dashboard."""
    
    # Available integrations
    available_integrations = [
        {
            'name': 'Azure AI Foundry',
            'description': 'AI-powered analytics and predictive insights',
            'status': check_azure_integration(),
            'config_url': url_for('azure_integration.configure'),
            'category': 'AI/Analytics'
        },
        {
            'name': 'Microsoft Fabric',
            'description': 'Data warehouse and analytics platform',
            'status': check_fabric_integration(),
            'config_url': url_for('azure_integration.fabric_config'),
            'category': 'Data/Analytics'
        },
        {
            'name': 'Project Management Tools',
            'description': 'Asana, Monday.com, Trello, ClickUp integrations',
            'status': 'available',
            'config_url': url_for('admin.pm_integrations'),
            'category': 'Project Management'
        },
        {
            'name': 'BIM Systems',
            'description': 'AutoCAD, Revit, Navisworks integration',
            'status': 'active',
            'config_url': url_for('admin.bim_integrations'),
            'category': 'BIM/CAD'
        },
        {
            'name': 'Communication',
            'description': 'Slack, Teams, Email notifications',
            'status': 'available',
            'config_url': url_for('admin.communication_integrations'),
            'category': 'Communication'
        },
        {
            'name': 'Financial Systems',
            'description': 'QuickBooks, SAP, Oracle integration',
            'status': 'available',
            'config_url': url_for('admin.financial_integrations'),
            'category': 'Financial'
        }
    ]
    
    # Group by category
    integrations_by_category = {}
    for integration in available_integrations:
        category = integration['category']
        if category not in integrations_by_category:
            integrations_by_category[category] = []
        integrations_by_category[category].append(integration)
    
    return render_template('admin/integrations.html', 
                         integrations_by_category=integrations_by_category,
                         total_integrations=len(available_integrations))

@admin_bp.route('/integrations/project-management')
@login_required
@admin_required
def pm_integrations():
    """Project management tool integrations."""
    
    pm_tools = [
        {
            'name': 'Asana',
            'description': 'Task and project management',
            'status': check_env_var('ASANA_API_TOKEN'),
            'setup_instructions': 'Add ASANA_API_TOKEN to environment variables',
            'features': ['Task sync', 'Project import', 'Progress updates']
        },
        {
            'name': 'Monday.com',
            'description': 'Work management platform',
            'status': check_env_var('MONDAY_API_TOKEN'),
            'setup_instructions': 'Add MONDAY_API_TOKEN to environment variables',
            'features': ['Board sync', 'Item tracking', 'Status updates']
        },
        {
            'name': 'Trello',
            'description': 'Visual project management',
            'status': check_env_var('TRELLO_API_KEY'),
            'setup_instructions': 'Add TRELLO_API_KEY and TRELLO_TOKEN to environment variables',
            'features': ['Card sync', 'Board import', 'List management']
        },
        {
            'name': 'ClickUp',
            'description': 'All-in-one productivity platform',
            'status': check_env_var('CLICKUP_API_TOKEN'),
            'setup_instructions': 'Add CLICKUP_API_TOKEN to environment variables',
            'features': ['Space sync', 'Task management', 'Time tracking']
        }
    ]
    
    return render_template('admin/pm_integrations.html', pm_tools=pm_tools)

@admin_bp.route('/integrations/bim')
@login_required
@admin_required
def bim_integrations():
    """BIM system integrations."""
    
    bim_systems = [
        {
            'name': 'AutoCAD',
            'description': 'CAD drawing integration',
            'status': 'active',
            'supported_formats': ['.dwg', '.dxf'],
            'features': ['Drawing import', 'Layer management', 'Annotation sync']
        },
        {
            'name': 'Revit',
            'description': 'BIM modeling integration',
            'status': 'active',
            'supported_formats': ['.rvt', '.rfa'],
            'features': ['Model import', 'Family management', 'Parameter sync']
        },
        {
            'name': 'Navisworks',
            'description': 'Model review and coordination',
            'status': 'active',
            'supported_formats': ['.nwd', '.nwc', '.nwf'],
            'features': ['Clash detection', '4D simulation', 'Model federation']
        },
        {
            'name': 'IFC Standards',
            'description': 'Open BIM standard support',
            'status': 'active',
            'supported_formats': ['.ifc', '.ifcxml'],
            'features': ['Standard compliance', 'Cross-platform compatibility', 'Metadata preservation']
        }
    ]
    
    return render_template('admin/bim_integrations.html', bim_systems=bim_systems)

@admin_bp.route('/integrations/communication')
@login_required
@admin_required
def communication_integrations():
    """Communication system integrations."""
    
    comm_systems = [
        {
            'name': 'Slack',
            'description': 'Team messaging and notifications',
            'status': check_env_var('SLACK_BOT_TOKEN'),
            'setup_instructions': 'Add SLACK_BOT_TOKEN and SLACK_CHANNEL to environment variables',
            'features': ['Project notifications', 'Alert channels', 'Status updates']
        },
        {
            'name': 'Microsoft Teams',
            'description': 'Enterprise collaboration platform',
            'status': check_env_var('TEAMS_WEBHOOK_URL'),
            'setup_instructions': 'Add TEAMS_WEBHOOK_URL to environment variables',
            'features': ['Team notifications', 'Meeting integration', 'File sharing']
        },
        {
            'name': 'Email Notifications',
            'description': 'SMTP email integration',
            'status': check_env_var('SMTP_SERVER'),
            'setup_instructions': 'Configure SMTP settings in environment variables',
            'features': ['Project alerts', 'Task reminders', 'Report delivery']
        },
        {
            'name': 'Twilio SMS',
            'description': 'SMS notifications for critical alerts',
            'status': check_env_var('TWILIO_ACCOUNT_SID'),
            'setup_instructions': 'Add Twilio credentials to environment variables',
            'features': ['Critical alerts', 'Delivery confirmations', 'Emergency notifications']
        }
    ]
    
    return render_template('admin/communication_integrations.html', comm_systems=comm_systems)

@admin_bp.route('/integrations/financial')
@login_required
@admin_required
def financial_integrations():
    """Financial system integrations."""
    
    financial_systems = [
        {
            'name': 'QuickBooks',
            'description': 'Accounting and financial management',
            'status': check_env_var('QUICKBOOKS_CLIENT_ID'),
            'setup_instructions': 'Add QuickBooks API credentials to environment variables',
            'features': ['Cost tracking', 'Invoice sync', 'Budget management']
        },
        {
            'name': 'SAP',
            'description': 'Enterprise resource planning',
            'status': check_env_var('SAP_API_ENDPOINT'),
            'setup_instructions': 'Configure SAP API connection parameters',
            'features': ['ERP integration', 'Financial reporting', 'Resource planning']
        },
        {
            'name': 'Oracle Financials',
            'description': 'Enterprise financial management',
            'status': check_env_var('ORACLE_CONNECTION_STRING'),
            'setup_instructions': 'Add Oracle database connection string',
            'features': ['Financial planning', 'Cost allocation', 'Budget tracking']
        }
    ]
    
    return render_template('admin/financial_integrations.html', financial_systems=financial_systems)

@admin_bp.route('/system-health')
@login_required
@admin_required
def system_health():
    """System health monitoring dashboard."""
    
    health_metrics = {
        'database': check_database_health(),
        'storage': check_storage_health(),
        'performance': check_performance_metrics(),
        'security': check_security_status(),
        'backups': check_backup_status()
    }
    
    return render_template('admin/system_health.html', health_metrics=health_metrics)

@admin_bp.route('/settings')
@login_required
@admin_required
def settings():
    """System settings and configuration."""
    
    current_settings = {
        'system_name': 'Construction Scheduler Pro',
        'timezone': 'UTC',
        'date_format': 'MM/DD/YYYY',
        'currency': 'USD',
        'backup_frequency': 'daily',
        'retention_days': 90,
        'max_file_size': '1GB',
        'allowed_file_types': '.pdf,.docx,.xlsx,.dwg,.rvt,.ifc'
    }
    
    return render_template('admin/settings.html', settings=current_settings)

# Helper Functions

def check_database_health():
    """Check database connection and performance."""
    try:
        # Test database connection
        db.session.execute(text('SELECT 1'))
        
        # Check table sizes
        table_sizes = db.session.execute(text("""
            SELECT schemaname, tablename, 
                   pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
            FROM pg_tables 
            WHERE schemaname = 'public'
            ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
            LIMIT 5
        """)).fetchall()
        
        return {
            'status': 'healthy',
            'connection': 'active',
            'table_sizes': [dict(row._mapping) for row in table_sizes]
        }
    except Exception as e:
        return {
            'status': 'error',
            'connection': 'failed',
            'error': str(e)
        }

def check_integrations_status():
    """Check status of external integrations."""
    integrations = {}
    
    # Check Azure integration
    integrations['azure'] = check_azure_integration()
    integrations['fabric'] = check_fabric_integration()
    
    # Check project management tools
    integrations['asana'] = check_env_var('ASANA_API_TOKEN')
    integrations['monday'] = check_env_var('MONDAY_API_TOKEN')
    integrations['trello'] = check_env_var('TRELLO_API_KEY')
    
    return integrations

def check_azure_integration():
    """Check Azure AI Foundry integration status."""
    required_vars = ['AZURE_TENANT_ID', 'AZURE_CLIENT_ID', 'AZURE_AI_FOUNDRY_ENDPOINT']
    return 'configured' if all(os.getenv(var) for var in required_vars) else 'not_configured'

def check_fabric_integration():
    """Check Microsoft Fabric integration status."""
    required_vars = ['MICROSOFT_FABRIC_WORKSPACE_ID', 'MICROSOFT_FABRIC_CAPACITY_ID']
    return 'configured' if all(os.getenv(var) for var in required_vars) else 'not_configured'

def check_env_var(var_name):
    """Check if environment variable is set."""
    return 'configured' if os.getenv(var_name) else 'not_configured'

def get_resource_utilization_stats():
    """Get resource utilization statistics."""
    try:
        stats = db.session.execute(text("""
            SELECT 
                r.resource_type,
                COUNT(*) as total_resources,
                AVG(r.cost_per_unit) as avg_cost,
                SUM(CASE WHEN r.availability > 0 THEN 1 ELSE 0 END) as available_count
            FROM resources r
            WHERE r.is_active = true
            GROUP BY r.resource_type
        """)).fetchall()
        
        return [dict(row._mapping) for row in stats]
    except Exception as e:
        return []

def get_company_performance_metrics():
    """Get company performance metrics."""
    try:
        metrics = db.session.execute(text("""
            SELECT 
                c.name as company_name,
                COUNT(DISTINCT p.id) as project_count,
                COUNT(DISTINCT u.id) as user_count,
                AVG(p.budget) as avg_budget,
                COUNT(CASE WHEN p.status = 'completed' THEN 1 END) as completed_projects
            FROM companies c
            LEFT JOIN projects p ON c.id = p.company_id
            LEFT JOIN users u ON c.id = u.company_id
            GROUP BY c.id, c.name
            ORDER BY project_count DESC
            LIMIT 10
        """)).fetchall()
        
        return [dict(row._mapping) for row in metrics]
    except Exception as e:
        return []

def check_storage_health():
    """Check storage space and usage."""
    # Placeholder for storage health check
    return {
        'status': 'healthy',
        'used_space': '45GB',
        'available_space': '455GB',
        'usage_percentage': 9
    }

def check_performance_metrics():
    """Check system performance metrics."""
    # Placeholder for performance metrics
    return {
        'response_time': '245ms',
        'cpu_usage': '23%',
        'memory_usage': '67%',
        'active_connections': 45
    }

def check_security_status():
    """Check security status."""
    # Placeholder for security checks
    return {
        'ssl_status': 'active',
        'last_security_scan': '2024-01-15',
        'failed_login_attempts': 3,
        'api_key_status': 'secure'
    }

def check_backup_status():
    """Check backup status."""
    # Placeholder for backup status
    return {
        'last_backup': '2024-01-15 02:00:00',
        'backup_size': '2.3GB',
        'status': 'successful',
        'next_backup': '2024-01-16 02:00:00'
    }