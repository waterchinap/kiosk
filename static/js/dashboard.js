// dashboard.js - Kiosk管理面板JavaScript逻辑

class KioskDashboard {
    constructor() {
        this.apiBaseUrl = window.location.origin;
        this.refreshInterval = null;
        this.initElements();
        this.bindEvents();
        this.loadInitialData();
        this.startAutoRefresh();
    }

    initElements() {
        // 状态元素
        this.connectionStatusDot = document.querySelector('#connectionStatus .status-dot');
        this.connectionStatusText = document.querySelector('#connectionStatus .status-text');
        
        this.cpuPercentEl = document.getElementById('cpuPercent');
        this.memoryPercentEl = document.getElementById('memoryPercent');
        this.diskPercentEl = document.getElementById('diskPercent');
        this.cpuBarEl = document.getElementById('cpuBar');
        this.memoryBarEl = document.getElementById('memoryBar');
        this.diskBarEl = document.getElementById('diskBar');
        this.kioskStatusEl = document.getElementById('kioskStatus');
        this.kioskUrlEl = document.getElementById('kioskUrl');
        this.scheduleStatusEl = document.getElementById('scheduleStatus');
        this.scheduleDetailEl = document.getElementById('scheduleDetail');

        // 内容管理元素
        this.contentSelectEl = document.getElementById('contentSelect');
        this.switchContentBtn = document.getElementById('switchContentBtn');

        // 调度管理元素
        this.displayDurationEl = document.getElementById('displayDuration');
        this.updateScheduleBtn = document.getElementById('updateScheduleBtn');
        this.enableScheduleBtn = document.getElementById('enableScheduleBtn');
        this.disableScheduleBtn = document.getElementById('disableScheduleBtn');
        this.contentListUl = document.getElementById('contentListUl');

        // 控制按钮
        this.restartKioskBtn = document.getElementById('restartKioskBtn');
        this.wakeScreenBtn = document.getElementById('wakeScreenBtn');
        this.stopServiceBtn = document.getElementById('stopServiceBtn');
        this.restartServiceBtn = document.getElementById('restartServiceBtn');
    }

    bindEvents() {
        // 内容管理事件
        this.switchContentBtn.addEventListener('click', () => this.switchContent());
        
        // 调度管理事件
        this.updateScheduleBtn.addEventListener('click', () => this.updateSchedule());
        this.enableScheduleBtn.addEventListener('click', () => this.toggleSchedule(true));
        this.disableScheduleBtn.addEventListener('click', () => this.toggleSchedule(false));
        
        // 服务控制事件
        this.restartKioskBtn.addEventListener('click', () => this.restartKiosk());
        this.wakeScreenBtn.addEventListener('click', () => this.wakeScreen());
        this.stopServiceBtn.addEventListener('click', () => this.stopService());
        this.restartServiceBtn.addEventListener('click', () => this.restartService());
    }

    async loadInitialData() {
        await this.fetchStatus();
        await this.loadContentList();
    }

    async fetchStatus() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/status`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            
            this.updateConnectionStatus(true);
            this.updateSystemStatus(data.system);
            this.updateKioskStatus(data.kiosk);
            this.updateScheduleStatus(data.schedule);
            
            return data;
        } catch (error) {
            console.error('获取状态失败:', error);
            this.updateConnectionStatus(false);
            this.showMessage(`获取状态失败: ${error.message}`, 'error');
        }
    }

    updateConnectionStatus(connected) {
        if (connected) {
            this.connectionStatusDot.classList.add('connected');
            this.connectionStatusText.textContent = '已连接';
        } else {
            this.connectionStatusDot.classList.remove('connected');
            this.connectionStatusText.textContent = '连接失败';
        }
    }

    updateSystemStatus(systemData) {
        if (systemData) {
            // 更新CPU使用率
            const cpuPercent = systemData.cpu_percent || 0;
            this.cpuPercentEl.textContent = `${cpuPercent.toFixed(1)}%`;
            this.cpuBarEl.style.width = `${Math.min(cpuPercent, 100)}%`;

            // 更新内存使用率
            const memoryPercent = systemData.memory_percent || 0;
            this.memoryPercentEl.textContent = `${memoryPercent.toFixed(1)}%`;
            this.memoryBarEl.style.width = `${Math.min(memoryPercent, 100)}%`;

            // 更新磁盘使用率
            const diskPercent = systemData.disk_percent || 0;
            this.diskPercentEl.textContent = `${diskPercent.toFixed(1)}%`;
            this.diskBarEl.style.width = `${Math.min(diskPercent, 100)}%`;
        }
    }

    updateKioskStatus(kioskData) {
        if (kioskData) {
            const isRunning = kioskData.is_running;
            this.kioskStatusEl.textContent = isRunning ? '运行中' : '已停止';
            this.kioskStatusEl.style.color = isRunning ? '#28a745' : '#dc3545';
            
            const currentUrl = kioskData.current_url || '无';
            this.kioskUrlEl.textContent = `URL: ${currentUrl}`;
        }
    }

    updateScheduleStatus(scheduleData) {
        if (scheduleData) {
            const currentIndex = scheduleData.current_index !== undefined ? scheduleData.current_index : -1;
            const totalItems = scheduleData.total_items || 0;
            const nextSwitchIn = scheduleData.next_switch_in !== undefined ? scheduleData.next_switch_in : 0;
            const currentContent = scheduleData.current_content || '无';

            if (currentIndex >= 0 && totalItems > 0) {
                this.scheduleStatusEl.textContent = `第${currentIndex + 1}/${totalItems}项`;
                this.scheduleDetailEl.textContent = `剩余: ${nextSwitchIn}秒, 内容: ${currentContent}`;
            } else {
                this.scheduleStatusEl.textContent = '未启用';
                this.scheduleDetailEl.textContent = '内容: 无';
            }
        }
    }

    async loadContentList() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/status`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            
            if (data.config && data.config.content_list) {
                this.populateContentSelect(data.config.content_list);
            }
        } catch (error) {
            console.error('加载内容列表失败:', error);
        }
    }

    populateContentSelect(contentList) {
        // 清空现有选项
        this.contentSelectEl.innerHTML = '<option value="">选择内容...</option>';
        
        // 添加新选项
        contentList.forEach((item, index) => {
            const option = document.createElement('option');
            option.value = item;
            // 显示文件名而不是完整路径
            const fileName = item.split('/').pop() || item;
            option.textContent = fileName;
            this.contentSelectEl.appendChild(option);
        });
    }

    async switchContent() {
        const selectedValue = this.contentSelectEl.value;
        if (!selectedValue) {
            this.showMessage('请选择要切换的内容', 'error');
            return;
        }

        this.showLoading(this.switchContentBtn);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/content/switch`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ file_path: selectedValue })
            });

            const result = await response.json();
            
            if (response.ok) {
                this.showMessage(result.message || '内容切换成功', 'success');
                // 刷新状态
                setTimeout(() => this.fetchStatus(), 1000);
            } else {
                throw new Error(result.detail || '切换失败');
            }
        } catch (error) {
            console.error('切换内容失败:', error);
            this.showMessage(`切换内容失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.switchContentBtn);
        }
    }

    async updateSchedule() {
        const duration = parseInt(this.displayDurationEl.value);
        if (isNaN(duration) || duration < 10) {
            this.showMessage('显示时长至少为10秒', 'error');
            return;
        }

        this.showLoading(this.updateScheduleBtn);

        try {
            // 获取当前内容列表
            const response = await fetch(`${this.apiBaseUrl}/api/status`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            const contentList = data.config?.content_list || [];

            // 使用新的配置更新API
            const response2 = await fetch(`${this.apiBaseUrl}/api/config/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    content_list: contentList,
                    display_duration: duration
                })
            });

            const result = await response2.json();

            if (response2.ok) {
                // 显示需要重启服务的消息
                this.showMessage(result.message || '配置已更新，需要重启服务才能生效', 'success');

                // 询问用户是否立即重启服务
                if (confirm('配置已更新，需要重启服务才能生效。是否立即重启？')) {
                    await this.restartService();
                }
            } else {
                throw new Error(result.detail || '更新失败');
            }
        } catch (error) {
            console.error('更新配置失败:', error);
            this.showMessage(`更新配置失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.updateScheduleBtn);
        }
    }

    async toggleSchedule(enable) {
        this.showLoading(enable ? this.enableScheduleBtn : this.disableScheduleBtn);

        try {
            const endpoint = enable ? `${this.apiBaseUrl}/api/schedule/enable` : `${this.apiBaseUrl}/api/schedule/disable`;
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const result = await response.json();

            if (response.ok) {
                this.showMessage(result.message || `调度已${enable ? '启用' : '禁用'}`, 'success');
                // 刷新状态
                setTimeout(() => this.fetchStatus(), 1000);
            } else {
                throw new Error(result.detail || `调度${enable ? '启用' : '禁用'}失败`);
            }
        } catch (error) {
            console.error(`调度${enable ? '启用' : '禁用'}失败:`, error);
            this.showMessage(`调度${enable ? '启用' : '禁用'}失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(enable ? this.enableScheduleBtn : this.disableScheduleBtn);
        }
    }

    async restartKiosk() {
        if (!confirm('确定要重启Kiosk浏览器吗？')) {
            return;
        }

        this.showLoading(this.restartKioskBtn);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/kiosk/restart`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const result = await response.json();
            
            if (response.ok) {
                this.showMessage(result.message || 'Kiosk重启成功', 'success');
                // 刷新状态
                setTimeout(() => this.fetchStatus(), 1000);
            } else {
                throw new Error(result.detail || '重启失败');
            }
        } catch (error) {
            console.error('重启Kiosk失败:', error);
            this.showMessage(`重启Kiosk失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.restartKioskBtn);
        }
    }

    async wakeScreen() {
        this.showLoading(this.wakeScreenBtn);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/screen/wake`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const result = await response.json();
            
            if (response.ok) {
                this.showMessage(result.message || '屏幕唤醒指令已发送', 'success');
            } else {
                throw new Error(result.detail || '唤醒失败');
            }
        } catch (error) {
            console.error('唤醒屏幕失败:', error);
            this.showMessage(`唤醒屏幕失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.wakeScreenBtn);
        }
    }

    async stopService() {
        if (!confirm('确定要停止服务吗？这将关闭Kiosk浏览器并停止所有功能。')) {
            return;
        }

        this.showLoading(this.stopServiceBtn);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/service/stop`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const result = await response.json();
            
            if (response.ok) {
                this.showMessage(result.message || '服务已停止', 'success');
                // 刷新状态
                setTimeout(() => this.fetchStatus(), 1000);
            } else {
                throw new Error(result.detail || '停止失败');
            }
        } catch (error) {
            console.error('停止服务失败:', error);
            this.showMessage(`停止服务失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.stopServiceBtn);
        }
    }

    async restartService() {
        if (!confirm('确定要重启整个服务吗？这将重新启动所有组件。')) {
            return;
        }

        this.showLoading(this.restartServiceBtn);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/service/restart`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const result = await response.json();
            
            if (response.ok) {
                this.showMessage(result.message || '服务重启成功', 'success');
                // 刷新状态
                setTimeout(() => this.fetchStatus(), 2000);
            } else {
                throw new Error(result.detail || '重启失败');
            }
        } catch (error) {
            console.error('重启服务失败:', error);
            this.showMessage(`重启服务失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.restartServiceBtn);
        }
    }

    startAutoRefresh() {
        // 停止任何现有的自动刷新
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
        
        // 每10秒刷新一次状态
        this.refreshInterval = setInterval(() => {
            this.fetchStatus();
        }, 10000);
    }

    showLoading(button) {
        const originalText = button.textContent;
        button.innerHTML = '<span class="loading"></span> 处理中...';
        button.disabled = true;
        button.dataset.originalText = originalText;
    }

    hideLoading(button) {
        button.innerHTML = button.dataset.originalText || button.textContent;
        button.disabled = false;
    }

    showMessage(message, type = 'info') {
        // 移除现有的消息框
        const existingMessage = document.querySelector('.message');
        if (existingMessage) {
            existingMessage.remove();
        }

        // 创建新的消息框
        const messageEl = document.createElement('div');
        messageEl.className = `message ${type}`;
        messageEl.textContent = message;

        // 插入到header之后
        const header = document.querySelector('header');
        header.parentNode.insertBefore(messageEl, header.nextSibling);

        // 3秒后自动隐藏
        setTimeout(() => {
            if (messageEl.parentNode) {
                messageEl.remove();
            }
        }, 3000);
    }
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    new KioskDashboard();
});