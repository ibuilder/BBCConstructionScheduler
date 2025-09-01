"""
Enhanced user management system for production deployment.
"""

import secrets
import string
from datetime import datetime, timedelta
from urllib.parse import urljoin

from flask import current_app, url_for, request
from flask_login import current_user
from werkzeug.security import generate_password_hash

from app import db
from models import User, Company
from security import log_security_event


class UserInvitationManager:
    """Manage user invitations and registration process."""
    
    @staticmethod
    def generate_invitation_token():
        """Generate a secure invitation token."""
        alphabet = string.ascii_letters + string.digits
        return ''.join(secrets.choice(alphabet) for _ in range(32))
    
    @staticmethod
    def create_invitation(email, role, company_id, invited_by_user_id, expires_hours=72):
        """
        Create a user invitation.
        
        Args:
            email: Email address to invite
            role: Role to assign to the user
            company_id: Company ID
            invited_by_user_id: ID of user creating the invitation
            expires_hours: Hours until invitation expires
        
        Returns:
            UserInvitation object or None if failed
        """
        from models import UserInvitation
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return None
        
        # Check if there's already a pending invitation
        existing_invitation = UserInvitation.query.filter_by(
            email=email,
            company_id=company_id,
            is_used=False
        ).first()
        
        if existing_invitation:
            # Update existing invitation
            existing_invitation.token = UserInvitationManager.generate_invitation_token()
            existing_invitation.expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
            existing_invitation.invited_by_id = invited_by_user_id
            existing_invitation.role = role
            db.session.commit()
            return existing_invitation
        
        # Create new invitation
        invitation = UserInvitation()
        invitation.email = email
        invitation.role = role
        invitation.company_id = company_id
        invitation.token = UserInvitationManager.generate_invitation_token()
        invitation.invited_by_id = invited_by_user_id
        invitation.expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
        invitation.is_used = False
        
        db.session.add(invitation)
        db.session.commit()
        
        log_security_event('USER_INVITATION_CREATED', 
                         f'Invitation created for {email} with role {role}',
                         user_id=invited_by_user_id)
        
        return invitation
    
    @staticmethod
    def get_invitation_by_token(token):
        """Get invitation by token if valid and not expired."""
        from models import UserInvitation
        
        invitation = UserInvitation.query.filter_by(
            token=token,
            is_used=False
        ).first()
        
        if not invitation:
            return None
        
        if invitation.expires_at < datetime.utcnow():
            return None
        
        return invitation
    
    @staticmethod
    def accept_invitation(token, user_data):
        """
        Accept an invitation and create user account.
        
        Args:
            token: Invitation token
            user_data: Dictionary with user data (username, password, first_name, last_name)
        
        Returns:
            User object or None if failed
        """
        from models import UserInvitation
        
        invitation = UserInvitationManager.get_invitation_by_token(token)
        if not invitation:
            return None
        
        # Create user account
        user = User()
        user.username = user_data['username']
        user.email = invitation.email
        user.first_name = user_data.get('first_name', '')
        user.last_name = user_data.get('last_name', '')
        user.role = invitation.role
        user.company_id = invitation.company_id
        user.activate()
        user.set_password(user_data['password'])
        
        db.session.add(user)
        
        # Mark invitation as used
        invitation.is_used = True
        invitation.used_at = datetime.utcnow()
        
        db.session.commit()
        
        log_security_event('USER_REGISTRATION_COMPLETED', 
                         f'User {user.username} registered via invitation',
                         user_id=user.id)
        
        return user
    
    @staticmethod
    def get_invitation_url(token):
        """Generate invitation URL."""
        return urljoin(request.url_root, url_for('accept_invitation', token=token))


class UserProfileManager:
    """Manage user profiles and account settings."""
    
    @staticmethod
    def update_profile(user_id, profile_data):
        """
        Update user profile information.
        
        Args:
            user_id: User ID to update
            profile_data: Dictionary with profile data
        
        Returns:
            Updated User object or None if failed
        """
        user = User.query.get(user_id)
        if not user:
            return None
        
        # Update allowed fields
        allowed_fields = ['first_name', 'last_name', 'email']
        updated_fields = []
        
        for field in allowed_fields:
            if field in profile_data and profile_data[field] != getattr(user, field):
                setattr(user, field, profile_data[field])
                updated_fields.append(field)
        
        if updated_fields:
            user.updated_at = datetime.utcnow()
            db.session.commit()
            
            log_security_event('USER_PROFILE_UPDATED', 
                             f'Fields updated: {", ".join(updated_fields)}',
                             user_id=user_id)
        
        return user
    
    @staticmethod
    def change_password(user_id, current_password, new_password):
        """
        Change user password with verification.
        
        Args:
            user_id: User ID
            current_password: Current password for verification
            new_password: New password
        
        Returns:
            True if successful, False otherwise
        """
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Verify current password
        if not user.check_password(current_password):
            log_security_event('PASSWORD_CHANGE_FAILED', 
                             'Current password verification failed',
                             user_id=user_id)
            return False
        
        # Update password
        user.set_password(new_password)
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_security_event('PASSWORD_CHANGED', 
                         'Password successfully changed',
                         user_id=user_id)
        
        return True
    
    @staticmethod
    def reset_password(email):
        """
        Initiate password reset process.
        
        Args:
            email: User email address
        
        Returns:
            Reset token if user found, None otherwise
        """
        user = User.query.filter_by(email=email).first()
        if not user:
            # Don't reveal if email exists or not
            return None
        
        # Generate reset token
        token = UserInvitationManager.generate_invitation_token()
        
        # Store reset token (in production, use a separate table)
        user.password_reset_token = token
        user.password_reset_expires = datetime.utcnow() + timedelta(hours=1)
        db.session.commit()
        
        log_security_event('PASSWORD_RESET_REQUESTED', 
                         f'Password reset requested for {email}',
                         user_id=user.id)
        
        return token


class CompanyUserManager:
    """Manage users within a company."""
    
    @staticmethod
    def get_company_users(company_id, include_inactive=False):
        """Get all users for a company."""
        query = User.query.filter_by(company_id=company_id)
        
        if not include_inactive:
            query = query.filter_by(is_active=True)
        
        return query.order_by(User.role, User.last_name, User.first_name).all()
    
    @staticmethod
    def deactivate_user(user_id, deactivated_by_user_id):
        """
        Deactivate a user account.
        
        Args:
            user_id: User ID to deactivate
            deactivated_by_user_id: ID of user performing the action
        
        Returns:
            True if successful, False otherwise
        """
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Check permissions
        deactivating_user = User.query.get(deactivated_by_user_id)
        if not deactivating_user:
            return False
        
        # Only admins can deactivate users, and users from same company
        if (deactivating_user.role != 'admin' or 
            deactivating_user.company_id != user.company_id):
            log_security_event('UNAUTHORIZED_USER_DEACTIVATION', 
                             f'User {deactivated_by_user_id} attempted to deactivate user {user_id}',
                             user_id=deactivated_by_user_id)
            return False
        
        # Cannot deactivate yourself
        if user_id == deactivated_by_user_id:
            return False
        
        user.deactivate()
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_security_event('USER_DEACTIVATED', 
                         f'User {user.username} deactivated by {deactivating_user.username}',
                         user_id=deactivated_by_user_id)
        
        return True
    
    @staticmethod
    def reactivate_user(user_id, reactivated_by_user_id):
        """
        Reactivate a user account.
        
        Args:
            user_id: User ID to reactivate
            reactivated_by_user_id: ID of user performing the action
        
        Returns:
            True if successful, False otherwise
        """
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Check permissions
        reactivating_user = User.query.get(reactivated_by_user_id)
        if not reactivating_user:
            return False
        
        # Only admins can reactivate users, and users from same company
        if (reactivating_user.role != 'admin' or 
            reactivating_user.company_id != user.company_id):
            return False
        
        user.activate()
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_security_event('USER_REACTIVATED', 
                         f'User {user.username} reactivated by {reactivating_user.username}',
                         user_id=reactivated_by_user_id)
        
        return True
    
    @staticmethod
    def change_user_role(user_id, new_role, changed_by_user_id):
        """
        Change a user's role.
        
        Args:
            user_id: User ID to update
            new_role: New role to assign
            changed_by_user_id: ID of user performing the action
        
        Returns:
            True if successful, False otherwise
        """
        user = User.query.get(user_id)
        if not user:
            return False
        
        # Check permissions
        changing_user = User.query.get(changed_by_user_id)
        if not changing_user:
            return False
        
        # Only admins can change roles, and users from same company
        if (changing_user.role != 'admin' or 
            changing_user.company_id != user.company_id):
            return False
        
        # Cannot change your own role
        if user_id == changed_by_user_id:
            return False
        
        # Validate role
        valid_roles = ['viewer', 'scheduler', 'manager', 'admin']
        if new_role not in valid_roles:
            return False
        
        old_role = user.role
        user.role = new_role
        user.updated_at = datetime.utcnow()
        db.session.commit()
        
        log_security_event('USER_ROLE_CHANGED', 
                         f'User {user.username} role changed from {old_role} to {new_role} by {changing_user.username}',
                         user_id=changed_by_user_id)
        
        return True


class UserActivityTracker:
    """Track user activity and login history."""
    
    @staticmethod
    def record_login(user_id, ip_address, user_agent):
        """Record successful login."""
        from models import UserActivity
        
        activity = UserActivity()
        activity.user_id = user_id
        activity.activity_type = 'login'
        activity.ip_address = ip_address
        activity.user_agent = user_agent[:500]  # Truncate if too long
        activity.timestamp = datetime.utcnow()
        
        db.session.add(activity)
        db.session.commit()
    
    @staticmethod
    def record_logout(user_id):
        """Record logout."""
        from models import UserActivity
        
        activity = UserActivity()
        activity.user_id = user_id
        activity.activity_type = 'logout'
        activity.ip_address = request.remote_addr
        activity.timestamp = datetime.utcnow()
        
        db.session.add(activity)
        db.session.commit()
    
    @staticmethod
    def get_user_activity(user_id, limit=50):
        """Get recent activity for a user."""
        from models import UserActivity
        
        return UserActivity.query.filter_by(user_id=user_id)\
            .order_by(UserActivity.timestamp.desc())\
            .limit(limit).all()
    
    @staticmethod
    def get_login_history(user_id, days=30):
        """Get login history for a user."""
        from models import UserActivity
        
        since = datetime.utcnow() - timedelta(days=days)
        
        return UserActivity.query.filter_by(
            user_id=user_id,
            activity_type='login'
        ).filter(UserActivity.timestamp >= since)\
         .order_by(UserActivity.timestamp.desc()).all()


def require_role(allowed_roles):
    """Decorator to require specific user roles."""
    from functools import wraps
    from flask import abort
    
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            
            if current_user.role not in allowed_roles:
                log_security_event('UNAUTHORIZED_ACCESS_ATTEMPT', 
                                 f'User with role {current_user.role} attempted to access {request.endpoint}',
                                 user_id=current_user.id)
                abort(403)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def require_company_admin(f):
    """Decorator to require company admin role."""
    from functools import wraps
    from flask import abort
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        
        if current_user.role != 'admin':
            log_security_event('UNAUTHORIZED_ADMIN_ACCESS', 
                             f'Non-admin user attempted to access admin function',
                             user_id=current_user.id)
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function