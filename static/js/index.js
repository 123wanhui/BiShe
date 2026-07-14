function toggleFavorite(element, productId) {
    // 阻止事件冒泡，防止触发父元素的点击事件
    if (event) {
        event.stopPropagation();
        event.preventDefault();
    }
    
    // First, optimistic UI update for instant feedback
    const icon = element.querySelector('i');
    const isFavorited = icon.classList.contains('fas');

    if (isFavorited) {
        icon.classList.remove('fas');
        icon.classList.add('far');
        element.classList.remove('favorited');
    } else {
        icon.classList.remove('far');
        icon.classList.add('fas');
        element.classList.add('favorited');
    }

    // Then, send request to the server
    fetch(`/toggle_favorite/${productId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        credentials: 'same-origin'
    }).then(response => {
        // 处理JSON响应
        if (response.headers.get('content-type') && response.headers.get('content-type').includes('application/json')) {
            return response.json().then(data => {
                if (data.success) {
                    // 收藏成功，不跳转页面
                    console.log(data.favorited ? '商品已添加到收藏' : '商品已从收藏中移除');
                } else {
                    // 操作失败，恢复UI状态
                    if (isFavorited) {
                        icon.classList.remove('far');
                        icon.classList.add('fas');
                        element.classList.add('favorited');
                    } else {
                        icon.classList.remove('fas');
                        icon.classList.add('far');
                        element.classList.remove('favorited');
                    }
                    // 如果需要登录，提示用户
                    if (data.need_login) {
                        if (confirm('请先登录才能收藏商品，是否前往登录页面？')) {
                            window.location.href = '/login';
                        }
                    } else {
                        alert(data.message || '操作失败，请重试');
                    }
                }
            });
        } else {
            // 如果不是JSON响应（可能是重定向），检查状态码
            if (response.status === 401 || response.redirected) {
                // 需要登录，恢复UI状态
                if (isFavorited) {
                    icon.classList.remove('far');
                    icon.classList.add('fas');
                    element.classList.add('favorited');
                } else {
                    icon.classList.remove('fas');
                    icon.classList.add('far');
                    element.classList.remove('favorited');
                }
                if (confirm('请先登录才能收藏商品，是否前往登录页面？')) {
                    window.location.href = response.url || '/login';
                }
            } else if (!response.ok) {
                // 其他错误，恢复UI状态
                if (isFavorited) {
                    icon.classList.remove('far');
                    icon.classList.add('fas');
                    element.classList.add('favorited');
                } else {
                    icon.classList.remove('fas');
                    icon.classList.add('far');
                    element.classList.remove('favorited');
                }
                alert('操作失败，请重试');
            }
        }
    }).catch(error => {
        console.error('Error:', error);
        // 发生错误，恢复UI状态
        if (isFavorited) {
            icon.classList.remove('far');
            icon.classList.add('fas');
            element.classList.add('favorited');
        } else {
            icon.classList.remove('fas');
            icon.classList.add('far');
            element.classList.remove('favorited');
        }
        alert('操作失败，请检查网络连接');
    });
    
    return false; // 防止链接默认行为
}

