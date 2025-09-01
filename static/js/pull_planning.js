class PullPlanningBoard {
    constructor() {
        this.columns = ['constraints', 'can-do', 'will-do', 'did-do'];
        this.draggedTask = null;
        this.changes = new Map();
        
        this.init();
    }
    
    init() {
        this.setupDragAndDrop();
        this.setupTaskCardInteractions();
        this.updateColumnCounts();
    }
    
    setupDragAndDrop() {
        // Make task cards draggable
        document.querySelectorAll('.task-card').forEach(card => {
            card.addEventListener('dragstart', this.handleDragStart.bind(this));
            card.addEventListener('dragend', this.handleDragEnd.bind(this));
        });
        
        // Setup drop zones
        document.querySelectorAll('.planning-column').forEach(column => {
            column.addEventListener('dragover', this.handleDragOver.bind(this));
            column.addEventListener('drop', this.handleDrop.bind(this));
            column.addEventListener('dragenter', this.handleDragEnter.bind(this));
            column.addEventListener('dragleave', this.handleDragLeave.bind(this));
        });
    }
    
    setupTaskCardInteractions() {
        document.querySelectorAll('.task-card').forEach(card => {
            // Double-click to show details
            card.addEventListener('dblclick', (e) => {
                const taskId = card.getAttribute('data-task-id');
                this.showTaskDetails(taskId);
            });
            
            // Right-click context menu
            card.addEventListener('contextmenu', (e) => {
                e.preventDefault();
                const taskId = card.getAttribute('data-task-id');
                this.showContextMenu(e, taskId);
            });
        });
    }
    
    handleDragStart(e) {
        this.draggedTask = e.target;
        e.target.classList.add('dragging');
        
        // Store original column for undo capability
        const originalColumn = e.target.closest('.planning-column');
        this.draggedTask.setAttribute('data-original-column', originalColumn.getAttribute('data-column'));
        
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/html', e.target.outerHTML);
    }
    
    handleDragEnd(e) {
        e.target.classList.remove('dragging');
        this.draggedTask = null;
        
        // Remove drag-over effects from all columns
        document.querySelectorAll('.planning-column').forEach(col => {
            col.classList.remove('drag-over');
        });
    }
    
    handleDragOver(e) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
    }
    
    handleDragEnter(e) {
        if (e.target.classList.contains('planning-column') || 
            e.target.closest('.planning-column')) {
            const column = e.target.classList.contains('planning-column') ? 
                          e.target : e.target.closest('.planning-column');
            column.classList.add('drag-over');
        }
    }
    
    handleDragLeave(e) {
        if (e.target.classList.contains('planning-column')) {
            // Only remove if not entering a child element
            if (!e.target.contains(e.relatedTarget)) {
                e.target.classList.remove('drag-over');
            }
        }
    }
    
    handleDrop(e) {
        e.preventDefault();
        
        const column = e.target.classList.contains('planning-column') ? 
                      e.target : e.target.closest('.planning-column');
        
        if (!column || !this.draggedTask) return;
        
        const newColumnType = column.getAttribute('data-column');
        const taskId = this.draggedTask.getAttribute('data-task-id');
        const originalColumn = this.draggedTask.getAttribute('data-original-column');
        
        // Don't do anything if dropped in the same column
        if (newColumnType === originalColumn) {
            column.classList.remove('drag-over');
            return;
        }
        
        // Move the task card
        const container = column.querySelector('.task-container');
        container.appendChild(this.draggedTask);
        
        // Track the change
        this.trackChange(taskId, originalColumn, newColumnType);
        
        // Update visual indicators
        this.updateTaskCardAppearance(this.draggedTask, newColumnType);
        this.updateColumnCounts();
        
        column.classList.remove('drag-over');
        
        // Show confirmation
        this.showMoveConfirmation(this.draggedTask, newColumnType);
    }
    
    trackChange(taskId, fromColumn, toColumn) {
        this.changes.set(taskId, {
            from: fromColumn,
            to: toColumn,
            timestamp: new Date()
        });
        
        // Enable save button
        const saveBtn = document.getElementById('saveChanges');
        if (saveBtn) {
            saveBtn.classList.remove('btn-outline-primary');
            saveBtn.classList.add('btn-primary');
            saveBtn.disabled = false;
        }
    }
    
    updateTaskCardAppearance(taskCard, columnType) {
        // Remove all status badges
        taskCard.querySelectorAll('.badge.bg-success, .badge.bg-danger').forEach(badge => {
            badge.remove();
        });
        
        // Add appropriate status indicator
        let statusHtml = '';
        switch (columnType) {
            case 'constraints':
                statusHtml = '<span class="badge bg-danger">Blocked</span>';
                break;
            case 'can-do':
                statusHtml = '<span class="badge bg-warning">Ready</span>';
                break;
            case 'will-do':
                statusHtml = '<span class="badge bg-info">Committed</span>';
                break;
            case 'did-do':
                statusHtml = '<span class="badge bg-success">Complete</span>';
                break;
        }
        
        if (statusHtml) {
            const header = taskCard.querySelector('h6');
            if (header) {
                header.insertAdjacentHTML('afterend', statusHtml);
            }
        }
    }
    
    updateColumnCounts() {
        this.columns.forEach(columnType => {
            const column = document.querySelector(`[data-column="${columnType}"]`);
            const container = column.querySelector('.task-container');
            const count = container.children.length;
            const badge = column.querySelector('.task-count');
            
            if (badge) {
                badge.textContent = count;
            }
        });
    }
    
    showMoveConfirmation(taskCard, newColumn) {
        const taskName = taskCard.querySelector('h6').textContent;
        const columnNames = {
            'constraints': 'Constraints',
            'can-do': 'Can Do',
            'will-do': 'Will Do',
            'did-do': 'Did Do'
        };
        
        // Create temporary notification
        const notification = document.createElement('div');
        notification.className = 'alert alert-success alert-dismissible fade show position-fixed';
        notification.style.cssText = 'top: 20px; right: 20px; z-index: 9999; max-width: 300px;';
        notification.innerHTML = `
            <strong>Task Moved!</strong><br>
            "${taskName}" moved to ${columnNames[newColumn]}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.body.appendChild(notification);
        
        // Auto-remove after 3 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 3000);
    }
    
    showTaskDetails(taskId) {
        // Find task data (this would typically come from a data source)
        const taskCard = document.querySelector(`[data-task-id="${taskId}"]`);
        const taskName = taskCard.querySelector('h6').textContent;
        
        const modal = document.getElementById('taskModal');
        const title = document.getElementById('taskModalTitle');
        const body = document.getElementById('taskModalBody');
        const editBtn = document.getElementById('editTaskBtn');
        
        title.textContent = `Task Details - ${taskName}`;
        
        // This would typically fetch detailed task data from the server
        body.innerHTML = `
            <div class="row g-3">
                <div class="col-12">
                    <h6>Pull Planning Status</h6>
                    <div class="mb-3">
                        <div class="form-check form-switch">
                            <input class="form-check-input" type="checkbox" id="canDoToggle">
                            <label class="form-check-label" for="canDoToggle">Can Do</label>
                        </div>
                        <div class="form-check form-switch">
                            <input class="form-check-input" type="checkbox" id="willDoToggle">
                            <label class="form-check-label" for="willDoToggle">Will Do</label>
                        </div>
                        <div class="form-check form-switch">
                            <input class="form-check-input" type="checkbox" id="didDoToggle">
                            <label class="form-check-label" for="didDoToggle">Did Do</label>
                        </div>
                    </div>
                </div>
                <div class="col-12">
                    <label class="form-label">Constraints</label>
                    <textarea class="form-control" rows="3" placeholder="List any constraints or blockers..."></textarea>
                </div>
            </div>
        `;
        
        editBtn.onclick = () => {
            window.location.href = `/tasks/${taskId}/edit`;
        };
        
        new bootstrap.Modal(modal).show();
    }
    
    showContextMenu(e, taskId) {
        // Remove any existing context menu
        const existingMenu = document.querySelector('.context-menu');
        if (existingMenu) {
            existingMenu.remove();
        }
        
        const menu = document.createElement('div');
        menu.className = 'context-menu';
        menu.style.cssText = `
            position: fixed;
            top: ${e.clientY}px;
            left: ${e.clientX}px;
            background: white;
            border: 1px solid #ccc;
            border-radius: 4px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            z-index: 10000;
            padding: 5px 0;
        `;
        
        const menuItems = [
            { text: 'View Details', action: () => this.showTaskDetails(taskId) },
            { text: 'Edit Task', action: () => window.location.href = `/tasks/${taskId}/edit` },
            { text: 'Mark as Constraint', action: () => this.moveTaskToColumn(taskId, 'constraints') },
            { text: 'Mark as Can Do', action: () => this.moveTaskToColumn(taskId, 'can-do') },
            { text: 'Mark as Will Do', action: () => this.moveTaskToColumn(taskId, 'will-do') },
            { text: 'Mark as Did Do', action: () => this.moveTaskToColumn(taskId, 'did-do') }
        ];
        
        menuItems.forEach(item => {
            const menuItem = document.createElement('div');
            menuItem.className = 'context-menu-item';
            menuItem.style.cssText = 'padding: 8px 16px; cursor: pointer; border-bottom: 1px solid #eee;';
            menuItem.textContent = item.text;
            
            menuItem.addEventListener('click', () => {
                item.action();
                menu.remove();
            });
            
            menuItem.addEventListener('mouseenter', () => {
                menuItem.style.backgroundColor = '#f8f9fa';
            });
            
            menuItem.addEventListener('mouseleave', () => {
                menuItem.style.backgroundColor = 'white';
            });
            
            menu.appendChild(menuItem);
        });
        
        document.body.appendChild(menu);
        
        // Remove menu when clicking elsewhere
        const removeMenu = (e) => {
            if (!menu.contains(e.target)) {
                menu.remove();
                document.removeEventListener('click', removeMenu);
            }
        };
        
        setTimeout(() => {
            document.addEventListener('click', removeMenu);
        }, 100);
    }
    
    moveTaskToColumn(taskId, columnType) {
        const taskCard = document.querySelector(`[data-task-id="${taskId}"]`);
        const targetColumn = document.querySelector(`[data-column="${columnType}"]`);
        const targetContainer = targetColumn.querySelector('.task-container');
        
        if (taskCard && targetContainer) {
            const originalColumn = taskCard.closest('.planning-column').getAttribute('data-column');
            
            targetContainer.appendChild(taskCard);
            this.trackChange(taskId, originalColumn, columnType);
            this.updateTaskCardAppearance(taskCard, columnType);
            this.updateColumnCounts();
            this.showMoveConfirmation(taskCard, columnType);
        }
    }
    
    async saveChanges() {
        if (this.changes.size === 0) {
            alert('No changes to save');
            return;
        }
        
        const saveBtn = document.getElementById('saveChanges');
        const originalText = saveBtn.innerHTML;
        saveBtn.innerHTML = '<i data-feather="loader" class="loading-spinner me-2"></i> Saving...';
        saveBtn.disabled = true;
        
        try {
            const updates = Array.from(this.changes.entries()).map(([taskId, change]) => ({
                task_id: taskId,
                can_do: change.to !== 'constraints',
                will_do: change.to === 'will-do' || change.to === 'did-do',
                did_do: change.to === 'did-do'
            }));
            
            const response = await fetch('/api/pull-planning/bulk-update', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ updates: updates })
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.changes.clear();
                saveBtn.classList.remove('btn-primary');
                saveBtn.classList.add('btn-outline-primary');
                
                // Show success message
                const alert = document.createElement('div');
                alert.className = 'alert alert-success alert-dismissible fade show';
                alert.innerHTML = `
                    <strong>Changes saved successfully!</strong>
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                `;
                
                const container = document.querySelector('.container');
                container.insertBefore(alert, container.firstChild);
                
                setTimeout(() => alert.remove(), 3000);
            } else {
                throw new Error(result.error || 'Failed to save changes');
            }
        } catch (error) {
            console.error('Error saving changes:', error);
            alert('Error saving changes: ' + error.message);
        } finally {
            saveBtn.innerHTML = originalText;
            saveBtn.disabled = false;
            feather.replace();
        }
    }
    
    loadWeeklyPlan() {
        const content = document.getElementById('weeklyPlanContent');
        
        // This would typically fetch data from the server
        content.innerHTML = `
            <div class="row g-4">
                <div class="col-12">
                    <h6>Weekly Work Plan</h6>
                    <p class="text-muted">Plan and commit to work for the upcoming week</p>
                </div>
                
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-header">
                            <h6 class="mb-0">This Week's Commitments</h6>
                        </div>
                        <div class="card-body">
                            <div id="weeklyCommitments">
                                <!-- Will Do tasks for this week -->
                                <p class="text-muted">Loading commitments...</p>
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-header">
                            <h6 class="mb-0">Next Week's Planning</h6>
                        </div>
                        <div class="card-body">
                            <div id="nextWeekPlanning">
                                <!-- Can Do tasks for next week -->
                                <p class="text-muted">Loading next week's plan...</p>
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="col-12">
                    <div class="card">
                        <div class="card-header">
                            <h6 class="mb-0">Constraints and Issues</h6>
                        </div>
                        <div class="card-body">
                            <div id="weeklyConstraints">
                                <!-- Constraint tasks -->
                                <p class="text-muted">Loading constraints...</p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Load actual data
        this.fetchWeeklyPlanData();
    }
    
    async fetchWeeklyPlanData() {
        try {
            // This would be an actual API call
            const response = await fetch('/api/pull-planning/weekly-plan');
            const data = await response.json();
            
            // Update the weekly plan content with real data
            this.updateWeeklyPlanDisplay(data);
        } catch (error) {
            console.error('Error loading weekly plan:', error);
        }
    }
    
    updateWeeklyPlanDisplay(data) {
        // This would update the weekly plan display with actual data
        // For now, showing placeholder implementation
        document.getElementById('weeklyCommitments').innerHTML = '<p class="text-muted">No commitments for this week</p>';
        document.getElementById('nextWeekPlanning').innerHTML = '<p class="text-muted">No tasks planned for next week</p>';
        document.getElementById('weeklyConstraints').innerHTML = '<p class="text-muted">No active constraints</p>';
    }
}
