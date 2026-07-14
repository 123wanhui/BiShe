// 显示【添加地址】的弹窗
function showAddModal() {
   // 1. 把弹窗的标题改成：添加地址
    document.getElementById('modalTitle').textContent = '添加地址';
   // 2. 设置表单的提交地址：提交后调用【添加地址】的后端接口
    document.getElementById('addressForm').action = addAddressUrl;
    // 3. 清空表单里所有的输入框（姓名、电话、地址等全清空）
    document.getElementById('addressForm').reset();
    // 4. 清空「编辑地址ID」（因为是添加新地址，不是修改旧地址）
    document.getElementById('editAddressId').value = '';
   // 5. 关键：判断用户是不是从【购物车页面】跳过来的
    const urlParams = new URLSearchParams(window.location.search);
    const fromCart = urlParams.get('from') === 'cart';
    // 6. 设置保存后跳回哪里：
    // 从购物车来 → 跳回购物车；否则 → 跳回地址管理页
    document.getElementById('redirectTo').value = fromCart ? 'cart' : 'addresses_page';
   // 7. 显示弹窗（给弹窗加上 active 样式，弹窗就弹出来了）
    document.getElementById('addressModal').classList.add('active');
}

// 函数：打开【编辑地址】弹窗，点击编辑按钮 → 弹窗自动填好原来的地址信息 → 直接修改 → 保存
// 括号里的是参数：从地址卡片传过来的 地址ID、收货人、电话、省、市、区、街道、详细地址、是否默认
function showEditModal(addressId, name, phone, province, city, district, street, detail, isDefault) {
   // 1. 把弹窗标题改成：编辑地址（区分添加地址）
    document.getElementById('modalTitle').textContent = '编辑地址';
    // 2. 设置表单提交的接口，告诉后端：要修改的是这个addressId的地址
    document.getElementById('addressForm').action = editAddressUrl.replace('0', addressId);
   // 3. 把地址ID存入隐藏输入框，后端知道改哪个地址
    document.getElementById('editAddressId').value = addressId;
    // 4. 自动把【原来的收货人姓名】填到输入框里
    document.getElementById('receiverName').value = name;
      // 5. 自动把【原来的联系电话】填到输入框里
    document.getElementById('receiverPhone').value = phone;
     // 6. 自动填充省、市、区（没有就填空）
    document.getElementById('province').value = province || '';
    document.getElementById('city').value = city || '';
    document.getElementById('district').value = district || '';
    document.getElementById('street').value = street;
      // 8. 自动填充详细地址（没有就填空）
    document.getElementById('detailAddress').value = detail || '';
     // 9. 自动勾选/取消「设为默认地址」：原来默认就打勾，不是就不
    document.getElementById('isDefault').checked = isDefault === 1;
      // 10. 显示弹窗（让编辑弹窗出现在屏幕上）
    document.getElementById('addressModal').classList.add('active');
}
// 1. 关闭地址弹窗
function closeModal() {
    document.getElementById('addressModal').classList.remove('active');
}

// 2. 点击弹窗外部的灰色区域，自动关闭弹窗
document.getElementById('addressModal').addEventListener('click', function(e) {
    if (e.target === this) {
        closeModal();
    }
});

// 3. 选择地址后，跳回购物车页面
function selectAddress(addressId) {
    // 检查是否从购物车页面跳转过来
    const urlParams = new URLSearchParams(window.location.search);
    const fromCart = urlParams.get('from') === 'cart';
    
    if (fromCart) {
        // 跳转回购物车页面
        window.location.href = cartUrl;
    } else {
        // 如果没有购物车上下文，也跳转到购物车页面
        window.location.href = cartUrl;
    }
}

