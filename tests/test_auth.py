import pytest
from flask import url_for

from conftest import login_user


class TestAuthentication:
    """Test authentication functionality."""
    
    def test_login_page_loads(self, client):
        """Test login page loads correctly."""
        response = client.get('/auth/login')
        assert response.status_code == 200
        assert b'Login' in response.data
        
    def test_valid_login(self, client, test_users):
        """Test login with valid credentials."""
        response = client.post('/auth/login', data={
            'username': 'testadmin',
            'password': 'testpass123'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'Welcome' in response.data
        
    def test_invalid_login_wrong_password(self, client, test_users):
        """Test login with invalid password."""
        response = client.post('/auth/login', data={
            'username': 'testadmin',
            'password': 'wrongpassword'
        })
        
        assert response.status_code == 200
        assert b'Invalid username or password' in response.data
        
    def test_invalid_login_wrong_username(self, client, test_users):
        """Test login with invalid username."""
        response = client.post('/auth/login', data={
            'username': 'nonexistent',
            'password': 'testpass123'
        })
        
        assert response.status_code == 200
        assert b'Invalid username or password' in response.data
        
    def test_logout(self, client, test_users):
        """Test user logout functionality."""
        # Login first
        login_user(client, 'testadmin', 'testpass123')
        
        # Then logout
        response = client.get('/auth/logout', follow_redirects=True)
        assert response.status_code == 200
        
        # Try to access protected page - should redirect to login
        response = client.get('/dashboard')
        assert response.status_code == 302  # Redirect to login
        
    def test_login_required_decorator(self, client):
        """Test that protected routes require login."""
        protected_routes = [
            '/dashboard',
            '/projects',
            '/projects/new'
        ]
        
        for route in protected_routes:
            response = client.get(route)
            assert response.status_code == 302  # Redirect to login
            
    def test_role_based_access_admin(self, client, test_users):
        """Test admin user can access admin functions."""
        login_user(client, 'testadmin', 'testpass123')
        
        response = client.get('/projects/new')
        # Admin should have access (or appropriate response)
        assert response.status_code in [200, 302]
        
    def test_role_based_access_viewer_restricted(self, client, test_users, test_project):
        """Test viewer role has restricted access."""
        login_user(client, 'testviewer', 'testpass123')
        
        # Viewer should be able to view projects list
        response = client.get('/projects')
        assert response.status_code == 200
        
        # But not create new projects
        response = client.get('/projects/new')
        # Should either redirect or show access denied
        assert response.status_code in [302, 403]
        
    def test_company_isolation(self, client, test_users, app):
        """Test that users can only see their company's data."""
        from models import Company, User
        from app import db
        
        # Create a second company and user
        company2 = Company()
        company2.name = 'Other Company'
        company2.code = 'OTHER'
        company2.is_active = True
        db.session.add(company2)
        db.session.commit()
        
        other_user = User()
        other_user.username = 'otheruser'
        other_user.email = 'other@other.com'
        other_user.role = 'admin'
        other_user.company_id = company2.id
        other_user.is_active = True
        other_user.set_password('testpass123')
        db.session.add(other_user)
        db.session.commit()
        
        # Login as first company user
        login_user(client, 'testadmin', 'testpass123')
        response = client.get('/dashboard')
        assert response.status_code == 200
        
        # Verify they can only see their company's projects
        assert b'Test Construction Co' in response.data
        assert b'Other Company' not in response.data
        
    def test_inactive_user_cannot_login(self, client, test_users, app):
        """Test that inactive users cannot login."""
        from app import db
        
        # Deactivate the user
        user = test_users['admin']
        user.is_active = False
        db.session.commit()
        
        response = client.post('/auth/login', data={
            'username': 'testadmin',
            'password': 'testpass123'
        })
        
        assert response.status_code == 200
        assert b'Invalid username or password' in response.data
        
    def test_session_persistence(self, client, test_users):
        """Test that user sessions persist across requests."""
        # Login
        login_user(client, 'testadmin', 'testpass123')
        
        # Make multiple requests to verify session persistence
        response1 = client.get('/dashboard')
        response2 = client.get('/projects')
        
        assert response1.status_code == 200
        assert response2.status_code == 200


class TestAuthorizationRoles:
    """Test role-based authorization."""
    
    def test_admin_full_access(self, client, test_users, test_project):
        """Test admin has full system access."""
        login_user(client, 'testadmin', 'testpass123')
        
        # Should be able to create projects
        response = client.get('/projects/new')
        assert response.status_code == 200
        
        # Should be able to create tasks
        response = client.get(f'/projects/{test_project.id}/tasks/new')
        assert response.status_code == 200
        
    def test_manager_project_access(self, client, test_users, test_project):
        """Test manager has project management access."""
        login_user(client, 'testmanager', 'testpass123')
        
        # Should be able to create projects
        response = client.get('/projects/new')
        assert response.status_code == 200
        
        # Should be able to create resources
        response = client.get(f'/projects/{test_project.id}/resources/new')
        assert response.status_code == 200
        
    def test_scheduler_limited_access(self, client, test_users, test_project):
        """Test scheduler has scheduling access only."""
        login_user(client, 'testscheduler', 'testpass123')
        
        # Should NOT be able to create projects
        response = client.get('/projects/new')
        assert response.status_code in [302, 403]
        
        # Should be able to create tasks
        response = client.get(f'/projects/{test_project.id}/tasks/new')
        assert response.status_code == 200
        
    def test_viewer_read_only_access(self, client, test_users, test_project):
        """Test viewer has read-only access."""
        login_user(client, 'testviewer', 'testpass123')
        
        # Should be able to view projects
        response = client.get('/projects')
        assert response.status_code == 200
        
        # Should NOT be able to create anything
        create_routes = [
            '/projects/new',
            f'/projects/{test_project.id}/tasks/new',
            f'/projects/{test_project.id}/resources/new'
        ]
        
        for route in create_routes:
            response = client.get(route)
            assert response.status_code in [302, 403]