"""
Authentication blueprint for login/logout functionality.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_user, logout_user, current_user, login_required
from datetime import datetime, timedelta

from app import db, login_manager
from models import User
from forms import LoginForm

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter(
            User.username == form.username.data,
            User._is_active == True
        ).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('main.dashboard'))
        flash('Invalid username or password', 'error')
    return render_template('login.html', form=form)

@auth_bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Handle user registration via invitation token."""
    token = request.args.get('token')
    
    if not token:
        # Direct registration for new companies
        return redirect(url_for('auth.company_register'))
    
    # Get invitation details
    from user_management import UserInvitationManager
    from forms import RegistrationForm
    
    invitation = UserInvitationManager.get_invitation_by_token(token)
    if not invitation:
        flash('Invalid or expired invitation link', 'error')
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    form.email.data = invitation.email
    
    if form.validate_on_submit():
        # Validate password confirmation
        if form.password.data != form.confirm_password.data:
            flash('Passwords do not match', 'error')
            return render_template('auth/register.html', form=form, invitation=invitation)
        
        # Accept invitation and create user
        user_data = {
            'username': form.username.data,
            'password': form.password.data,
            'first_name': form.first_name.data,
            'last_name': form.last_name.data
        }
        
        user = UserInvitationManager.accept_invitation(token, user_data)
        if user:
            login_user(user)
            flash('Account created successfully! Welcome to Construction Scheduler.', 'success')
            return redirect(url_for('main.dashboard'))
        else:
            flash('Failed to create account. Please try again.', 'error')
    
    return render_template('auth/register.html', form=form, invitation=invitation)

@auth_bp.route('/company-register', methods=['GET', 'POST'])
def company_register():
    """Handle new company registration."""
    from forms import CompanyRegistrationForm
    from models import Company, User
    
    form = CompanyRegistrationForm()
    
    if form.validate_on_submit():
        # Validate password confirmation
        if form.admin_password.data != form.admin_confirm_password.data:
            flash('Passwords do not match', 'error')
            return render_template('auth/company_register.html', form=form)
        
        # Check if company code is unique
        existing_company = Company.query.filter_by(code=form.company_code.data.upper()).first()
        if existing_company:
            flash('Company code already exists. Please choose a different code.', 'error')
            return render_template('auth/company_register.html', form=form)
        
        # Check if username is unique
        existing_user = User.query.filter_by(username=form.admin_username.data).first()
        if existing_user:
            flash('Username already exists. Please choose a different username.', 'error')
            return render_template('auth/company_register.html', form=form)
        
        # Check if email is unique
        existing_email = User.query.filter_by(email=form.admin_email.data).first()
        if existing_email:
            flash('Email already exists. Please choose a different email.', 'error')
            return render_template('auth/company_register.html', form=form)
        
        try:
            # Create company
            company = Company()
            company.name = form.company_name.data
            company.code = form.company_code.data.upper()
            company.address = form.address.data
            company.phone = form.phone.data
            company.email = form.company_email.data
            company.is_active = True
            
            db.session.add(company)
            db.session.flush()  # Get company ID
            
            # Create admin user
            admin_user = User()
            admin_user.username = form.admin_username.data
            admin_user.email = form.admin_email.data
            admin_user.first_name = form.admin_first_name.data
            admin_user.last_name = form.admin_last_name.data
            admin_user.role = 'admin'
            admin_user.company_id = company.id
            admin_user.is_active = True
            admin_user.set_password(form.admin_password.data)
            
            db.session.add(admin_user)
            db.session.commit()
            
            # Log the user in
            login_user(admin_user)
            
            flash(f'Company "{company.name}" created successfully! Welcome to Construction Scheduler.', 'success')
            return redirect(url_for('main.dashboard'))
            
        except Exception as e:
            db.session.rollback()
            flash('Failed to create company. Please try again.', 'error')
            
    return render_template('auth/company_register.html', form=form)

@auth_bp.route('/invite-user', methods=['GET', 'POST'])
@login_required
def invite_user():
    """Send invitation to new user."""
    if current_user.role not in ['admin', 'manager']:
        flash('Insufficient permissions to invite users', 'error')
        return redirect(url_for('main.dashboard'))
    
    from forms import UserInvitationForm
    from user_management import UserInvitationManager
    from models import UserInvitation
    
    form = UserInvitationForm()
    
    if form.validate_on_submit():
        invitation = UserInvitationManager.create_invitation(
            email=form.email.data,
            role=form.role.data,
            company_id=current_user.company_id,
            invited_by_user_id=current_user.id
        )
        
        if invitation:
            # TODO: Send email with invitation link
            invitation_url = UserInvitationManager.get_invitation_url(invitation.token)
            flash(f'Invitation sent to {form.email.data}. Invitation URL: {invitation_url}', 'success')
        else:
            flash('User with this email already exists or invitation failed', 'error')
    
    # Get pending invitations
    pending_invitations = UserInvitation.query.filter_by(
        company_id=current_user.company_id,
        is_used=False
    ).order_by(UserInvitation.created_at.desc()).all()
    
    return render_template('auth/invite_user.html', form=form, pending_invitations=pending_invitations)

@auth_bp.route('/invitations/<int:invitation_id>/resend', methods=['POST'])
@login_required
def resend_invitation(invitation_id):
    """Resend invitation email."""
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    from models import UserInvitation
    from user_management import UserInvitationManager
    
    invitation = UserInvitation.query.filter_by(
        id=invitation_id,
        company_id=current_user.company_id,
        is_used=False
    ).first()
    
    if not invitation:
        return jsonify({'error': 'Invitation not found'}), 404
    
    # Generate new token and extend expiry
    invitation.token = UserInvitationManager.generate_invitation_token()
    invitation.expires_at = datetime.utcnow() + timedelta(hours=72)
    
    try:
        db.session.commit()
        
        # TODO: Send email with new invitation link
        return jsonify({'success': True, 'message': 'Invitation resent successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to resend invitation'}), 500

@auth_bp.route('/invitations/<int:invitation_id>/cancel', methods=['POST'])
@login_required
def cancel_invitation(invitation_id):
    """Cancel pending invitation."""
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Insufficient permissions'}), 403
    
    from models import UserInvitation
    
    invitation = UserInvitation.query.filter_by(
        id=invitation_id,
        company_id=current_user.company_id,
        is_used=False
    ).first()
    
    if not invitation:
        return jsonify({'error': 'Invitation not found'}), 404
    
    try:
        db.session.delete(invitation)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Invitation cancelled'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to cancel invitation'}), 500