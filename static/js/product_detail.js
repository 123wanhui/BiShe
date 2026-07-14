// 确保所有函数和变量都在全局作用域中，以便 HTML 中的 onclick 可以调用

// 更新价格
function updatePrice() {
    let extraPrice = 0;
    if (window.selectedSpecs) {
        for (let price of Object.values(window.selectedSpecs)) {
            extraPrice += parseFloat(price) || 0;
        }
    }
    
    const finalPrice = (window.basePrice + extraPrice) * (window.currentQuantity || 1);
    document.getElementById('displayPrice').textContent = finalPrice.toFixed(2);
    document.getElementById('totalPrice').textContent = '¥' + finalPrice.toFixed(2);
}

// 选择规格（全局函数），规格大份小分只能选择一个，规格名称对应的价格，重新计算总价
//参数：element=点击的规格元素, specName=规格名称, price=规格加价
window.selectSpec = function(element, specName, price) {
     //1. 定位当前规格所属的分组（比如：小份、大份)
    const group = element.closest('.spec-group');
    //2. 清空当前分组内所有规格的「选中高亮样式」
    group.querySelectorAll('.spec-option').forEach(opt => {
        opt.classList.remove('selected');
    });
    //3. 为当前点击的规格添加「选中高亮样式」
    element.classList.add('selected');
    //  4. 将选中的规格名称、对应加价，存入全局对象
    window.selectedSpecs[specName] = price;
     // 5. 调用价格更新函数，重新计算并渲染页面商品总价
    updatePrice();
};

// 改变购买数量（全局函数），固定到1-99之间
//参数 delta：数量变化值（+1 代表增加，-1 代表减少）
window.changeQuantity = function(delta) {
    // 1. 计算最新数量：初始默认1件，加上增减值
    window.currentQuantity = (window.currentQuantity || 1) + delta;
    // 2. 数量下限限制：最小购买数量为1，不允许≤0
    if (window.currentQuantity < 1) window.currentQuantity = 1;
    // 3. 数量上限限制：最大购买数量为99，防止超额购买
    if (window.currentQuantity > 99) window.currentQuantity = 99;
    // 4. 更新页面上的数量展示文本
    document.getElementById('quantityDisplay').textContent = window.currentQuantity;
    // 5. 禁用/启用减号按钮：数量≤1时，无法再减少
    document.getElementById('decreaseBtn').disabled = window.currentQuantity <= 1;
    // 6. 禁用/启用加号按钮：数量≥99时，无法再增加
    document.getElementById('increaseBtn').disabled = window.currentQuantity >= 99;
    // 7. 刷新商品总价（数量变化，总价格同步更新）
    updatePrice();
};

// 添加到购物车（全局函数），把规格、购买数量的带上，跳转到处理加入购物车的后台地址
window.addToCart = function(el) {
    try {
         //1、选用地址
        //优先用点击的按钮=el，找不到就自动找页面上的加购按钮.add-cart-btn
        const btn = el || document.querySelector('.add-cart-btn');
        //找到加入购物车按钮和按钮的数据，生成【加入购物车后台网址】，找不到，返回为空
        const btnUrl = btn && btn.dataset ? btn.dataset.addToCartUrl : null;
        //优先用全局地址，全局没有就用按钮上的地址
        const addUrl = window.addToCartUrl || btnUrl;
        //2、没有地址，购物车加入失败
        if (!addUrl) {
            console.error('addToCartUrl is not defined on window or data-add-to-cart-url.');
            alert('加入购物车失败，请刷新页面重试');
            return;
        }
        //3、把规格、购买数量的带上，跳转到处理加入购物车的后台地址
        //有规格用规格，没选规格就用空对象，把规格变成纯文字字符串
        const specsJson = JSON.stringify(window.selectedSpecs || {});
        //选择数量，没有数量默认为1件
        const qty = window.currentQuantity || 1;
        //拼接「完整的加购网址」，加购后台地址？把规格传给后端（specs=${...}），
        //把数量传给后端（quantity=${...}）给文字加密，防止乱码（encodeURIComponent(...））
        const url = `${addUrl}?specs=${encodeURIComponent(specsJson)}&quantity=${encodeURIComponent(qty)}`;
        //跳转的完整地址进行测试
        console.log('Redirecting to:', url);
        //执行重定向（跳转），让浏览器直接访问url对应的地址
        window.location.href = url;
    } catch (error) {
        console.error('Error in addToCart:', error);
        alert('加入购物车时发生脚本错误，请查看控制台');
    }
};

// 收藏功能（全局函数）
//参数：productId = 当前商品的编号
window.toggleFavoriteDetail = function(productId) {
    // 1. 阻止事件冒泡和默认跳转行为，避免页面乱动
    if (event) {
        event.stopPropagation();//阻止元素的默认行为，浏览器给标签自带的默认动作（如 <a> 跳转、表单提交、按钮默认刷新等）
        event.preventDefault();//阻止事件冒泡，防止点击收藏按钮后，事件传递到页面其他元素，引发误操作（如页面跳转、弹窗）
    }
    // // 2. 获取收藏按钮、图标元素，判断当前是否已收藏
    // 点击事件?拿到当前被点击的按钮：查找页面的收藏按钮
    const element = event ? event.currentTarget : document.querySelector('.favorite-btn-detail');
    //找到收藏按钮内部的 <i> 标签（爱心图标）
    const icon = element.querySelector('i');
    // 判断商品当前的收藏状态 fas已收藏，far未收藏
    const isFavorited = icon.classList.contains('fas');
    //3.如果当前是【已收藏】状态 → 切换为【未收藏】
    if (isFavorited) {
        //移除图标「实心爱心」的样式类
        icon.classList.remove('fas');
         //给图标添加「空心爱心」的样式类
        icon.classList.add('far');
         // 移除收藏按钮的高亮选中样式
        element.classList.remove('favorited');
    } else {
        icon.classList.remove('far');
        icon.classList.add('fas');
        element.classList.add('favorited');
    }

    // 4. 异步发送请求到后端，执行收藏/取消收藏操作
     //发起异步网络请求（Fetch API），调用后端收藏接口
    fetch(window.toggleFavoriteUrl, {
        method: 'POST',
         // 请求头：告知后端，本次发送的数据格式是 JSON
        headers: {'Content-Type': 'application/json'},
        // 跨域凭证：携带本站的登录状态（Cookie/Session），让后端识别当前用户
        credentials: 'same-origin'
    }).then(response => {
         // 5. 处理后端返回的JSON数据
        if (response.headers.get('content-type') && response.headers.get('content-type').includes('application/json')) {
         // 解析后端返回的 JSON 数据
            return response.json().then(data => {
              // 判断：后端返回 操作成功
                if (data.success) {
                    // 根据状态打印日志：收藏成功 / 取消收藏成功
                    if (data.favorited) {
                        console.log('商品已添加到收藏');
                    } else {
                        console.log('商品已从收藏中移除');
                    }
                }
                // 后端返回 操作失败
                 else {
                  // 恢复收藏按钮的原始样式（撤销之前的UI切换）
                    if (isFavorited) {
                        icon.classList.remove('far');
                        icon.classList.add('fas');
                        element.classList.add('favorited');
                    } else {
                        icon.classList.remove('fas');
                        icon.classList.add('far');
                        element.classList.remove('favorited');
                    }
                    // 判断：后端提示 需要登录
                    if (data.need_login) {
                        if (confirm('请先登录才能收藏商品，是否前往登录页面？')) {
                            window.location.href = window.loginPageUrl;
                        }
                    }
                     // 其他失败原因，弹出错误提示
                    else {
                        alert(data.message || '操作失败，请重试');
                    }
                }
            });
        }
         // 6. 后端返回的 不是JSON格式（如重定向、页面报错）
        else {
            // 判断：未登录 或 被后端重定向
            if (response.status === 401 || response.redirected) {
             // 恢复按钮原始UI样式
                if (isFavorited) {
                    icon.classList.remove('far');
                    icon.classList.add('fas');
                    element.classList.add('favorited');
                } else {
                    icon.classList.remove('fas');
                    icon.classList.add('far');
                    element.classList.remove('favorited');
                }
                 // 弹窗提示登录并跳转
                if (confirm('请先登录才能收藏商品，是否前往登录页面？')) {
                    window.location.href = response.url || window.loginPageUrl;
                }
            }
             // 后端接口响应异常（500错误等）
            else if (!response.ok) {
               // 恢复按钮原始UI样式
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
    })
    // 7. 捕获 网络错误（断网、请求超时、接口不可用）
    .catch(error => {
       // 打印错误日志（开发者调试用）
        console.error('Error:', error);
         // 恢复按钮原始UI样式
        if (isFavorited) {
            icon.classList.remove('far');
            icon.classList.add('fas');
            element.classList.add('favorited');
        } else {
            icon.classList.remove('fas');
            icon.classList.add('far');
            element.classList.remove('favorited');
        }
         // 提示用户网络异常
        alert('操作失败，请检查网络连接');
    });
};

// 页面初始化函数
window.initializeProductPage = function(config) {
    // 从配置对象中设置全局变量
    window.basePrice = parseFloat(config.basePrice) || 0;
    window.productId = config.productId;
    window.isLoggedIn = config.isLoggedIn;
    window.loginPageUrl = config.loginPageUrl;
    window.addToCartUrl = config.addToCartUrl;
    window.toggleFavoriteUrl = config.toggleFavoriteUrl;
    window.currentQuantity = 1;
    window.selectedSpecs = {};

    console.log('Page initialized with config:', config);

    // 初始化规格
    document.querySelectorAll('.spec-option').forEach(option => {
        if (option.classList.contains('selected')) {
            const specName = option.getAttribute('data-spec');
            const price = parseFloat(option.getAttribute('data-price'));
            window.selectedSpecs[specName] = price;
        }
    });

    if (document.getElementById('decreaseBtn')) {
        document.getElementById('decreaseBtn').disabled = true;
    }
    
    updatePrice();
};
