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

        // 内容编排元素
        this.globalDisplayDurationEl = document.getElementById('globalDisplayDuration');
        this.editContentBtn = document.getElementById('editContentBtn');
        this.updateContentBtn = document.getElementById('updateContentBtn');
        this.addContentRowBtn = document.getElementById('addContentRowBtn');
        this.contentTableBody = document.getElementById('contentTableBody');

        // 控制按钮
        this.restartKioskBtn = document.getElementById('restartKioskBtn');
        this.wakeScreenBtn = document.getElementById('wakeScreenBtn');
        this.stopServiceBtn = document.getElementById('stopServiceBtn');
        this.restartServiceBtn = document.getElementById('restartServiceBtn');
    }

    bindEvents() {
        // 内容编排事件
        this.editContentBtn.addEventListener('click', () => this.toggleEditContent());
        this.updateContentBtn.addEventListener('click', () => this.updateContentConfig());
        this.addContentRowBtn.addEventListener('click', () => this.addContentRow());

        // 服务控制事件
        this.restartKioskBtn.addEventListener('click', () => this.restartKiosk());
        this.wakeScreenBtn.addEventListener('click', () => this.wakeScreen());
        this.stopServiceBtn.addEventListener('click', () => this.stopService());
        this.restartServiceBtn.addEventListener('click', () => this.restartService());
    }

    async loadInitialData() {
        await this.fetchStatus();
        await this.loadContentConfig();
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

    async loadContentConfig() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/status`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();

            if (data.config) {
                // 设置全局默认显示时长
                if (data.config.display_duration) {
                    this.globalDisplayDurationEl.value = data.config.display_duration;
                }

                // 填充内容表格
                if (data.config.content_list) {
                    this.populateContentTable(data.config.content_list, data.config.display_duration || 60);
                }
            }
        } catch (error) {
            console.error('加载内容配置失败:', error);
        }
    }

    populateContentTable(contentList, defaultDuration) {
        // 清空现有行
        this.contentTableBody.innerHTML = '';

        // 添加新行
        contentList.forEach((item, index) => {
            this.addRowToTable(item, defaultDuration);
        });
    }

    addRowToTable(filePath = '', duration = 60) {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><input type="text" class="editable" value="${filePath}" placeholder="输入文件路径"></td>
            <td><input type="number" class="editable" value="${duration}" min="5" max="3600"></td>
            <td class="action-cell">
                <button class="btn btn-danger remove-row-btn">删除</button>
            </td>
        `;
        this.contentTableBody.appendChild(row);

        // 绑定删除按钮事件
        const removeBtn = row.querySelector('.remove-row-btn');
        removeBtn.addEventListener('click', () => {
            if (this.contentTableBody.children.length > 1) {
                this.contentTableBody.removeChild(row);
            } else {
                this.showMessage('至少需要保留一行内容配置', 'error');
            }
        });
    }

    toggleEditContent() {
        // 切换编辑模式
        document.body.classList.toggle('edit-mode');
        const isEditing = document.body.classList.contains('edit-mode');

        if (isEditing) {
            this.editContentBtn.textContent = '取消编辑';
            this.showMessage('已进入编辑模式，可以修改内容文件路径和播放时间', 'success');
        } else {
            this.editContentBtn.textContent = '编辑内容';
            this.showMessage('已退出编辑模式', 'info');
        }
    }

    addContentRow() {
        // 添加新的内容行
        this.addRowToTable('', this.globalDisplayDurationEl.value || 60);
        this.showMessage('已添加新的内容行', 'success');
    }

    async updateContentConfig() {
        // 获取表格中的所有数据
        const contentRows = Array.from(this.contentTableBody.querySelectorAll('tr'));
        const contentList = [];
        const contentDurations = [];

        for (const row of contentRows) {
            const inputs = row.querySelectorAll('input');
            const filePath = inputs[0].value.trim();
            const duration = parseInt(inputs[1].value) || parseInt(this.globalDisplayDurationEl.value) || 60;

            if (filePath) {
                contentList.push(filePath);
                contentDurations.push(duration);
            }
        }

        if (contentList.length === 0) {
            this.showMessage('至少需要配置一项内容', 'error');
            return;
        }

        this.showLoading(this.updateContentBtn);

        try {
            // 使用配置更新API来更新yaml文件
            const response = await fetch(`${this.apiBaseUrl}/api/config/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    content_list: contentList,
                    content_durations: contentDurations,
                    display_duration: parseInt(this.globalDisplayDurationEl.value) || 60
                })
            });

            const result = await response.json();

            if (response.ok) {
                this.showMessage(result.message || '内容配置已更新到YAML文件，请重启服务以应用更改', 'success');
            } else {
                throw new Error(result.detail || '更新失败');
            }
        } catch (error) {
            console.error('更新内容配置失败:', error);
            this.showMessage(`更新内容配置失败: ${error.message}`, 'error');
        } finally {
            this.hideLoading(this.updateContentBtn);
        }
    }

    async notifyFrontendUpdate() {
        try {
            // 前端会定期检查更新，不需要额外的通知
            // 我们只需确保配置已更新即可
            console.log('通知前端播放器检查更新...');
        } catch (error) {
            console.warn('通知前端更新时出现错误:', error);
        }
    }

    // 移除旧的updateSchedule函数，因为功能已整合到内容编排中

    // 移除旧的调度控制函数，因为功能已整合到内容编排中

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