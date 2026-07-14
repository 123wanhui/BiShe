// 显示【编辑/拒绝表单】的函数
function showEditForm(id) {
    // 第一步：先把页面上所有正在显示的表单全部隐藏掉
    // 避免同时出现多个表单，页面混乱
    document.querySelectorAll('.edit-form-row').forEach(form => {
        form.style.display = 'none';
    });
    // 第二步：找到传入id对应的那个表单，让它显示出来
    document.getElementById('edit-form-' + id).style.display = 'table-row';
}
  // 第二步：找到传入id对应的那个表单，让它显示出来
function hideEditForm(id) {
   // 找到传入id对应的表单，直接隐藏
    document.getElementById('edit-form-' + id).style.display = 'none';
}

// ====================== AI商品描述生成器 ======================
document.addEventListener('DOMContentLoaded', function() {
    const generateBtn = document.getElementById('generate_desc_btn');
    const productNameInput = document.getElementById('produce_name');
    const keywordsInput = document.getElementById('keywords');
    const descriptionTextarea = document.getElementById('produce_description');
    const categorySelect = document.getElementById('category_id');
    const aiStatus = document.getElementById('ai_status');

    // 检查元素是否存在（只在增加餐品页面存在）
    if (!generateBtn) return;

    // 点击"AI生成描述"按钮
    generateBtn.addEventListener('click', async function() {
        const productName = productNameInput.value.trim();

        // 验证商品名称
        if (!productName) {
            alert('请先输入商品名称');
            productNameInput.focus();
            return;
        }

        // 显示加载状态
        generateBtn.disabled = true;
        aiStatus.style.display = 'inline';

        // 处理关键词
        const keywordsValue = keywordsInput.value.trim();
        let keywords = [];
        if (keywordsValue) {
            // 支持逗号分隔的关键词
            keywords = keywordsValue.split(/[,，]/).map(k => k.trim()).filter(k => k);
        }

        // 获取分类名称
        const categoryName = categorySelect.options[categorySelect.selectedIndex]?.text || '';
        const isValidCategory = categoryName && categoryName !== '请选择分类';

        try {
            // 调用后端API
            const response = await fetch('/ai/generate_description', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    product_name: productName,
                    keywords: keywords,
                    category: isValidCategory ? categoryName : ''
                })
            });

            const result = await response.json();

            if (result.success) {
                // 成功：填充生成的描述
                descriptionTextarea.value = result.description;
                // 清空关键词（可选）
                // keywordsInput.value = '';
            } else {
                // 失败：显示错误信息
                alert('生成描述失败：' + (result.error || '未知错误'));
            }
        } catch (error) {
            console.error('AI生成描述出错：', error);
            alert('网络错误，请稍后重试');
        } finally {
            // 恢复按钮状态
            generateBtn.disabled = false;
            aiStatus.style.display = 'none';
        }
    });
});

