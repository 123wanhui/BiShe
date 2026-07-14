    <script>
    // 显示【指定订单】的编辑表单
        function showEditForm(orderId) {
           //第一步：把页面上【所有】的编辑表单 全部隐藏
            document.querySelectorAll('.edit-form-row').forEach(row => {
                row.style.display = 'none';
            });
             // 第二步：找到【你当前点击的这个订单】对应的编辑表单
            const formRow = document.getElementById('edit-form-' + orderId);
             // 如果找到这个表单，就把它显示出来
            if (formRow) {
                formRow.style.display = 'table-row';
            }
        }
      // 函数2：隐藏【指定订单】的编辑表单
        function hideEditForm(orderId) {
        // 找到当前订单的编辑表单
            const formRow = document.getElementById('edit-form-' + orderId);
            // 如果找到，就隐藏
            if (formRow) {
                formRow.style.display = 'none';
            }
        }
    </script>