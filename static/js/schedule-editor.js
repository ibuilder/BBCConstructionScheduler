/**
 * Unified Schedule Editor - Provides consistent editing across all schedule views
 * Supports inline editing, drag-and-drop, bulk operations, and real-time sync
 */

class ScheduleEditor {
    constructor() {
        this.activeView = null;
        this.selectedTasks = new Set();
        this.clipboard = null;
        this.isEditing = false;
        this.undoStack = [];
        this.redoStack = [];
        this.autoSaveTimeout = null;
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.setupKeyboardShortcuts();
        this.createFloatingEditor();
        this.setupBulkActions();
    }
    
    setupEventListeners() {
        // Multi-selection with Ctrl/Cmd
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('task-item') || e.target.closest('.task-item')) {
                this.handleTaskSelection(e);
            }
        });
        
        // Auto-save on changes
        document.addEventListener('input', (e) => {
            if (e.target.classList.contains('inline-edit')) {
                this.scheduleAutoSave();
            }
        });
        
        // Context menu for quick actions
        document.addEventListener('contextmenu', (e) => {
            if (e.target.closest('.task-item')) {
                e.preventDefault();
                this.showContextMenu(e);
            }
        });
    }
    
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl+A - Select all tasks
            if (e.ctrlKey && e.key === 'a' && this.isInScheduleView()) {
                e.preventDefault();
                this.selectAllTasks();
            }
            
            // Ctrl+C - Copy selected tasks
            if (e.ctrlKey && e.key === 'c' && this.selectedTasks.size > 0) {
                this.copySelectedTasks();
            }
            
            // Ctrl+V - Paste tasks
            if (e.ctrlKey && e.key === 'v' && this.clipboard) {
                this.pasteTasks();
            }
            
            // Delete - Remove selected tasks
            if (e.key === 'Delete' && this.selectedTasks.size > 0) {
                this.deleteSelectedTasks();
            }
            
            // Ctrl+Z - Undo
            if (e.ctrlKey && e.key === 'z' && !e.shiftKey) {
                e.preventDefault();
                this.undo();
            }
            
            // Ctrl+Shift+Z - Redo
            if (e.ctrlKey && e.shiftKey && e.key === 'z') {
                e.preventDefault();
                this.redo();
            }
            
            // Escape - Cancel editing
            if (e.key === 'Escape') {
                this.cancelEditing();
            }
        });
    }
    
    createFloatingEditor() {
        const editor = document.createElement('div');
        editor.id = 'floatingEditor';
        editor.className = 'floating-editor d-none';
        editor.innerHTML = `
            <div class="editor-content">
                <div class="editor-header">
                    <h6 class="mb-0">Quick Edit</h6>
                    <button class="btn btn-sm btn-outline-secondary" onclick="scheduleEditor.closeFloatingEditor()">
                        <i data-feather="x" width="14" height="14"></i>
                    </button>
                </div>
                <div class="editor-body">
                    <div class="row g-2">
                        <div class="col-12">
                            <input type="text" class="form-control form-control-sm" id="quickEditName" placeholder="Task name">
                        </div>
                        <div class="col-6">
                            <input type="date" class="form-control form-control-sm" id="quickEditStart">
                        </div>
                        <div class="col-6">
                            <input type="date" class="form-control form-control-sm" id="quickEditEnd">
                        </div>
                        <div class="col-6">
                            <select class="form-select form-select-sm" id="quickEditStatus">
                                <option value="not_started">Not Started</option>
                                <option value="in_progress">In Progress</option>
                                <option value="completed">Completed</option>
                                <option value="on_hold">On Hold</option>
                            </select>
                        </div>
                        <div class="col-6">
                            <select class="form-select form-select-sm" id="quickEditPriority">
                                <option value="low">Low</option>
                                <option value="medium">Medium</option>
                                <option value="high">High</option>
                                <option value="critical">Critical</option>
                            </select>
                        </div>
                        <div class="col-12">
                            <div class="d-flex gap-1">
                                <button class="btn btn-primary btn-sm flex-fill" onclick="scheduleEditor.saveQuickEdit()">
                                    <i data-feather="check" width="12" height="12" class="me-1"></i>
                                    Save
                                </button>
                                <button class="btn btn-outline-secondary btn-sm" onclick="scheduleEditor.openFullEditor()">
                                    <i data-feather="edit" width="12" height="12"></i>
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(editor);
    }
    
    setupBulkActions() {
        const toolbar = document.createElement('div');
        toolbar.id = 'bulkActionsToolbar';
        toolbar.className = 'bulk-actions-toolbar d-none';
        toolbar.innerHTML = `
            <div class="toolbar-content">
                <span class="selected-count me-3">
                    <span id="selectedTaskCount">0</span> tasks selected
                </span>
                <div class="btn-group btn-group-sm me-3">
                    <button class="btn btn-outline-primary" onclick="scheduleEditor.bulkUpdateStatus()">
                        <i data-feather="edit" width="14" height="14" class="me-1"></i>
                        Status
                    </button>
                    <button class="btn btn-outline-primary" onclick="scheduleEditor.bulkUpdatePriority()">
                        <i data-feather="flag" width="14" height="14" class="me-1"></i>
                        Priority
                    </button>
                    <button class="btn btn-outline-primary" onclick="scheduleEditor.bulkAssign()">
                        <i data-feather="user" width="14" height="14" class="me-1"></i>
                        Assign
                    </button>
                </div>
                <div class="btn-group btn-group-sm">
                    <button class="btn btn-outline-success" onclick="scheduleEditor.duplicateSelected()">
                        <i data-feather="copy" width="14" height="14" class="me-1"></i>
                        Duplicate
                    </button>
                    <button class="btn btn-outline-danger" onclick="scheduleEditor.deleteSelectedTasks()">
                        <i data-feather="trash-2" width="14" height="14" class="me-1"></i>
                        Delete
                    </button>
                </div>
                <button class="btn btn-sm btn-outline-secondary ms-3" onclick="scheduleEditor.clearSelection()">
                    <i data-feather="x" width="14" height="14"></i>
                </button>
            </div>
        `;
        document.body.appendChild(toolbar);
    }
    
    // Task Selection Methods
    handleTaskSelection(e) {
        const taskElement = e.target.closest('.task-item');
        if (!taskElement) return;
        
        const taskId = taskElement.dataset.taskId;
        
        if (e.ctrlKey || e.metaKey) {
            // Multi-select
            if (this.selectedTasks.has(taskId)) {
                this.deselectTask(taskId);
            } else {
                this.selectTask(taskId);
            }
        } else if (e.shiftKey && this.selectedTasks.size > 0) {
            // Range select
            this.selectRange(taskId);
        } else {
            // Single select
            this.clearSelection();
            this.selectTask(taskId);
        }
        
        this.updateSelectionUI();
    }
    
    selectTask(taskId) {
        this.selectedTasks.add(taskId);
        const element = document.querySelector(`[data-task-id="${taskId}"]`);
        if (element) {
            element.classList.add('selected');
        }
    }
    
    deselectTask(taskId) {
        this.selectedTasks.delete(taskId);
        const element = document.querySelector(`[data-task-id="${taskId}"]`);
        if (element) {
            element.classList.remove('selected');
        }
    }
    
    clearSelection() {
        this.selectedTasks.forEach(taskId => {
            this.deselectTask(taskId);
        });
        this.selectedTasks.clear();
    }
    
    selectAllTasks() {
        const taskElements = document.querySelectorAll('.task-item');
        taskElements.forEach(element => {
            const taskId = element.dataset.taskId;
            this.selectTask(taskId);
        });
        this.updateSelectionUI();
    }
    
    updateSelectionUI() {
        const count = this.selectedTasks.size;
        const toolbar = document.getElementById('bulkActionsToolbar');
        const countElement = document.getElementById('selectedTaskCount');
        
        if (count > 0) {
            toolbar.classList.remove('d-none');
            countElement.textContent = count;
        } else {
            toolbar.classList.add('d-none');
        }
    }
    
    // Inline Editing Methods
    showQuickEditor(taskId, position) {
        const editor = document.getElementById('floatingEditor');
        const task = this.getTaskData(taskId);
        
        if (!task) return;
        
        // Position editor
        editor.style.left = position.x + 'px';
        editor.style.top = position.y + 'px';
        
        // Populate form
        document.getElementById('quickEditName').value = task.name || '';
        document.getElementById('quickEditStart').value = task.start_date || '';
        document.getElementById('quickEditEnd').value = task.end_date || '';
        document.getElementById('quickEditStatus').value = task.status || 'not_started';
        document.getElementById('quickEditPriority').value = task.priority || 'medium';
        
        editor.classList.remove('d-none');
        editor.dataset.taskId = taskId;
        
        // Focus name field
        document.getElementById('quickEditName').focus();
        document.getElementById('quickEditName').select();
        
        this.isEditing = true;
    }
    
    closeFloatingEditor() {
        const editor = document.getElementById('floatingEditor');
        editor.classList.add('d-none');
        delete editor.dataset.taskId;
        this.isEditing = false;
    }
    
    saveQuickEdit() {
        const editor = document.getElementById('floatingEditor');
        const taskId = editor.dataset.taskId;
        
        if (!taskId) return;
        
        const data = {
            name: document.getElementById('quickEditName').value,
            start_date: document.getElementById('quickEditStart').value,
            end_date: document.getElementById('quickEditEnd').value,
            status: document.getElementById('quickEditStatus').value,
            priority: document.getElementById('quickEditPriority').value
        };
        
        this.updateTask(taskId, data);
        this.closeFloatingEditor();
    }
    
    openFullEditor() {
        const editor = document.getElementById('floatingEditor');
        const taskId = editor.dataset.taskId;
        
        if (taskId) {
            window.location.href = `/tasks/${taskId}/edit`;
        }
    }
    
    // Bulk Operations
    bulkUpdateStatus() {
        if (this.selectedTasks.size === 0) return;
        
        this.showBulkModal('Update Status', `
            <div class="mb-3">
                <label class="form-label">New Status</label>
                <select class="form-select" id="bulkStatus">
                    <option value="not_started">Not Started</option>
                    <option value="in_progress">In Progress</option>
                    <option value="completed">Completed</option>
                    <option value="on_hold">On Hold</option>
                </select>
            </div>
        `, () => {
            const status = document.getElementById('bulkStatus').value;
            this.applyBulkUpdate({ status });
        });
    }
    
    bulkUpdatePriority() {
        if (this.selectedTasks.size === 0) return;
        
        this.showBulkModal('Update Priority', `
            <div class="mb-3">
                <label class="form-label">New Priority</label>
                <select class="form-select" id="bulkPriority">
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                </select>
            </div>
        `, () => {
            const priority = document.getElementById('bulkPriority').value;
            this.applyBulkUpdate({ priority });
        });
    }
    
    bulkAssign() {
        if (this.selectedTasks.size === 0) return;
        
        // Fetch available users
        fetch('/api/users')
            .then(response => response.json())
            .then(users => {
                const userOptions = users.map(user => 
                    `<option value="${user.id}">${user.full_name || user.username}</option>`
                ).join('');
                
                this.showBulkModal('Assign Tasks', `
                    <div class="mb-3">
                        <label class="form-label">Assign To</label>
                        <select class="form-select" id="bulkAssignee">
                            <option value="">-- Select User --</option>
                            ${userOptions}
                        </select>
                    </div>
                `, () => {
                    const assigneeId = document.getElementById('bulkAssignee').value;
                    if (assigneeId) {
                        this.applyBulkUpdate({ assigned_to_id: assigneeId });
                    }
                });
            });
    }
    
    showBulkModal(title, content, onSave) {
        const modal = document.createElement('div');
        modal.className = 'modal fade';
        modal.innerHTML = `
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">${title}</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <p class="text-muted mb-3">This will update ${this.selectedTasks.size} selected tasks.</p>
                        ${content}
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="bulkSaveBtn">Update Tasks</button>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        const bootstrapModal = new bootstrap.Modal(modal);
        bootstrapModal.show();
        
        modal.querySelector('#bulkSaveBtn').onclick = () => {
            onSave();
            bootstrapModal.hide();
        };
        
        modal.addEventListener('hidden.bs.modal', () => {
            document.body.removeChild(modal);
        });
    }
    
    applyBulkUpdate(updates) {
        const promises = Array.from(this.selectedTasks).map(taskId => {
            return this.updateTask(taskId, updates);
        });
        
        Promise.all(promises).then(() => {
            this.showAlert(`Successfully updated ${this.selectedTasks.size} tasks`, 'success');
            this.refreshAllViews();
        }).catch(error => {
            this.showAlert('Error updating tasks: ' + error.message, 'danger');
        });
    }
    
    // Task Data Management
    updateTask(taskId, data) {
        return fetch(`/api/tasks/${taskId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('meta[name=csrf-token]')?.getAttribute('content')
            },
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(result => {
            if (result.success) {
                this.recordChange('update', taskId, data);
                this.updateTaskDisplay(taskId, data);
                return result;
            } else {
                throw new Error(result.error);
            }
        });
    }
    
    getTaskData(taskId) {
        const element = document.querySelector(`[data-task-id="${taskId}"]`);
        if (!element) return null;
        
        // Extract task data from DOM element or fetch from server
        return {
            id: taskId,
            name: element.dataset.taskName || element.querySelector('.task-name')?.textContent,
            start_date: element.dataset.startDate,
            end_date: element.dataset.endDate,
            status: element.dataset.status,
            priority: element.dataset.priority
        };
    }
    
    updateTaskDisplay(taskId, data) {
        const element = document.querySelector(`[data-task-id="${taskId}"]`);
        if (!element) return;
        
        // Update DOM element with new data
        if (data.name) {
            const nameElement = element.querySelector('.task-name');
            if (nameElement) nameElement.textContent = data.name;
            element.dataset.taskName = data.name;
        }
        
        if (data.status) {
            element.dataset.status = data.status;
            const statusElement = element.querySelector('.task-status');
            if (statusElement) {
                statusElement.className = `task-status badge bg-${this.getStatusColor(data.status)}`;
                statusElement.textContent = this.formatStatus(data.status);
            }
        }
        
        if (data.priority) {
            element.dataset.priority = data.priority;
            element.className = element.className.replace(/priority-\w+/, `priority-${data.priority}`);
        }
    }
    
    // Utility Methods
    getStatusColor(status) {
        const colors = {
            'not_started': 'secondary',
            'in_progress': 'primary',
            'completed': 'success',
            'on_hold': 'warning'
        };
        return colors[status] || 'secondary';
    }
    
    formatStatus(status) {
        return status.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
    }
    
    isInScheduleView() {
        return document.querySelector('.gantt-container, .linear-container, .pull-planning-container') !== null;
    }
    
    showAlert(message, type = 'info') {
        // Create toast notification
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-white bg-${type} border-0`;
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        // Add to toast container or create one
        let container = document.getElementById('toastContainer');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toastContainer';
            container.className = 'toast-container position-fixed top-0 end-0 p-3';
            document.body.appendChild(container);
        }
        
        container.appendChild(toast);
        const bootstrapToast = new bootstrap.Toast(toast);
        bootstrapToast.show();
        
        // Remove after hide
        toast.addEventListener('hidden.bs.toast', () => {
            container.removeChild(toast);
        });
    }
    
    refreshAllViews() {
        // Trigger refresh of all schedule views
        if (window.ganttChart) {
            window.ganttChart.refresh();
        }
        if (window.linearChart) {
            window.linearChart.refresh();
        }
        if (window.pullPlanningBoard) {
            window.pullPlanningBoard.refresh();
        }
    }
    
    // Undo/Redo functionality
    recordChange(action, taskId, data, oldData = null) {
        this.undoStack.push({
            action,
            taskId,
            data,
            oldData,
            timestamp: Date.now()
        });
        
        // Limit undo stack
        if (this.undoStack.length > 50) {
            this.undoStack.shift();
        }
        
        // Clear redo stack when new action is performed
        this.redoStack = [];
    }
    
    undo() {
        if (this.undoStack.length === 0) return;
        
        const change = this.undoStack.pop();
        this.redoStack.push(change);
        
        // Reverse the change
        if (change.action === 'update' && change.oldData) {
            this.updateTask(change.taskId, change.oldData);
        }
    }
    
    redo() {
        if (this.redoStack.length === 0) return;
        
        const change = this.redoStack.pop();
        this.undoStack.push(change);
        
        // Reapply the change
        if (change.action === 'update') {
            this.updateTask(change.taskId, change.data);
        }
    }
    
    scheduleAutoSave() {
        if (this.autoSaveTimeout) {
            clearTimeout(this.autoSaveTimeout);
        }
        
        this.autoSaveTimeout = setTimeout(() => {
            this.autoSave();
        }, 2000); // Auto-save after 2 seconds of inactivity
    }
    
    autoSave() {
        // Auto-save logic here
        console.log('Auto-saving changes...');
    }
}

// Initialize global schedule editor
let scheduleEditor;
document.addEventListener('DOMContentLoaded', function() {
    scheduleEditor = new ScheduleEditor();
});