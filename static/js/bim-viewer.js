/**
 * BIM 3D Viewer using Three.js
 * Provides 3D model visualization and construction project integration
 */

class BIMViewer {
    constructor(containerId, options = {}) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;
        this.loader = null;
        this.models = new Map();
        this.annotations = [];
        this.currentProject = null;
        
        // Configuration
        this.options = {
            background: options.background || 0xf0f0f0,
            enableShadows: options.enableShadows !== false,
            enableControls: options.enableControls !== false,
            showGrid: options.showGrid !== false,
            showAxes: options.showAxes !== false,
            ...options
        };
        
        this.init();
    }
    
    init() {
        if (!this.container) {
            console.error('BIM Viewer container not found');
            return;
        }
        
        // Create scene
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(this.options.background);
        
        // Create camera
        const aspect = this.container.clientWidth / this.container.clientHeight;
        this.camera = new THREE.PerspectiveCamera(75, aspect, 0.1, 10000);
        this.camera.position.set(50, 50, 50);
        this.camera.lookAt(0, 0, 0);
        
        // Create renderer
        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(this.container.clientWidth, this.container.clientHeight);
        this.renderer.setPixelRatio(window.devicePixelRatio);
        
        if (this.options.enableShadows) {
            this.renderer.shadowMap.enabled = true;
            this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        }
        
        this.container.appendChild(this.renderer.domElement);
        
        // Add controls
        if (this.options.enableControls) {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
        }
        
        // Add lighting
        this.setupLighting();
        
        // Add grid and axes
        if (this.options.showGrid) {
            const gridHelper = new THREE.GridHelper(200, 50, 0x888888, 0xcccccc);
            this.scene.add(gridHelper);
        }
        
        if (this.options.showAxes) {
            const axesHelper = new THREE.AxesHelper(25);
            this.scene.add(axesHelper);
        }
        
        // Initialize loaders
        this.setupLoaders();
        
        // Handle window resize
        window.addEventListener('resize', () => this.onWindowResize());
        
        // Start render loop
        this.animate();
        
        console.log('BIM Viewer initialized');
    }
    
    setupLighting() {
        // Ambient light for overall illumination
        const ambientLight = new THREE.AmbientLight(0x404040, 0.6);
        this.scene.add(ambientLight);
        
        // Directional light (sun)
        const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
        directionalLight.position.set(100, 100, 100);
        directionalLight.castShadow = this.options.enableShadows;
        
        if (this.options.enableShadows) {
            directionalLight.shadow.mapSize.width = 2048;
            directionalLight.shadow.mapSize.height = 2048;
            directionalLight.shadow.camera.near = 0.5;
            directionalLight.shadow.camera.far = 1000;
            directionalLight.shadow.camera.left = -200;
            directionalLight.shadow.camera.right = 200;
            directionalLight.shadow.camera.top = 200;
            directionalLight.shadow.camera.bottom = -200;
        }
        
        this.scene.add(directionalLight);
        
        // Additional spot lights for better illumination
        const spotLight1 = new THREE.SpotLight(0xffffff, 0.4);
        spotLight1.position.set(-50, 100, 50);
        this.scene.add(spotLight1);
        
        const spotLight2 = new THREE.SpotLight(0xffffff, 0.4);
        spotLight2.position.set(50, 100, -50);
        this.scene.add(spotLight2);
    }
    
    setupLoaders() {
        // Support for multiple 3D formats commonly used in BIM
        this.loaders = {
            gltf: new THREE.GLTFLoader(),
            fbx: new THREE.FBXLoader(),
            obj: new THREE.OBJLoader(),
            collada: new THREE.ColladaLoader(),
            threejs: new THREE.ObjectLoader()
        };
        
        // Add loading manager for progress tracking
        this.loadingManager = new THREE.LoadingManager();
        this.loadingManager.onStart = (url, itemsLoaded, itemsTotal) => {
            this.onLoadStart(url, itemsLoaded, itemsTotal);
        };
        this.loadingManager.onProgress = (url, itemsLoaded, itemsTotal) => {
            this.onLoadProgress(url, itemsLoaded, itemsTotal);
        };
        this.loadingManager.onLoad = () => {
            this.onLoadComplete();
        };
        this.loadingManager.onError = (url) => {
            this.onLoadError(url);
        };
        
        // Apply loading manager to all loaders
        Object.values(this.loaders).forEach(loader => {
            loader.manager = this.loadingManager;
        });
    }
    
    // Load BIM model from URL
    async loadModel(url, options = {}) {
        const fileExtension = url.split('.').pop().toLowerCase();
        const loader = this.getLoaderForFormat(fileExtension);
        
        if (!loader) {
            throw new Error(`Unsupported file format: ${fileExtension}`);
        }
        
        return new Promise((resolve, reject) => {
            loader.load(
                url,
                (model) => {
                    this.processLoadedModel(model, options);
                    const modelId = options.id || `model_${Date.now()}`;
                    this.models.set(modelId, model);
                    resolve({ id: modelId, model });
                },
                (progress) => {
                    // Progress callback handled by loading manager
                },
                (error) => {
                    console.error('Model loading error:', error);
                    reject(error);
                }
            );
        });
    }
    
    getLoaderForFormat(format) {
        const formatMap = {
            'gltf': this.loaders.gltf,
            'glb': this.loaders.gltf,
            'fbx': this.loaders.fbx,
            'obj': this.loaders.obj,
            'dae': this.loaders.collada,
            'json': this.loaders.threejs
        };
        
        return formatMap[format] || null;
    }
    
    processLoadedModel(model, options = {}) {
        let object;
        
        // Handle different loader return types
        if (model.scene) {
            object = model.scene; // GLTF
        } else if (model.object) {
            object = model.object; // Collada
        } else {
            object = model; // OBJ, FBX, etc.
        }
        
        // Apply transformations
        if (options.position) {
            object.position.set(...options.position);
        }
        if (options.rotation) {
            object.rotation.set(...options.rotation);
        }
        if (options.scale) {
            if (typeof options.scale === 'number') {
                object.scale.setScalar(options.scale);
            } else {
                object.scale.set(...options.scale);
            }
        }
        
        // Enable shadows if configured
        if (this.options.enableShadows) {
            object.traverse((child) => {
                if (child.isMesh) {
                    child.castShadow = true;
                    child.receiveShadow = true;
                }
            });
        }
        
        // Add to scene
        this.scene.add(object);
        
        // Auto-fit camera to show the model
        if (options.fitCamera !== false) {
            this.fitCameraToModel(object);
        }
    }
    
    // Fit camera view to model
    fitCameraToModel(model) {
        const box = new THREE.Box3().setFromObject(model);
        const size = box.getSize(new THREE.Vector3()).length();
        const center = box.getCenter(new THREE.Vector3());
        
        // Calculate optimal camera position
        const distance = size / (2 * Math.tan(this.camera.fov * Math.PI / 360));
        this.camera.position.copy(center);
        this.camera.position.x += distance;
        this.camera.position.y += distance / 2;
        this.camera.position.z += distance;
        
        this.camera.lookAt(center);
        
        if (this.controls) {
            this.controls.target.copy(center);
            this.controls.update();
        }
    }
    
    // Add annotation/marker to 3D position
    addAnnotation(position, text, type = 'info') {
        const annotation = {
            id: `annotation_${Date.now()}`,
            position: new THREE.Vector3(...position),
            text: text,
            type: type,
            visible: true
        };
        
        // Create 3D marker
        const geometry = new THREE.SphereGeometry(0.5, 8, 8);
        const material = new THREE.MeshBasicMaterial({ 
            color: this.getAnnotationColor(type) 
        });
        const marker = new THREE.Mesh(geometry, material);
        marker.position.copy(annotation.position);
        marker.userData = { annotation: annotation.id };
        
        this.scene.add(marker);
        this.annotations.push(annotation);
        
        return annotation.id;
    }
    
    getAnnotationColor(type) {
        const colors = {
            'info': 0x2196f3,
            'warning': 0xff9800,
            'error': 0xf44336,
            'success': 0x4caf50,
            'task': 0x9c27b0
        };
        return colors[type] || colors.info;
    }
    
    // Remove model from scene
    removeModel(modelId) {
        const model = this.models.get(modelId);
        if (model) {
            this.scene.remove(model);
            this.models.delete(modelId);
            return true;
        }
        return false;
    }
    
    // Load project data and create 3D visualization
    async loadProject(projectId) {
        try {
            const response = await fetch(`/api/v1/projects/${projectId}/bim-data`);
            const projectData = await response.json();
            
            this.currentProject = projectData;
            
            // Load 3D models
            if (projectData.models && projectData.models.length > 0) {
                for (const modelData of projectData.models) {
                    await this.loadModel(modelData.url, {
                        id: modelData.id,
                        position: modelData.position,
                        rotation: modelData.rotation,
                        scale: modelData.scale
                    });
                }
            }
            
            // Add task locations and phases
            if (projectData.phases && projectData.phases.length > 0) {
                this.visualizeProjectPhases(projectData.phases);
            }
            
            // Add task markers
            if (projectData.tasks && projectData.tasks.length > 0) {
                this.visualizeProjectTasks(projectData.tasks);
            }
            
        } catch (error) {
            console.error('Error loading project:', error);
            throw error;
        }
    }
    
    visualizeProjectPhases(phases) {
        phases.forEach((phase, index) => {
            if (phase.location && phase.location.x !== undefined) {
                // Create phase boundary visualization
                const geometry = new THREE.BoxGeometry(
                    phase.location.width || 10,
                    phase.location.height || 5,
                    phase.location.depth || 10
                );
                const material = new THREE.MeshPhongMaterial({
                    color: this.getPhaseColor(index),
                    transparent: true,
                    opacity: 0.3,
                    wireframe: false
                });
                const phaseMesh = new THREE.Mesh(geometry, material);
                phaseMesh.position.set(
                    phase.location.x,
                    phase.location.y || 0,
                    phase.location.z
                );
                
                phaseMesh.userData = { 
                    type: 'phase',
                    phaseId: phase.id,
                    phaseName: phase.name
                };
                
                this.scene.add(phaseMesh);
            }
        });
    }
    
    visualizeProjectTasks(tasks) {
        tasks.forEach(task => {
            if (task.location && task.location.x !== undefined) {
                this.addAnnotation(
                    [task.location.x, task.location.y || 2, task.location.z],
                    `${task.name}\nStatus: ${task.status}\nProgress: ${task.progress}%`,
                    task.status === 'completed' ? 'success' : 'task'
                );
            }
        });
    }
    
    getPhaseColor(index) {
        const colors = [
            0xff6b6b, 0x4ecdc4, 0x45b7d1, 0x96ceb4, 
            0xfeca57, 0xff9ff3, 0x54a0ff, 0x5f27cd
        ];
        return colors[index % colors.length];
    }
    
    // Animation loop
    animate() {
        requestAnimationFrame(() => this.animate());
        
        if (this.controls) {
            this.controls.update();
        }
        
        this.renderer.render(this.scene, this.camera);
    }
    
    // Handle window resize
    onWindowResize() {
        if (!this.container) return;
        
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }
    
    // Loading event handlers
    onLoadStart(url, itemsLoaded, itemsTotal) {
        this.dispatchEvent('loadStart', { url, itemsLoaded, itemsTotal });
    }
    
    onLoadProgress(url, itemsLoaded, itemsTotal) {
        const progress = (itemsLoaded / itemsTotal) * 100;
        this.dispatchEvent('loadProgress', { url, progress, itemsLoaded, itemsTotal });
    }
    
    onLoadComplete() {
        this.dispatchEvent('loadComplete', {});
    }
    
    onLoadError(url) {
        this.dispatchEvent('loadError', { url });
    }
    
    // Event system
    dispatchEvent(type, data) {
        const event = new CustomEvent(`bim${type}`, { detail: data });
        this.container.dispatchEvent(event);
    }
    
    // Cleanup
    destroy() {
        if (this.renderer) {
            this.renderer.dispose();
        }
        if (this.container && this.renderer) {
            this.container.removeChild(this.renderer.domElement);
        }
        
        window.removeEventListener('resize', this.onWindowResize);
        
        // Dispose of geometries and materials
        this.scene.traverse((object) => {
            if (object.geometry) {
                object.geometry.dispose();
            }
            if (object.material) {
                if (Array.isArray(object.material)) {
                    object.material.forEach(material => material.dispose());
                } else {
                    object.material.dispose();
                }
            }
        });
    }
}

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = BIMViewer;
}