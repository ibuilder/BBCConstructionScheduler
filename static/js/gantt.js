class GanttChart {
    constructor(canvasId, tasks) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.tasks = tasks;
        this.scale = 1;
        this.offsetX = 0;
        this.offsetY = 0;
        this.showCriticalPath = false;
        this.showProgress = true;
        
        this.colors = {
            notStarted: '#6c757d',
            inProgress: '#0d6efd',
            completed: '#198754',
            onHold: '#ffc107',
            critical: '#dc3545',
            grid: '#e9ecef',
            text: '#212529'
        };
        
        this.init();
    }
    
    init() {
        this.setupCanvas();
        this.calculateDimensions();
        this.setupEventListeners();
        this.draw();
    }
    
    setupCanvas() {
        const container = this.canvas.parentElement;
        const rect = container.getBoundingClientRect();
        this.canvas.width = rect.width;
        this.canvas.height = Math.max(600, this.tasks.length * 40 + 100);
        
        // High DPI support
        const dpr = window.devicePixelRatio || 1;
        const canvasRect = this.canvas.getBoundingClientRect();
        this.canvas.width = canvasRect.width * dpr;
        this.canvas.height = canvasRect.height * dpr;
        this.ctx.scale(dpr, dpr);
        this.canvas.style.width = canvasRect.width + 'px';
        this.canvas.style.height = canvasRect.height + 'px';
    }
    
    calculateDimensions() {
        if (this.tasks.length === 0) return;
        
        // Parse dates and find project bounds
        this.tasks.forEach(task => {
            task.startDate = new Date(task.start);
            task.endDate = new Date(task.end);
        });
        
        this.projectStart = new Date(Math.min(...this.tasks.map(t => t.startDate.getTime())));
        this.projectEnd = new Date(Math.max(...this.tasks.map(t => t.endDate.getTime())));
        
        // Calculate project duration in days
        this.projectDuration = Math.ceil((this.projectEnd - this.projectStart) / (1000 * 60 * 60 * 24));
        
        // Layout constants
        this.taskNameWidth = 200;
        this.taskHeight = 30;
        this.taskSpacing = 10;
        this.timelineHeight = 50;
        this.dayWidth = Math.max(20, (this.canvas.width - this.taskNameWidth - 40) / this.projectDuration);
    }
    
    setupEventListeners() {
        let isDragging = false;
        let lastX = 0;
        let lastY = 0;
        
        this.canvas.addEventListener('mousedown', (e) => {
            isDragging = true;
            lastX = e.clientX;
            lastY = e.clientY;
            this.canvas.style.cursor = 'grabbing';
        });
        
        this.canvas.addEventListener('mousemove', (e) => {
            if (isDragging) {
                const deltaX = e.clientX - lastX;
                const deltaY = e.clientY - lastY;
                
                this.offsetX += deltaX;
                this.offsetY += deltaY;
                
                lastX = e.clientX;
                lastY = e.clientY;
                
                this.draw();
            } else {
                // Check if hovering over a task
                const rect = this.canvas.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;
                
                const hoveredTask = this.getTaskAtPosition(x, y);
                this.canvas.style.cursor = hoveredTask ? 'pointer' : 'grab';
            }
        });
        
        this.canvas.addEventListener('mouseup', () => {
            isDragging = false;
            this.canvas.style.cursor = 'grab';
        });
        
        this.canvas.addEventListener('click', (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            
            const clickedTask = this.getTaskAtPosition(x, y);
            if (clickedTask) {
                this.showTaskDetails(clickedTask);
            }
        });
        
        // Zoom with mouse wheel
        this.canvas.addEventListener('wheel', (e) => {
            e.preventDefault();
            const zoomFactor = e.deltaY > 0 ? 0.9 : 1.1;
            this.scale *= zoomFactor;
            this.scale = Math.max(0.5, Math.min(3, this.scale));
            this.draw();
        });
    }
    
    getTaskAtPosition(x, y) {
        const adjustedY = (y - this.offsetY - this.timelineHeight) / this.scale;
        const taskIndex = Math.floor(adjustedY / (this.taskHeight + this.taskSpacing));
        
        if (taskIndex >= 0 && taskIndex < this.tasks.length) {
            const task = this.tasks[taskIndex];
            const taskY = taskIndex * (this.taskHeight + this.taskSpacing);
            const taskStartX = this.taskNameWidth + this.getTaskStartX(task);
            const taskWidth = this.getTaskWidth(task);
            
            const adjustedX = (x - this.offsetX) / this.scale;
            
            if (adjustedX >= taskStartX && adjustedX <= taskStartX + taskWidth &&
                adjustedY >= taskY && adjustedY <= taskY + this.taskHeight) {
                return task;
            }
        }
        
        return null;
    }
    
    getTaskStartX(task) {
        const daysSinceStart = Math.floor((task.startDate - this.projectStart) / (1000 * 60 * 60 * 24));
        return daysSinceStart * this.dayWidth;
    }
    
    getTaskWidth(task) {
        const durationDays = Math.ceil((task.endDate - task.startDate) / (1000 * 60 * 60 * 24));
        return Math.max(this.dayWidth, durationDays * this.dayWidth);
    }
    
    draw() {
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        
        this.ctx.save();
        this.ctx.translate(this.offsetX, this.offsetY);
        this.ctx.scale(this.scale, this.scale);
        
        this.drawTimeline();
        this.drawGrid();
        this.drawTasks();
        this.drawTaskNames();
        
        this.ctx.restore();
    }
    
    drawTimeline() {
        const timelineY = this.timelineHeight - 20;
        
        // Draw timeline background
        this.ctx.fillStyle = '#f8f9fa';
        this.ctx.fillRect(0, 0, this.canvas.width / this.scale, this.timelineHeight);
        
        // Draw date labels
        this.ctx.fillStyle = this.colors.text;
        this.ctx.font = '12px sans-serif';
        this.ctx.textAlign = 'center';
        
        const startDate = new Date(this.projectStart);
        const interval = Math.max(1, Math.floor(this.projectDuration / 20)); // Show ~20 labels max
        
        for (let day = 0; day <= this.projectDuration; day += interval) {
            const currentDate = new Date(startDate);
            currentDate.setDate(startDate.getDate() + day);
            
            const x = this.taskNameWidth + day * this.dayWidth;
            const dateStr = currentDate.toLocaleDateString('en-US', { 
                month: 'short', 
                day: 'numeric' 
            });
            
            this.ctx.fillText(dateStr, x, timelineY);
        }
        
        // Draw today line
        const today = new Date();
        if (today >= this.projectStart && today <= this.projectEnd) {
            const todayX = this.taskNameWidth + 
                Math.floor((today - this.projectStart) / (1000 * 60 * 60 * 24)) * this.dayWidth;
            
            this.ctx.strokeStyle = '#dc3545';
            this.ctx.lineWidth = 2;
            this.ctx.setLineDash([5, 5]);
            this.ctx.beginPath();
            this.ctx.moveTo(todayX, this.timelineHeight);
            this.ctx.lineTo(todayX, this.canvas.height / this.scale);
            this.ctx.stroke();
            this.ctx.setLineDash([]);
        }
    }
    
    drawGrid() {
        this.ctx.strokeStyle = this.colors.grid;
        this.ctx.lineWidth = 1;
        
        // Vertical grid lines (weekly)
        for (let day = 0; day <= this.projectDuration; day += 7) {
            const x = this.taskNameWidth + day * this.dayWidth;
            this.ctx.beginPath();
            this.ctx.moveTo(x, this.timelineHeight);
            this.ctx.lineTo(x, this.canvas.height / this.scale);
            this.ctx.stroke();
        }
        
        // Horizontal grid lines
        for (let i = 0; i <= this.tasks.length; i++) {
            const y = this.timelineHeight + i * (this.taskHeight + this.taskSpacing);
            this.ctx.beginPath();
            this.ctx.moveTo(this.taskNameWidth, y);
            this.ctx.lineTo(this.canvas.width / this.scale, y);
            this.ctx.stroke();
        }
    }
    
    drawTasks() {
        this.tasks.forEach((task, index) => {
            const taskY = this.timelineHeight + index * (this.taskHeight + this.taskSpacing);
            const taskStartX = this.taskNameWidth + this.getTaskStartX(task);
            const taskWidth = this.getTaskWidth(task);
            
            // Determine task color
            let fillColor = this.colors.notStarted;
            if (task.status === 'completed') fillColor = this.colors.completed;
            else if (task.status === 'in_progress') fillColor = this.colors.inProgress;
            else if (task.status === 'on_hold') fillColor = this.colors.onHold;
            
            if (this.showCriticalPath && task.priority === 'critical') {
                fillColor = this.colors.critical;
            }
            
            // Draw task bar
            this.ctx.fillStyle = fillColor;
            this.ctx.fillRect(taskStartX, taskY, taskWidth, this.taskHeight);
            
            // Draw progress overlay
            if (this.showProgress && task.progress > 0) {
                const progressWidth = (taskWidth * task.progress) / 100;
                this.ctx.fillStyle = this.lightenColor(fillColor, 0.3);
                this.ctx.fillRect(taskStartX, taskY, progressWidth, this.taskHeight);
            }
            
            // Draw task border
            this.ctx.strokeStyle = this.darkenColor(fillColor, 0.2);
            this.ctx.lineWidth = 1;
            this.ctx.strokeRect(taskStartX, taskY, taskWidth, this.taskHeight);
            
            // Draw task text
            this.ctx.fillStyle = this.getContrastColor(fillColor);
            this.ctx.font = '12px sans-serif';
            this.ctx.textAlign = 'left';
            this.ctx.textBaseline = 'middle';
            
            const textX = taskStartX + 5;
            const textY = taskY + this.taskHeight / 2;
            const maxTextWidth = taskWidth - 10;
            
            if (maxTextWidth > 20) {
                let taskText = task.name;
                if (this.ctx.measureText(taskText).width > maxTextWidth) {
                    taskText = this.truncateText(taskText, maxTextWidth);
                }
                this.ctx.fillText(taskText, textX, textY);
            }
        });
    }
    
    drawTaskNames() {
        // Draw task name background
        this.ctx.fillStyle = '#f8f9fa';
        this.ctx.fillRect(0, this.timelineHeight, this.taskNameWidth, this.canvas.height / this.scale);
        
        // Draw task names
        this.ctx.fillStyle = this.colors.text;
        this.ctx.font = '14px sans-serif';
        this.ctx.textAlign = 'left';
        this.ctx.textBaseline = 'middle';
        
        this.tasks.forEach((task, index) => {
            const taskY = this.timelineHeight + index * (this.taskHeight + this.taskSpacing);
            const textY = taskY + this.taskHeight / 2;
            
            let taskName = task.name;
            const maxWidth = this.taskNameWidth - 20;
            
            if (this.ctx.measureText(taskName).width > maxWidth) {
                taskName = this.truncateText(taskName, maxWidth);
            }
            
            this.ctx.fillText(taskName, 10, textY);
            
            // Draw priority indicator
            if (task.priority === 'critical' || task.priority === 'high') {
                const indicatorColor = task.priority === 'critical' ? this.colors.critical : '#ffc107';
                this.ctx.fillStyle = indicatorColor;
                this.ctx.fillRect(this.taskNameWidth - 8, taskY + 5, 4, this.taskHeight - 10);
                this.ctx.fillStyle = this.colors.text;
            }
        });
        
        // Draw vertical separator
        this.ctx.strokeStyle = this.colors.grid;
        this.ctx.lineWidth = 2;
        this.ctx.beginPath();
        this.ctx.moveTo(this.taskNameWidth, this.timelineHeight);
        this.ctx.lineTo(this.taskNameWidth, this.canvas.height / this.scale);
        this.ctx.stroke();
    }
    
    truncateText(text, maxWidth) {
        let truncated = text;
        while (this.ctx.measureText(truncated + '...').width > maxWidth && truncated.length > 0) {
            truncated = truncated.slice(0, -1);
        }
        return truncated + (truncated.length < text.length ? '...' : '');
    }
    
    lightenColor(color, factor) {
        const rgb = this.hexToRgb(color);
        return `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, ${factor})`;
    }
    
    darkenColor(color, factor) {
        const rgb = this.hexToRgb(color);
        return `rgb(${Math.floor(rgb.r * (1 - factor))}, ${Math.floor(rgb.g * (1 - factor))}, ${Math.floor(rgb.b * (1 - factor))})`;
    }
    
    getContrastColor(backgroundColor) {
        const rgb = this.hexToRgb(backgroundColor);
        const brightness = (rgb.r * 299 + rgb.g * 587 + rgb.b * 114) / 1000;
        return brightness > 128 ? '#000000' : '#ffffff';
    }
    
    hexToRgb(hex) {
        const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
        return result ? {
            r: parseInt(result[1], 16),
            g: parseInt(result[2], 16),
            b: parseInt(result[3], 16)
        } : { r: 0, g: 0, b: 0 };
    }
    
    showTaskDetails(task) {
        const modal = document.getElementById('taskModal');
        const title = document.getElementById('taskModalTitle');
        const body = document.getElementById('taskModalBody');
        const editBtn = document.getElementById('editTaskBtn');
        
        title.textContent = task.name;
        
        body.innerHTML = `
            <div class="row g-3">
                <div class="col-md-6">
                    <label class="text-muted small">Status</label>
                    <p><span class="badge bg-${task.status === 'completed' ? 'success' : task.status === 'in_progress' ? 'primary' : 'secondary'}">${task.status.replace('_', ' ')}</span></p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Priority</label>
                    <p><span class="badge bg-${task.priority === 'critical' ? 'danger' : task.priority === 'high' ? 'warning' : 'secondary'}">${task.priority}</span></p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Start Date</label>
                    <p>${task.startDate.toLocaleDateString()}</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">End Date</label>
                    <p>${task.endDate.toLocaleDateString()}</p>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Progress</label>
                    <div class="progress mb-2">
                        <div class="progress-bar" style="width: ${task.progress}%"></div>
                    </div>
                    <small>${task.progress}% complete</small>
                </div>
                <div class="col-md-6">
                    <label class="text-muted small">Assigned To</label>
                    <p>${task.assigned_to || 'Unassigned'}</p>
                </div>
            </div>
        `;
        
        editBtn.href = `/tasks/${task.id}/edit`;
        
        new bootstrap.Modal(modal).show();
    }
    
    zoomIn() {
        this.scale *= 1.2;
        this.scale = Math.min(3, this.scale);
        this.draw();
    }
    
    zoomOut() {
        this.scale *= 0.8;
        this.scale = Math.max(0.5, this.scale);
        this.draw();
    }
    
    resetZoom() {
        this.scale = 1;
        this.offsetX = 0;
        this.offsetY = 0;
        this.draw();
    }
    
    toggleCriticalPath(show) {
        this.showCriticalPath = show;
        this.draw();
    }
    
    toggleProgress(show) {
        this.showProgress = show;
        this.draw();
    }
    
    updateSummary() {
        const totalTasks = this.tasks.length;
        const completedTasks = this.tasks.filter(t => t.status === 'completed').length;
        const overdueTasks = this.tasks.filter(t => {
            const today = new Date();
            return t.endDate < today && t.status !== 'completed';
        }).length;
        const projectDurationDays = Math.ceil((this.projectEnd - this.projectStart) / (1000 * 60 * 60 * 24));
        
        document.getElementById('totalTasks').textContent = totalTasks;
        document.getElementById('projectDuration').textContent = projectDurationDays;
        document.getElementById('completedTasks').textContent = completedTasks;
        document.getElementById('overdueTasks').textContent = overdueTasks;
    }
}
