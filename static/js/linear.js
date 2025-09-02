class LinearSchedule {
    constructor(svgId, tasks) {
        this.svg = document.getElementById(svgId);
        this.tasks = tasks;
        this.timeScale = 'weeks';
        this.locationScale = 'stations';
        this.showGrid = true;
        this.showLabels = true;
        
        this.margins = {
            top: 50,
            right: 50,
            bottom: 80,
            left: 100
        };
        
        this.colors = {
            inProgress: '#0d6efd',
            completed: '#198754',
            notStarted: '#6c757d',
            onHold: '#ffc107',
            critical: '#dc3545',
            grid: '#e9ecef',
            axis: '#6c757d'
        };
        
        this.init();
    }
    
    init() {
        this.setupSVG();
        this.calculateDimensions();
        this.setupScales();
        this.draw();
    }
    
    setupSVG() {
        const container = this.svg.parentElement;
        const rect = container.getBoundingClientRect();
        this.width = rect.width;
        this.height = 600;
        
        this.svg.setAttribute('width', this.width);
        this.svg.setAttribute('height', this.height);
        this.svg.setAttribute('viewBox', `0 0 ${this.width} ${this.height}`);
        
        // Clear existing content
        this.svg.innerHTML = '';
        
        this.chartWidth = this.width - this.margins.left - this.margins.right;
        this.chartHeight = this.height - this.margins.top - this.margins.bottom;
    }
    
    calculateDimensions() {
        if (this.tasks.length === 0) return;
        
        // Parse dates and calculate bounds
        this.tasks.forEach(task => {
            task.startDate = new Date(task.start_date);
            task.endDate = new Date(task.end_date);
        });
        
        this.minDate = new Date(Math.min(...this.tasks.map(t => t.startDate.getTime())));
        this.maxDate = new Date(Math.max(...this.tasks.map(t => t.endDate.getTime())));
        
        this.minLocation = Math.min(...this.tasks.map(t => t.start_location));
        this.maxLocation = Math.max(...this.tasks.map(t => t.end_location));
        
        // Add padding
        const locationRange = this.maxLocation - this.minLocation;
        this.minLocation -= locationRange * 0.1;
        this.maxLocation += locationRange * 0.1;
        
        const timePadding = 7 * 24 * 60 * 60 * 1000; // 1 week
        this.minDate = new Date(this.minDate.getTime() - timePadding);
        this.maxDate = new Date(this.maxDate.getTime() + timePadding);
    }
    
    setupScales() {
        // Time scale (X-axis)
        this.timeRange = this.maxDate.getTime() - this.minDate.getTime();
        this.timeToX = (date) => {
            const elapsed = date.getTime() - this.minDate.getTime();
            return this.margins.left + (elapsed / this.timeRange) * this.chartWidth;
        };
        
        // Location scale (Y-axis)
        this.locationRange = this.maxLocation - this.minLocation;
        this.locationToY = (location) => {
            const normalized = (location - this.minLocation) / this.locationRange;
            return this.margins.top + (1 - normalized) * this.chartHeight;
        };
    }
    
    draw() {
        this.svg.innerHTML = '';
        
        if (this.showGrid) {
            this.drawGrid();
        }
        
        this.drawAxes();
        this.drawTasks();
        
        if (this.showLabels) {
            this.drawTaskLabels();
        }
        
        this.setupInteractions();
    }
    
    drawGrid() {
        const gridGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        gridGroup.setAttribute('class', 'grid');
        
        // Time grid lines (vertical)
        const timeInterval = this.getTimeInterval();
        let currentDate = new Date(this.minDate);
        
        while (currentDate <= this.maxDate) {
            const x = this.timeToX(currentDate);
            
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', x);
            line.setAttribute('y1', this.margins.top);
            line.setAttribute('x2', x);
            line.setAttribute('y2', this.height - this.margins.bottom);
            line.setAttribute('stroke', this.colors.grid);
            line.setAttribute('stroke-width', '1');
            
            gridGroup.appendChild(line);
            
            currentDate = new Date(currentDate.getTime() + timeInterval);
        }
        
        // Location grid lines (horizontal)
        const locationInterval = this.getLocationInterval();
        let currentLocation = Math.ceil(this.minLocation / locationInterval) * locationInterval;
        
        while (currentLocation <= this.maxLocation) {
            const y = this.locationToY(currentLocation);
            
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', this.margins.left);
            line.setAttribute('y1', y);
            line.setAttribute('x2', this.width - this.margins.right);
            line.setAttribute('y2', y);
            line.setAttribute('stroke', this.colors.grid);
            line.setAttribute('stroke-width', '1');
            
            gridGroup.appendChild(line);
            
            currentLocation += locationInterval;
        }
        
        this.svg.appendChild(gridGroup);
    }
    
    drawAxes() {
        const axesGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        axesGroup.setAttribute('class', 'axes');
        
        // X-axis (time)
        const xAxis = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        xAxis.setAttribute('x1', this.margins.left);
        xAxis.setAttribute('y1', this.height - this.margins.bottom);
        xAxis.setAttribute('x2', this.width - this.margins.right);
        xAxis.setAttribute('y2', this.height - this.margins.bottom);
        xAxis.setAttribute('stroke', this.colors.axis);
        xAxis.setAttribute('stroke-width', '2');
        axesGroup.appendChild(xAxis);
        
        // Y-axis (location)
        const yAxis = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        yAxis.setAttribute('x1', this.margins.left);
        yAxis.setAttribute('y1', this.margins.top);
        yAxis.setAttribute('x2', this.margins.left);
        yAxis.setAttribute('y2', this.height - this.margins.bottom);
        yAxis.setAttribute('stroke', this.colors.axis);
        yAxis.setAttribute('stroke-width', '2');
        axesGroup.appendChild(yAxis);
        
        // X-axis labels
        this.drawTimeLabels(axesGroup);
        
        // Y-axis labels
        this.drawLocationLabels(axesGroup);
        
        // Axis titles
        this.drawAxisTitles(axesGroup);
        
        this.svg.appendChild(axesGroup);
    }
    
    drawTimeLabels(parent) {
        const timeInterval = this.getTimeInterval();
        let currentDate = new Date(this.minDate);
        
        while (currentDate <= this.maxDate) {
            const x = this.timeToX(currentDate);
            
            // Tick mark
            const tick = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            tick.setAttribute('x1', x);
            tick.setAttribute('y1', this.height - this.margins.bottom);
            tick.setAttribute('x2', x);
            tick.setAttribute('y2', this.height - this.margins.bottom + 5);
            tick.setAttribute('stroke', this.colors.axis);
            tick.setAttribute('stroke-width', '1');
            parent.appendChild(tick);
            
            // Label
            const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            label.setAttribute('x', x);
            label.setAttribute('y', this.height - this.margins.bottom + 20);
            label.setAttribute('text-anchor', 'middle');
            label.setAttribute('class', 'axis-label');
            label.textContent = this.formatDate(currentDate);
            parent.appendChild(label);
            
            currentDate = new Date(currentDate.getTime() + timeInterval);
        }
    }
    
    drawLocationLabels(parent) {
        const locationInterval = this.getLocationInterval();
        let currentLocation = Math.ceil(this.minLocation / locationInterval) * locationInterval;
        
        while (currentLocation <= this.maxLocation) {
            const y = this.locationToY(currentLocation);
            
            // Tick mark
            const tick = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            tick.setAttribute('x1', this.margins.left - 5);
            tick.setAttribute('y1', y);
            tick.setAttribute('x2', this.margins.left);
            tick.setAttribute('y2', y);
            tick.setAttribute('stroke', this.colors.axis);
            tick.setAttribute('stroke-width', '1');
            parent.appendChild(tick);
            
            // Label
            const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            label.setAttribute('x', this.margins.left - 10);
            label.setAttribute('y', y + 4);
            label.setAttribute('text-anchor', 'end');
            label.setAttribute('class', 'axis-label');
            label.textContent = currentLocation.toFixed(1);
            parent.appendChild(label);
            
            currentLocation += locationInterval;
        }
    }
    
    drawAxisTitles(parent) {
        // X-axis title
        const xTitle = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        xTitle.setAttribute('x', this.width / 2);
        xTitle.setAttribute('y', this.height - 15);
        xTitle.setAttribute('text-anchor', 'middle');
        xTitle.setAttribute('class', 'axis-label');
        xTitle.style.fontWeight = 'bold';
        xTitle.textContent = 'Time';
        parent.appendChild(xTitle);
        
        // Y-axis title
        const yTitle = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        yTitle.setAttribute('x', 15);
        yTitle.setAttribute('y', this.height / 2);
        yTitle.setAttribute('text-anchor', 'middle');
        yTitle.setAttribute('transform', `rotate(-90, 15, ${this.height / 2})`);
        yTitle.setAttribute('class', 'axis-label');
        yTitle.style.fontWeight = 'bold';
        yTitle.textContent = `Location (${this.locationScale})`;
        parent.appendChild(yTitle);
    }
    
    drawTasks() {
        const tasksGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        tasksGroup.setAttribute('class', 'tasks');
        
        this.tasks.forEach((task, index) => {
            this.drawTask(task, index, tasksGroup);
        });
        
        this.svg.appendChild(tasksGroup);
    }
    
    drawTask(task, index, parent) {
        const startX = this.timeToX(task.startDate);
        const endX = this.timeToX(task.endDate);
        const startY = this.locationToY(task.start_location);
        const endY = this.locationToY(task.end_location);
        
        // Task line
        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('x1', startX);
        line.setAttribute('y1', startY);
        line.setAttribute('x2', endX);
        line.setAttribute('y2', endY);
        line.setAttribute('class', 'activity-line');
        line.setAttribute('data-task-id', task.id);
        
        // Set color based on status
        let color = this.colors.notStarted;
        if (task.status === 'completed') color = this.colors.completed;
        else if (task.status === 'in_progress') color = this.colors.inProgress;
        else if (task.status === 'on_hold') color = this.colors.onHold;
        
        line.setAttribute('stroke', color);
        line.setAttribute('stroke-width', '3');
        line.style.cursor = 'pointer';
        
        parent.appendChild(line);
        
        // Start point
        const startPoint = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        startPoint.setAttribute('cx', startX);
        startPoint.setAttribute('cy', startY);
        startPoint.setAttribute('r', '4');
        startPoint.setAttribute('fill', color);
        startPoint.setAttribute('stroke', 'white');
        startPoint.setAttribute('stroke-width', '2');
        parent.appendChild(startPoint);
        
        // End point
        const endPoint = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        endPoint.setAttribute('cx', endX);
        endPoint.setAttribute('cy', endY);
        endPoint.setAttribute('r', '4');
        endPoint.setAttribute('fill', color);
        endPoint.setAttribute('stroke', 'white');
        endPoint.setAttribute('stroke-width', '2');
        parent.appendChild(endPoint);
    }
    
    drawTaskLabels() {
        const labelsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        labelsGroup.setAttribute('class', 'task-labels');
        
        this.tasks.forEach((task, index) => {
            const midX = (this.timeToX(task.startDate) + this.timeToX(task.endDate)) / 2;
            const midY = (this.locationToY(task.start_location) + this.locationToY(task.end_location)) / 2;
            
            // Label background
            const background = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
            background.setAttribute('x', midX - 30);
            background.setAttribute('y', midY - 8);
            background.setAttribute('width', '60');
            background.setAttribute('height', '16');
            background.setAttribute('fill', 'white');
            background.setAttribute('fill-opacity', '0.8');
            background.setAttribute('stroke', '#ccc');
            background.setAttribute('rx', '2');
            labelsGroup.appendChild(background);
            
            // Label text
            const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            label.setAttribute('x', midX);
            label.setAttribute('y', midY + 4);
            label.setAttribute('text-anchor', 'middle');
            label.setAttribute('class', 'axis-label');
            label.style.fontSize = '10px';
            label.textContent = task.name.length > 8 ? task.name.substring(0, 8) + '...' : task.name;
            labelsGroup.appendChild(label);
        });
        
        this.svg.appendChild(labelsGroup);
    }
    
    setupInteractions() {
        let isDragging = false;
        let draggedPoint = null;
        let draggedTask = null;
        let originalData = null;
        
        // Mouse down - start drag
        this.svg.addEventListener('mousedown', (e) => {
            const controlPoint = e.target.closest('.control-point');
            
            if (controlPoint) {
                isDragging = true;
                draggedPoint = controlPoint;
                draggedTask = this.tasks.find(t => t.id == controlPoint.dataset.taskId);
                originalData = { ...draggedTask };
                
                e.preventDefault();
                this.svg.style.cursor = 'grabbing';
            }
        });
        
        // Mouse move - handle drag
        this.svg.addEventListener('mousemove', (e) => {
            if (isDragging && draggedPoint && draggedTask) {
                const rect = this.svg.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;
                
                // Convert screen coordinates to data coordinates
                const newDate = this.xToTime(x);
                const newLocation = this.yToLocation(y);
                
                if (draggedPoint.dataset.point === 'start') {
                    draggedTask.start_date = newDate.toISOString().split('T')[0];
                    draggedTask.start_location = Math.max(0, newLocation);
                } else if (draggedPoint.dataset.point === 'end') {
                    draggedTask.end_date = newDate.toISOString().split('T')[0];
                    draggedTask.end_location = Math.max(0, newLocation);
                }
                
                // Recalculate production rate
                const duration = (new Date(draggedTask.end_date) - new Date(draggedTask.start_date)) / (1000 * 60 * 60 * 24);
                const distance = Math.abs(draggedTask.end_location - draggedTask.start_location);
                draggedTask.production_rate = duration > 0 ? distance / duration : 0;
                
                this.draw();
            } else {
                // Update cursor based on what's under mouse
                const controlPoint = e.target.closest('.control-point');
                const taskLine = e.target.closest('.linear-task-line, .activity-line');
                
                if (controlPoint) {
                    this.svg.style.cursor = 'grab';
                } else if (taskLine) {
                    this.svg.style.cursor = 'pointer';
                } else {
                    this.svg.style.cursor = 'default';
                }
            }
        });
        
        // Mouse up - finish drag
        this.svg.addEventListener('mouseup', (e) => {
            if (isDragging && draggedTask && originalData) {
                this.finishTaskEdit(draggedTask, originalData);
            }
            
            isDragging = false;
            draggedPoint = null;
            draggedTask = null;
            originalData = null;
            this.svg.style.cursor = 'default';
        });
        
        // Click handler for task selection and details
        this.svg.addEventListener('click', (e) => {
            if (!isDragging) {
                const taskElement = e.target.closest('.linear-task, .linear-task-line, .activity-line');
                if (taskElement) {
                    const taskId = taskElement.dataset.taskId || taskElement.getAttribute('data-task-id');
                    const task = this.tasks.find(t => t.id == taskId);
                    if (task) {
                        if (e.detail === 2) { // Double click
                            this.showTaskDetails(task);
                        } else {
                            // Single click - select task
                            this.selectTask(task);
                        }
                    }
                }
            }
        });
        
        // Context menu for quick actions
        this.svg.addEventListener('contextmenu', (e) => {
            const taskElement = e.target.closest('.linear-task, .linear-task-line, .activity-line');
            if (taskElement) {
                e.preventDefault();
                const taskId = taskElement.dataset.taskId || taskElement.getAttribute('data-task-id');
                this.showContextMenu(taskId, { x: e.clientX, y: e.clientY });
            }
        });
        
        // Add hover effects  
        this.svg.addEventListener('mouseover', (e) => {
            if (e.target.classList.contains('activity-line')) {
                e.target.setAttribute('stroke-width', '3');
            }
        });
    }
    
    getTimeInterval() {
        const totalDays = Math.ceil(this.timeRange / (1000 * 60 * 60 * 24));
        
        switch (this.timeScale) {
            case 'days':
                return totalDays > 60 ? 7 * 24 * 60 * 60 * 1000 : 24 * 60 * 60 * 1000; // Week or day
            case 'weeks':
                return 7 * 24 * 60 * 60 * 1000; // Week
            case 'months':
                return 30 * 24 * 60 * 60 * 1000; // Month
            default:
                return 7 * 24 * 60 * 60 * 1000;
        }
    }
    
    getLocationInterval() {
        const range = this.maxLocation - this.minLocation;
        
        if (range <= 10) return 1;
        if (range <= 50) return 5;
        if (range <= 100) return 10;
        if (range <= 500) return 50;
        return 100;
    }
    
    formatDate(date) {
        switch (this.timeScale) {
            case 'days':
                return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            case 'weeks':
                return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
            case 'months':
                return date.toLocaleDateString('en-US', { month: 'short', year: 'numeric' });
            default:
                return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        }
    }
    
    showTaskDetails(task) {
        const modal = document.getElementById('taskDetailsModal');
        const title = document.getElementById('modalTaskTitle');
        const body = document.getElementById('modalTaskBody');
        const editLink = document.getElementById('editTaskLink');
        
        title.textContent = task.name;
        
        body.innerHTML = `
            <div class="row g-3">
                <div class="col-md-6">
                    <label class="text-muted small">Status</label>
                    <p><span class="badge bg-${task.status === 'completed' ? 'success' : task.status === 'in_progress' ? 'primary' : 'secondary'}">${task.status.replace('_', ' ')}</span></p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Production Rate</label>
                    <p>${task.production_rate} units/day</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Start Location</label>
                    <p>${task.start_location} ${this.locationScale}</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">End Location</label>
                    <p>${task.end_location} ${this.locationScale}</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Start Date</label>
                    <p>${task.startDate.toLocaleDateString()}</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">End Date</label>
                    <p>${task.endDate.toLocaleDateString()}</p>
                </div>
                <div class="col-12">
                    <label class="text-muted small">Distance</label>
                    <p>${Math.abs(task.end_location - task.start_location).toFixed(1)} ${this.locationScale}</p>
                </div>
            </div>
        `;
        
        editLink.href = `/tasks/${task.id}/edit`;
        
        new bootstrap.Modal(modal).show();
    }
    
    setTimeScale(scale) {
        this.timeScale = scale;
        this.draw();
    }
    
    setLocationScale(scale) {
        this.locationScale = scale;
        this.draw();
    }
    
    toggleGrid(show) {
        this.showGrid = show;
        this.draw();
    }
    
    toggleLabels(show) {
        this.showLabels = show;
        this.draw();
    }
    
    refresh() {
        this.draw();
    }
    
    exportChart() {
        const svgData = new XMLSerializer().serializeToString(this.svg);
        const svgBlob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' });
        const url = URL.createObjectURL(svgBlob);
        
        const link = document.createElement('a');
        link.href = url;
        link.download = 'linear_schedule.svg';
        link.click();
        
        URL.revokeObjectURL(url);
    }
    
    updateStatistics() {
        const linearTasks = this.tasks.length;
        const totalDistance = this.tasks.reduce((sum, task) => 
            sum + Math.abs(task.end_location - task.start_location), 0);
        const avgProductionRate = this.tasks.reduce((sum, task) => 
            sum + task.production_rate, 0) / linearTasks;
        const totalDuration = Math.max(...this.tasks.map(task => 
            Math.ceil((task.endDate - task.startDate) / (1000 * 60 * 60 * 24))));
        
        document.getElementById('linearTasks').textContent = linearTasks;
        document.getElementById('totalDistance').textContent = totalDistance.toFixed(1);
        document.getElementById('avgProductionRate').textContent = avgProductionRate.toFixed(2);
        document.getElementById('totalDuration').textContent = totalDuration + ' days';
    }
    
    // Enhanced Linear Schedule Methods
    xToTime(x) {
        const elapsed = ((x - this.margins.left) / this.chartWidth) * this.timeRange;
        return new Date(this.minDate.getTime() + elapsed);
    }
    
    yToLocation(y) {
        const normalized = 1 - ((y - this.margins.top) / this.chartHeight);
        return this.minLocation + (normalized * this.locationRange);
    }
    
    selectTask(task) {
        // Remove previous selections
        this.svg.querySelectorAll('.linear-task-line.selected, .activity-line.selected').forEach(line => {
            line.classList.remove('selected');
        });
        
        // Add selection to current task
        const taskLine = this.svg.querySelector(`[data-task-id="${task.id}"]`);
        if (taskLine) {
            taskLine.classList.add('selected');
        }
        
        // Notify schedule editor
        if (scheduleEditor) {
            const fakeEvent = {
                target: { 
                    closest: () => ({ dataset: { taskId: task.id } }),
                    classList: { contains: () => true }
                },
                ctrlKey: false,
                metaKey: false,
                shiftKey: false
            };
            scheduleEditor.handleTaskSelection(fakeEvent);
        }
    }
    
    finishTaskEdit(task, originalData) {
        const changes = {
            start_date: task.start_date,
            end_date: task.end_date,
            start_location: task.start_location,
            end_location: task.end_location,
            production_rate: task.production_rate
        };
        
        if (scheduleEditor) {
            scheduleEditor.updateTask(task.id, changes).catch(() => {
                // Revert on error
                Object.assign(task, originalData);
                this.draw();
            });
        }
    }
    
    showContextMenu(taskId, position) {
        const menu = document.createElement('div');
        menu.className = 'context-menu';
        menu.style.left = position.x + 'px';
        menu.style.top = position.y + 'px';
        
        menu.innerHTML = `
            <div class="menu-item" onclick="scheduleEditor.showQuickEditor('${taskId}', {x: ${position.x}, y: ${position.y}})">
                <i data-feather="edit" width="14" height="14" class="me-2"></i>
                Quick Edit
            </div>
            <div class="menu-item" onclick="window.location.href='/tasks/${taskId}/edit'">
                <i data-feather="edit-2" width="14" height="14" class="me-2"></i>
                Full Edit
            </div>
            <div class="menu-item" onclick="this.duplicateTask('${taskId}')">
                <i data-feather="copy" width="14" height="14" class="me-2"></i>
                Duplicate
            </div>
            <div class="menu-item danger" onclick="this.deleteTask('${taskId}')">
                <i data-feather="trash-2" width="14" height="14" class="me-2"></i>
                Delete
            </div>
        `;
        
        document.body.appendChild(menu);
        
        // Remove menu when clicking elsewhere
        const removeMenu = (e) => {
            if (!menu.contains(e.target)) {
                document.body.removeChild(menu);
                document.removeEventListener('click', removeMenu);
            }
        };
        
        setTimeout(() => {
            document.addEventListener('click', removeMenu);
        }, 0);
        
        // Replace feather icons
        if (typeof feather !== 'undefined') {
            feather.replace();
        }
    }
    
    showTaskDetails(task) {
        // Use the new unified schedule editor for quick editing
        const rect = this.svg.getBoundingClientRect();
        if (scheduleEditor) {
            scheduleEditor.showQuickEditor(task.id, {
                x: rect.left + 100,
                y: rect.top + 100
            });
        }
    }
    
    refresh() {
        // Refresh task data from server
        if (this.projectId) {
            fetch(`/api/projects/${this.projectId}/linear-data`)
                .then(response => response.json())
                .then(data => {
                    this.tasks = data.tasks;
                    this.calculateDimensions();
                    this.setupScales();
                    this.draw();
                });
        }
    }
}
