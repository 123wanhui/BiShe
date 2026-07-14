document.addEventListener('DOMContentLoaded', function() {
    // 更新选中的地址信息
    function updateSelectedAddress() {
        try {
            const selectedRadio = document.querySelector('input[name="address_id"]:checked');
            if (selectedRadio) {
                const addressItem = selectedRadio.closest('.address-item');
                const nameSpan = addressItem.querySelector('span');
                const phoneText = nameSpan ? (nameSpan.nextSibling && nameSpan.nextSibling.textContent ? nameSpan.nextSibling.textContent.trim() : '') : '';
                const fullAddrNode = addressItem.querySelector('div[style*="color: #4b5563"]');
                const receiverName = nameSpan ? nameSpan.textContent.trim() : '';
                const fullAddress = fullAddrNode ? fullAddrNode.textContent.trim() : '';
                const hidden = document.getElementById('selectedAddress');
                if (hidden) {
                    hidden.value = `${receiverName} ${phoneText} ${fullAddress}`.trim();
                }
            }
        } catch (err) {
            console.error('更新地址信息失败', err);
        }
    }
    
    // 监听地址选择变化
    document.querySelectorAll('input[name="address_id"]').forEach(radio => {
        radio.addEventListener('change', function() {
            // 更新所有地址项的样式
            document.querySelectorAll('.address-item').forEach(item => {
                item.style.borderColor = '#e5e7eb';
                item.style.background = 'white';
            });
            
            // 高亮选中的地址
            const selectedItem = this.closest('.address-item');
            selectedItem.style.borderColor = '#667eea';
            selectedItem.style.background = '#f0f4ff';
            
            updateSelectedAddress();
        });
    });
    
    // 初始化选中地址
    updateSelectedAddress();
    
    // 立即下单按钮点击事件
    // 1. 找到页面上的【提交订单】按钮
    const submitOrderBtn = document.getElementById('submitOrderBtn');
    // 如果按钮存在，就给它绑定点击事件
    if (submitOrderBtn) {
     // 监听按钮的点击动作
        submitOrderBtn.addEventListener('click', function(e) {
         // 阻止按钮默认的跳转行为（防止页面乱跳）
            e.preventDefault();
            // 找到结账的表单（存放地址、购物车数据的表单）
            const form = document.getElementById('checkoutForm');
             // 如果表单找不到，提示错误
            if (!form) {
                alert('表单不存在，请刷新页面重试');
                return;
            }
        // 校验：必须选中一个收货地址（单选框）
            const selectedAddress = document.querySelector('input[name="address_id"]:checked');
            // 没选地址 → 弹出提示，不让提交
            if (!selectedAddress) {
                alert('请选择收货地址');
                return;
            }
             // 调用函数：更新页面上显示的「选中的收货地址」
            updateSelectedAddress();

           // 弹出确认框：问用户「确定提交订单并支付吗？」
           // 点「确定」才继续，点「取消」就终止操作
            if (confirm('确认提交订单并支付吗？')) {
                // 禁用按钮防止重复提交
                submitOrderBtn.disabled = true;
                  // 按钮文字变成「正在提交...」+ 加载动画
                submitOrderBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 正在提交...';
                // 提交表单 → 把地址、购物车数据发给后端的 checkout 接口
                form.submit();
            }
        });
    }
    
    // 表单提交前验证（作为备用）
    const checkoutForm = document.getElementById('checkoutForm');
    if (checkoutForm) {
        checkoutForm.addEventListener('submit', function(e) {
            const selectedAddress = document.querySelector('input[name="address_id"]:checked');
            if (!selectedAddress) {
                e.preventDefault();
                alert('请选择收货地址');
                return false;
            }
            updateSelectedAddress();
            
            // 如果按钮没有被禁用，说明可能是直接提交（不是通过按钮点击）
            const submitBtn = document.getElementById('submitOrderBtn');
            if (submitBtn && !submitBtn.disabled) {
                // 显示确认对话框
                if (!confirm('确认提交订单并支付吗？')) {
                    e.preventDefault();
                    return false;
                }
                // 禁用按钮防止重复提交
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 正在提交...';
            }
            
            return true;
        });
    }


    //购物车加减数量的「实时控制器」，点击 +/- → 通知后端改数量 → 前端自动刷新：数量、小计、总价、优惠、购物车角标
    //1. 找到所有加减按钮，监听点击
    document.querySelectorAll('.btn-quantity-adjust').forEach(button => {
        button.addEventListener('click', function() {
            const action = this.dataset.action;// 获取是「加」还是「减」
            const row = this.closest('tr'); // 找到当前点击的商品行
            const cartKey = row.dataset.cartKey;// 拿到商品的唯一标识：cart_key（商品ID_规格）
            
            // 使用cart_key而不是product_id
            // 构建URL：由于Blueprint没有url_prefix，直接使用路径
            //向后端发请求：修改购物车数量
            const url = `/${action}_cart_item/${encodeURIComponent(cartKey)}`;
            fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest' // Common practice for AJAX
                }
            })
            .then(response => response.json())

             //后端返回结果后，更新页面（核心！）
            .then(data => {
                if (data.success) {
                     // 1. 如果数量减到0,自动移除商品行
                    if (data.item_removed) {
                        row.remove();
                    } else {
                       // 2. 否则 → 更新当前商品的数量、小计价格（单价 × 数量）
                        row.querySelector('.item-quantity').textContent = data.new_quantity;
                        row.querySelector('.item-total').textContent = `¥${data.item_total.toFixed(2)}`;
                    }

                  // 3. 自动重新算：购物车总价格、优惠（满1000打7.5折）
                    const originalTotal = data.cart_total_price || 0; // 商品总价
                    const discountThreshold = data.discount_threshold || 1000.0;// 满1000元优惠
                    const discountRate = data.discount_rate || 0.75; // 7.5折
                    const discountAmount = data.discount_amount || 0; // 优惠减免的钱
                    const finalPrice = data.final_price || originalTotal;// 最终应付钱
                    const hasDiscount = data.has_discount || false;  // 是否满足优惠
                    
                     // 更新页面上的「商品总价」
                    document.getElementById('cart-subtotal').textContent = `¥${originalTotal.toFixed(2)}`;
                    
                    // Update discount info row
                    let discountRow = document.querySelector('.summary-row.discount-info');
                    const discountInfoRow = document.querySelector('.summary-row[style*="color: #10b981"]');
                    const discountHintRow = document.querySelector('.summary-row[style*="color: #6b7280"]');
                    
                    if (hasDiscount) {
                        // Show discount row, hide hint row
                        if (discountHintRow) discountHintRow.style.display = 'none';
                        if (discountInfoRow) {
                            discountInfoRow.style.display = 'flex';
                            discountInfoRow.querySelector('span:last-child').innerHTML = `<span style="color: #ef4444;">-¥${discountAmount.toFixed(2)}</span>`;
                        }
                    } else {
                        // Hide discount row, show hint row
                        if (discountInfoRow) discountInfoRow.style.display = 'none';
                        if (discountHintRow) {
                            discountHintRow.style.display = 'flex';
                            const remaining = discountThreshold - originalTotal;
                            discountHintRow.querySelector('span:last-child').textContent = `还差 ¥${remaining.toFixed(2)}`;
                        }
                    }
                    
                    // Update total price
                    const totalElement = document.getElementById('cart-total');
                    if (hasDiscount) {
                        totalElement.innerHTML = `
                            <span style="text-decoration: line-through; color: #9ca3af; font-size: 16px; margin-right: 8px;">¥${originalTotal.toFixed(2)}</span>
                            ¥${finalPrice.toFixed(2)}
                        `;
                        totalElement.style.cssText = 'color: #ff4d4f; font-size: 20px; font-weight: 800;';
                    } else {
                        totalElement.textContent = `¥${finalPrice.toFixed(2)}`;
                        totalElement.style.cssText = 'color: #ff4d4f; font-size: 20px; font-weight: 800;';
                    }
                    
                    // Update header cart count
                    const cartCountSpan = document.querySelector('.cart-count');
                    if (data.cart_total_quantity > 0) {
                        if (cartCountSpan) {
                            cartCountSpan.textContent = data.cart_total_quantity;
                        } else {
                            // If the span didn't exist, create it
                            const cartIcon = document.querySelector('.cart-icon');
                            const newSpan = document.createElement('span');
                            newSpan.className = 'cart-count';
                            newSpan.textContent = data.cart_total_quantity;
                            cartIcon.appendChild(newSpan);
                        }
                    } else {
                        // Remove the count if cart is empty
                        if (cartCountSpan) {
                            cartCountSpan.remove();
                        }
                        // Optionally, show the 'empty cart' view
                        if (document.querySelectorAll('tbody tr').length === 0) {
                            location.reload(); // Easiest way to show empty cart template
                        }
                    }
                } else {
                    alert('更新失败，请稍后再试。');
                }
            })
            .catch(error => console.error('Error:', error));
        });
    });
});

