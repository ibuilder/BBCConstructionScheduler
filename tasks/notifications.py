"""
Background tasks for sending notifications and emails.
"""
import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date, timedelta

from celery_app import celery
from app import db
from models import Project, Task, User, Company


@celery.task(bind=True, name='tasks.notifications.send_task_reminder')
def send_task_reminder(self, task_id, user_id):
    """Send task deadline reminder to assigned user."""
    try:
        task = Task.query.get(task_id)
        user = User.query.get(user_id)
        
        if not task or not user:
            raise Exception('Task or user not found')
        
        project = Project.query.get(task.project_id)
        
        # Create email content
        subject = f'Task Reminder: {task.name} - Due Soon'
        
        html_content = f"""
        <html>
        <head></head>
        <body>
            <h2>Task Reminder</h2>
            <p>Hello {user.full_name or user.username},</p>
            <p>This is a reminder that the following task is due soon:</p>
            
            <div style="border: 1px solid #ddd; padding: 15px; margin: 10px 0;">
                <h3>{task.name}</h3>
                <p><strong>Project:</strong> {project.name}</p>
                <p><strong>Due Date:</strong> {task.end_date.strftime('%B %d, %Y') if task.end_date else 'Not set'}</p>
                <p><strong>Status:</strong> {task.status.replace('_', ' ').title()}</p>
                <p><strong>Progress:</strong> {task.progress}%</p>
                {f'<p><strong>Description:</strong> {task.description}</p>' if task.description else ''}
            </div>
            
            <p>Please update your progress or contact your project manager if you need assistance.</p>
            
            <p>Best regards,<br>
            Construction Scheduler Team</p>
        </body>
        </html>
        """
        
        # Send email
        send_result = send_email(user.email, subject, html_content)
        
        return {
            'status': 'success' if send_result else 'failed',
            'task_id': task_id,
            'user_email': user.email,
            'message': 'Task reminder sent successfully' if send_result else 'Failed to send reminder'
        }
        
    except Exception as e:
        raise Exception(f'Task reminder failed: {str(e)}')


@celery.task(bind=True, name='tasks.notifications.send_project_status_update')
def send_project_status_update(self, project_id, recipient_emails):
    """Send project status update to stakeholders."""
    try:
        project = Project.query.get(project_id)
        if not project:
            raise Exception('Project not found')
        
        # Calculate project metrics
        tasks = Task.query.filter_by(project_id=project_id).all()
        total_tasks = len(tasks)
        completed_tasks = len([t for t in tasks if t.status == 'completed'])
        in_progress_tasks = len([t for t in tasks if t.status == 'in_progress'])
        overdue_tasks = len([t for t in tasks if t.end_date and t.end_date < date.today() and t.status != 'completed'])
        
        completion_percentage = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        
        # Budget analysis
        total_budgeted = sum(float(task.budgeted_cost or 0) for task in tasks)
        total_spent = sum(float(task.actual_cost or 0) for task in tasks)
        budget_utilization = (total_spent / total_budgeted * 100) if total_budgeted > 0 else 0
        
        # Create email content
        subject = f'Project Status Update: {project.name}'
        
        html_content = f"""
        <html>
        <head>
            <style>
                .metric-box {{
                    display: inline-block;
                    border: 1px solid #ddd;
                    padding: 10px;
                    margin: 5px;
                    text-align: center;
                    min-width: 120px;
                }}
                .status-good {{ color: #28a745; }}
                .status-warning {{ color: #ffc107; }}
                .status-danger {{ color: #dc3545; }}
            </style>
        </head>
        <body>
            <h2>Project Status Update</h2>
            <p>Here's the latest status for project: <strong>{project.name}</strong></p>
            
            <h3>Key Metrics</h3>
            <div>
                <div class="metric-box">
                    <div>Completion</div>
                    <div class="{'status-good' if completion_percentage > 75 else 'status-warning' if completion_percentage > 25 else 'status-danger'}">
                        {completion_percentage:.1f}%
                    </div>
                </div>
                
                <div class="metric-box">
                    <div>Total Tasks</div>
                    <div>{total_tasks}</div>
                </div>
                
                <div class="metric-box">
                    <div>Completed</div>
                    <div class="status-good">{completed_tasks}</div>
                </div>
                
                <div class="metric-box">
                    <div>In Progress</div>
                    <div class="status-warning">{in_progress_tasks}</div>
                </div>
                
                {f'<div class="metric-box"><div>Overdue</div><div class="status-danger">{overdue_tasks}</div></div>' if overdue_tasks > 0 else ''}
            </div>
            
            <h3>Budget Status</h3>
            <div>
                <div class="metric-box">
                    <div>Budget Utilization</div>
                    <div class="{'status-good' if budget_utilization < 80 else 'status-warning' if budget_utilization < 100 else 'status-danger'}">
                        {budget_utilization:.1f}%
                    </div>
                </div>
                
                <div class="metric-box">
                    <div>Budgeted</div>
                    <div>${total_budgeted:,.2f}</div>
                </div>
                
                <div class="metric-box">
                    <div>Spent</div>
                    <div>${total_spent:,.2f}</div>
                </div>
            </div>
            
            {generate_status_alerts_html(overdue_tasks, budget_utilization, completion_percentage)}
            
            <p>Project Timeline:</p>
            <ul>
                <li><strong>Start Date:</strong> {project.start_date.strftime('%B %d, %Y') if project.start_date else 'Not set'}</li>
                <li><strong>Target End Date:</strong> {project.end_date.strftime('%B %d, %Y') if project.end_date else 'Not set'}</li>
                <li><strong>Current Status:</strong> {project.status.replace('_', ' ').title()}</li>
            </ul>
            
            <p>This report was generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}.</p>
            
            <p>Best regards,<br>
            Construction Scheduler Team</p>
        </body>
        </html>
        """
        
        # Send to all recipients
        sent_count = 0
        failed_emails = []
        
        for email in recipient_emails:
            if send_email(email, subject, html_content):
                sent_count += 1
            else:
                failed_emails.append(email)
        
        return {
            'status': 'success' if sent_count > 0 else 'failed',
            'project_id': project_id,
            'sent_count': sent_count,
            'failed_emails': failed_emails,
            'message': f'Project status update sent to {sent_count}/{len(recipient_emails)} recipients'
        }
        
    except Exception as e:
        raise Exception(f'Project status update failed: {str(e)}')


@celery.task(bind=True, name='tasks.notifications.send_daily_digest')
def send_daily_digest(self, company_id, user_id):
    """Send daily digest to users with their tasks and updates."""
    try:
        company = Company.query.get(company_id)
        user = User.query.get(user_id)
        
        if not company or not user:
            raise Exception('Company or user not found')
        
        # Get user's tasks due today or overdue
        today = date.today()
        tomorrow = today + timedelta(days=1)
        
        due_today = Task.query.join(Project).filter(
            Project.company_id == company_id,
            Task.assigned_to_id == user_id,
            Task.end_date == today,
            Task.status != 'completed'
        ).all()
        
        due_tomorrow = Task.query.join(Project).filter(
            Project.company_id == company_id,
            Task.assigned_to_id == user_id,
            Task.end_date == tomorrow,
            Task.status != 'completed'
        ).all()
        
        overdue = Task.query.join(Project).filter(
            Project.company_id == company_id,
            Task.assigned_to_id == user_id,
            Task.end_date < today,
            Task.status != 'completed'
        ).all()
        
        # Get recently completed tasks (last 7 days)
        week_ago = today - timedelta(days=7)
        recently_completed = Task.query.join(Project).filter(
            Project.company_id == company_id,
            Task.assigned_to_id == user_id,
            Task.status == 'completed',
            Task.updated_at >= week_ago
        ).all()
        
        # Create digest email
        subject = f'Daily Digest - {today.strftime("%B %d, %Y")}'
        
        html_content = f"""
        <html>
        <head>
            <style>
                .task-list {{ margin: 10px 0; }}
                .task-item {{ 
                    border-left: 4px solid #007bff; 
                    padding: 10px; 
                    margin: 5px 0; 
                    background: #f8f9fa; 
                }}
                .overdue {{ border-left-color: #dc3545; }}
                .due-today {{ border-left-color: #ffc107; }}
                .completed {{ border-left-color: #28a745; }}
            </style>
        </head>
        <body>
            <h2>Daily Digest - {today.strftime("%B %d, %Y")}</h2>
            <p>Hello {user.full_name or user.username},</p>
            
            {generate_task_section_html('Overdue Tasks', overdue, 'overdue')}
            {generate_task_section_html('Due Today', due_today, 'due-today')}
            {generate_task_section_html('Due Tomorrow', due_tomorrow, 'due-tomorrow')}
            {generate_task_section_html('Recently Completed', recently_completed, 'completed')}
            
            <h3>Quick Stats</h3>
            <ul>
                <li>Tasks due today: {len(due_today)}</li>
                <li>Tasks due tomorrow: {len(due_tomorrow)}</li>
                <li>Overdue tasks: {len(overdue)}</li>
                <li>Completed this week: {len(recently_completed)}</li>
            </ul>
            
            <p>Have a productive day!</p>
            
            <p>Best regards,<br>
            Construction Scheduler Team</p>
        </body>
        </html>
        """
        
        # Send digest
        send_result = send_email(user.email, subject, html_content)
        
        return {
            'status': 'success' if send_result else 'failed',
            'user_id': user_id,
            'user_email': user.email,
            'tasks_due_today': len(due_today),
            'overdue_tasks': len(overdue),
            'message': 'Daily digest sent successfully' if send_result else 'Failed to send digest'
        }
        
    except Exception as e:
        raise Exception(f'Daily digest failed: {str(e)}')


@celery.task(bind=True, name='tasks.notifications.send_bulk_notifications')
def send_bulk_notifications(self, notification_data):
    """Send bulk notifications to multiple users."""
    try:
        results = []
        
        for notification in notification_data:
            try:
                send_result = send_email(
                    notification['email'],
                    notification['subject'],
                    notification['content']
                )
                
                results.append({
                    'email': notification['email'],
                    'status': 'sent' if send_result else 'failed'
                })
                
            except Exception as e:
                results.append({
                    'email': notification['email'],
                    'status': 'failed',
                    'error': str(e)
                })
        
        sent_count = len([r for r in results if r['status'] == 'sent'])
        
        return {
            'status': 'success',
            'total_notifications': len(notification_data),
            'sent_count': sent_count,
            'failed_count': len(notification_data) - sent_count,
            'results': results,
            'message': f'Bulk notifications completed. {sent_count}/{len(notification_data)} sent successfully'
        }
        
    except Exception as e:
        raise Exception(f'Bulk notifications failed: {str(e)}')


# Helper functions
def send_email(to_email, subject, html_content):
    """Send HTML email using configured SMTP settings."""
    try:
        smtp_server = os.environ.get('SMTP_SERVER', 'localhost')
        smtp_port = int(os.environ.get('SMTP_PORT', '587'))
        smtp_username = os.environ.get('SMTP_USERNAME', '')
        smtp_password = os.environ.get('SMTP_PASSWORD', '')
        from_email = os.environ.get('FROM_EMAIL', 'noreply@constructionscheduler.com')
        
        # Create message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = from_email
        msg['To'] = to_email
        
        # Create HTML part
        html_part = MIMEText(html_content, 'html')
        msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            if smtp_username and smtp_password:
                server.starttls()
                server.login(smtp_username, smtp_password)
            
            server.send_message(msg)
            return True
            
    except Exception as e:
        print(f"Email sending failed: {e}")
        return False


def generate_status_alerts_html(overdue_tasks, budget_utilization, completion_percentage):
    """Generate HTML for status alerts."""
    alerts = []
    
    if overdue_tasks > 0:
        alerts.append(f'⚠️ {overdue_tasks} tasks are overdue')
    
    if budget_utilization > 100:
        alerts.append(f'💰 Budget exceeded by {budget_utilization - 100:.1f}%')
    elif budget_utilization > 90:
        alerts.append(f'💰 Budget utilization at {budget_utilization:.1f}%')
    
    if completion_percentage < 25:
        alerts.append('📊 Project completion rate is low')
    
    if not alerts:
        return '<div style="color: #28a745; margin: 10px 0;"><strong>✅ No critical alerts</strong></div>'
    
    alert_html = '<h3>Alerts</h3><div style="background: #fff3cd; border: 1px solid #ffc107; padding: 10px; margin: 10px 0;">'
    for alert in alerts:
        alert_html += f'<div style="margin: 5px 0;">{alert}</div>'
    alert_html += '</div>'
    
    return alert_html


def generate_task_section_html(title, tasks, css_class):
    """Generate HTML section for a list of tasks."""
    if not tasks:
        return ''
    
    html = f'<h3>{title} ({len(tasks)})</h3><div class="task-list">'
    
    for task in tasks:
        project = Project.query.get(task.project_id)
        html += f'''
        <div class="task-item {css_class}">
            <strong>{task.name}</strong><br>
            <small>Project: {project.name if project else 'Unknown'} | 
            Due: {task.end_date.strftime('%m/%d/%Y') if task.end_date else 'No date'} | 
            Progress: {task.progress}%</small>
            {f'<br><em>{task.description[:100]}...</em>' if task.description else ''}
        </div>
        '''
    
    html += '</div>'
    return html