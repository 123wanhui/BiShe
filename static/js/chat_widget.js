/**
 * AI 智能客服聊天组件 — JavaScript
 * 使用 IIFE 自执行模式，避免全局命名空间污染
 * 依赖后端注入的 window.chatContext 和 window.chatApiUrl 全局变量
 */
(function () {
    'use strict';

    // ==================== 从全局变量读取配置 ====================
    var chatContext = window.chatContext || { page: 'home' };
    var chatApiUrl = window.chatApiUrl || '/ai/chat';

    // ==================== 状态 ====================
    var isOpen = false;
    var isWaiting = false;   // 是否正在等待 AI 回复

    // ==================== 快捷问题 ====================
    function getQuickQuestions() {
        // 根据所在页面返回不同的快捷问题
        if (chatContext.page === 'product_detail' && chatContext.product_name) {
            return [
                '"' + chatContext.product_name + '" 有什么特点？',
                '有什么优惠活动吗？',
                '如何下单和支付？',
                '配送需要多长时间？'
            ];
        }
        return [
            '有什么推荐的商品吗？',
            '有什么优惠活动吗？',
            '如何下单和支付？',
            '配送需要多长时间？'
        ];
    }

    // ==================== 创建 DOM 元素 ====================
    function createWidget() {
        var body = document.body;

        // -- 浮动按钮 --
        var btn = document.createElement('button');
        btn.className = 'chat-widget-btn';
        btn.id = 'chatWidgetBtn';
        btn.innerHTML = '<i class="fas fa-robot"></i>';
        btn.title = 'AI智能客服';
        btn.addEventListener('click', toggleChat);
        body.appendChild(btn);

        // -- 聊天面板 --
        var panel = document.createElement('div');
        panel.className = 'chat-panel';
        panel.id = 'chatPanel';

        // 头部
        var header = document.createElement('div');
        header.className = 'chat-header';
        header.innerHTML =
            '<div class="chat-header-left">' +
                '<div class="chat-header-icon"><i class="fas fa-robot"></i></div>' +
                '<div>' +
                    '<div class="chat-header-title">AI 智能客服</div>' +
                    '<div class="chat-header-subtitle">SnackUp 美食助手</div>' +
                '</div>' +
            '</div>' +
            '<div class="chat-header-actions">' +
                '<button class="chat-header-btn" id="chatClearBtn" title="清空对话"><i class="fas fa-trash-alt"></i></button>' +
                '<button class="chat-header-btn" id="chatCloseBtn" title="关闭"><i class="fas fa-times"></i></button>' +
            '</div>';
        panel.appendChild(header);

        // 消息区域
        var messages = document.createElement('div');
        messages.className = 'chat-messages';
        messages.id = 'chatMessages';
        // 初始欢迎消息
        var welcome = document.createElement('div');
        welcome.className = 'chat-welcome';
        welcome.id = 'chatWelcome';
        welcome.innerHTML =
            '<div class="chat-welcome-icon"><i class="fas fa-robot"></i></div>' +
            '<div class="chat-welcome-text">' +
                '你好！我是 SnackUp 平台的 AI 智能客服小助手 👋<br>' +
                '我可以帮你了解商品信息、推荐美食、解答下单和配送等问题。<br>' +
                '直接输入问题或点击下方的快捷提问开始吧！' +
            '</div>';
        messages.appendChild(welcome);

        // 打字指示器
        var typing = document.createElement('div');
        typing.className = 'typing-indicator';
        typing.id = 'chatTyping';
        typing.innerHTML =
            '<div class="typing-dot"></div>' +
            '<div class="typing-dot"></div>' +
            '<div class="typing-dot"></div>';
        messages.appendChild(typing);

        panel.appendChild(messages);

        // 快捷问题区
        var quickDiv = document.createElement('div');
        quickDiv.className = 'chat-quick-questions';
        quickDiv.id = 'chatQuickQuestions';
        var questions = getQuickQuestions();
        for (var i = 0; i < questions.length; i++) {
            var qBtn = document.createElement('button');
            qBtn.className = 'chat-quick-btn';
            qBtn.textContent = questions[i];
            qBtn.addEventListener('click', function (e) {
                askQuickQuestion(e.target.textContent);
            });
            quickDiv.appendChild(qBtn);
        }
        panel.appendChild(quickDiv);

        // 输入区
        var inputArea = document.createElement('div');
        inputArea.className = 'chat-input-area';
        inputArea.innerHTML =
            '<input type="text" class="chat-input" id="chatInput" ' +
                'placeholder="输入你的问题..." maxlength="500" autocomplete="off">' +
            '<button class="chat-send-btn" id="chatSendBtn" title="发送">' +
                '<i class="fas fa-paper-plane"></i>' +
            '</button>';
        panel.appendChild(inputArea);

        body.appendChild(panel);

        // -- 绑定事件 --
        document.getElementById('chatCloseBtn').addEventListener('click', toggleChat);
        document.getElementById('chatClearBtn').addEventListener('click', clearHistory);
        document.getElementById('chatSendBtn').addEventListener('click', sendMessage);
        document.getElementById('chatInput').addEventListener('keydown', function (e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        // 点击面板外关闭（点击遮罩逻辑在 toggleChat 里通过 document.click 实现）
        document.addEventListener('click', function (e) {
            if (isOpen) {
                var panelEl = document.getElementById('chatPanel');
                var btnEl = document.getElementById('chatWidgetBtn');
                if (panelEl && btnEl && !panelEl.contains(e.target) && !btnEl.contains(e.target)) {
                    toggleChat();
                }
            }
        });
    }

    // ==================== 开关面板 ====================
    function toggleChat() {
        isOpen = !isOpen;
        var panel = document.getElementById('chatPanel');
        if (panel) {
            if (isOpen) {
                panel.classList.add('open');
                // 自动聚焦输入框
                setTimeout(function () {
                    var input = document.getElementById('chatInput');
                    if (input) input.focus();
                }, 300);
            } else {
                panel.classList.remove('open');
            }
        }
    }

    // ==================== 发送消息 ====================
    function sendMessage() {
        if (isWaiting) return;

        var input = document.getElementById('chatInput');
        if (!input) return;

        var message = input.value.trim();
        if (!message) return;

        // 隐藏欢迎消息
        var welcome = document.getElementById('chatWelcome');
        if (welcome) welcome.style.display = 'none';

        // 添加用户消息到界面
        appendMessage('user', message);
        input.value = '';
        input.focus();

        // 显示打字动画
        showTyping();
        isWaiting = true;

        // 禁用发送按钮
        var sendBtn = document.getElementById('chatSendBtn');
        if (sendBtn) sendBtn.disabled = true;

        // 调用后端 API
        fetch(chatApiUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin',
            body: JSON.stringify({
                message: message,
                context: chatContext
            })
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error('HTTP ' + response.status);
                }
                return response.json();
            })
            .then(function (data) {
                hideTyping();
                isWaiting = false;
                if (sendBtn) sendBtn.disabled = false;

                if (data.success) {
                    console.log('[AI客服] 回复成功, 注入商品数:', data.debug_catalog_count || 0);
                    appendMessage('ai', data.reply);
                } else {
                    appendMessage('ai', '抱歉，AI助手暂时无法回复：' + (data.error || '未知错误'));
                }
            })
            .catch(function (error) {
                hideTyping();
                isWaiting = false;
                if (sendBtn) sendBtn.disabled = false;

                if (error.message && error.message.indexOf('HTTP 503') !== -1) {
                    appendMessage('ai', '⚠️ AI客服功能尚未配置，请联系管理员设置 DeepSeek API 密钥。');
                } else if (error.message && error.message.indexOf('HTTP 502') !== -1) {
                    appendMessage('ai', '⚠️ AI服务暂时不可用，请稍后再试。');
                } else {
                    appendMessage('ai', '⚠️ 网络连接失败，请检查网络后重试。');
                }
            });
    }

    // ==================== 添加消息到界面 ====================
    function appendMessage(role, text) {
        var messages = document.getElementById('chatMessages');
        if (!messages) return;

        var bubble = document.createElement('div');
        bubble.className = 'chat-bubble ' + role;
        // 使用 textContent 防 XSS
        bubble.textContent = text;
        messages.appendChild(bubble);

        // 滚动到底部
        messages.scrollTop = messages.scrollHeight;
    }

    // ==================== 快捷提问 ====================
    function askQuickQuestion(question) {
        var input = document.getElementById('chatInput');
        if (input) {
            input.value = question;
            sendMessage();
        }
    }

    // ==================== 打字动画 ====================
    function showTyping() {
        var typing = document.getElementById('chatTyping');
        if (typing) typing.classList.add('show');
        // 滚动到底部
        var messages = document.getElementById('chatMessages');
        if (messages) messages.scrollTop = messages.scrollHeight;
    }

    function hideTyping() {
        var typing = document.getElementById('chatTyping');
        if (typing) typing.classList.remove('show');
    }

    // ==================== 清空历史 ====================
    function clearHistory() {
        if (!confirm('确定要清空当前对话记录吗？')) return;

        fetch('/ai/clear_history', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin'
        })
            .then(function () {
                // 清空界面消息（保留欢迎消息和 typing 指示器）
                var messages = document.getElementById('chatMessages');
                if (messages) {
                    var bubbles = messages.querySelectorAll('.chat-bubble');
                    for (var i = 0; i < bubbles.length; i++) {
                        bubbles[i].remove();
                    }
                }
                // 恢复欢迎消息
                var welcome = document.getElementById('chatWelcome');
                if (welcome) welcome.style.display = '';
            })
            .catch(function () {
                // 静默失败
            });
    }

    // ==================== 初始化 ====================
    document.addEventListener('DOMContentLoaded', function () {
        createWidget();
    });

})();
