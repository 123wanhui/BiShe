// ===================== 第一部分：首页轮播图功能 =====================
// 当前显示的轮播图索引（默认第1张，索引从0开始）
let currentSlide = 0;
// 获取页面上所有的轮播图片元素
const slides = document.querySelectorAll('.carousel-slide');
// 获取轮播图下方的小圆点指示器
const dots = document.querySelectorAll('.carousel-dot');
// 轮播图的总数量
const totalSlides = slides.length;
// 存储自动轮播的定时器
let autoPlayInterval;

// 核心函数：显示指定索引的轮播图
function showSlide(n) {
   // 先隐藏所有轮播图、清除所有小圆点的高亮样式
    slides.forEach(slide => slide.classList.remove('active'));
    dots.forEach(dot => dot.classList.remove('active'));

     // 先隐藏所有轮播图、清除所有小圆点的高亮样式
    if (n >= totalSlides) {
        currentSlide = 0;
    } else if (n < 0) {
        currentSlide = totalSlides - 1;
    } else {
        currentSlide = n;
    }
     // 显示当前轮播图，点亮对应小圆点
    slides[currentSlide].classList.add('active');
    dots[currentSlide].classList.add('active');
}
// 切换轮播图（上一张/下一张）
function changeSlide(n) {
    showSlide(currentSlide + n);
}
// 点击小圆点，直接跳转到对应轮播图
function goToSlide(n) {
    showSlide(n);
}

// 自动播放轮播图（每隔2秒切换一次）
function startAutoPlay() {
    autoPlayInterval = setInterval(() => {
        changeSlide(1);
    }, 2000); // 每2秒切换一次
}

// 启动自动轮播
startAutoPlay();

// 优化体验：页面最小化/切换标签页时，暂停轮播；切回来继续播放
const carousel = document.querySelector('.carousel-container');
if (carousel) {
    carousel.addEventListener('mouseenter', () => {
        clearInterval(autoPlayInterval);
    });

    carousel.addEventListener('mouseleave', () => {
        startAutoPlay();
    });
}

// 添加页面可见性检测，页面隐藏时暂停轮播
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        clearInterval(autoPlayInterval);
    } else {
        startAutoPlay();
    }
});


// ===================== 第二部分：菜品交互功能 =====================
// 点击菜品卡片：跳转到菜品详情页
// 用到了你之前定义的全局变量 productDetailUrl
function handleProductClick(productId) {
    window.location.href = productDetailUrl.replace('0', productId);
}

// 核心功能：点击收藏/取消收藏（首页菜品爱心按钮）
function toggleFavoriteHome(element, productId) {
    // 阻止事件冒泡，防止触发父元素的点击事件
    if (event) {
        event.stopPropagation();
        event.preventDefault();
    }

     // 获取收藏的爱心图标
    const icon = element.querySelector('i');
     // 判断当前是否已收藏（fas=实心已收藏，far=空心未收藏）
    const isFavorited = icon.classList.contains('fas');

      // 【乐观更新】：先立刻切换爱心样式，提升用户体验
    if (isFavorited) {
        icon.classList.remove('fas');
        icon.classList.add('far');
        element.classList.remove('favorited');
    } else {
        icon.classList.remove('far');
        icon.classList.add('fas');
        element.classList.add('favorited');
    }

  // 发送请求给后端：执行收藏/取消收藏操作
    fetch(`/toggle_favorite/${productId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        credentials: 'same-origin'  // 携带用户登录状态
    }).then(response => {
          // 处理后端返回的结果
        if (response.headers.get('content-type') && response.headers.get('content-type').includes('application/json')) {
            return response.json().then(data => {
                if (data.success) {
                     // 收藏/取消成功，控制台打印日志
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
                     // 操作失败，恢复爱心样式
                    // 如果未登录，弹出提示：是否跳转到登录页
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

