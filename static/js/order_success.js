// 切换评价表单显示
// 函数作用：切换【指定商品】的评价表单 显示/隐藏（开关效果）
// productId：商品ID，用来区分不同商品的评价表单
function toggleReviewForm(productId) {
   // 1. 根据商品ID，找到对应的评价表单元素（reviewForm1001、reviewForm1002...
    const form = document.getElementById('reviewForm' + productId);
      // 2. 切换表单的active样式类：有则隐藏，无则显示（由CSS控制显示效果）
    form.classList.toggle('active');
}

// 选择评分：点击星星评分时，点亮对应星级，并保存分数
function selectRating(rating, productId) {
    // 1. 找到当前商品的星星评分容器
    const selector = document.getElementById('ratingSelector' + productId);
     // 2. 获取评分容器里的所有5个星星元素
    const stars = selector.querySelectorAll('.rating-star');
     // 3. 找到存储评分的隐藏输入框（提交评价时传给后端）
    const input = document.getElementById('ratingInput' + productId);
     // 4. 把用户选择的分数，赋值给隐藏输入框
    input.value = rating;
      // 5. 遍历所有星星，逐个判断是否需要点亮
    stars.forEach((star, index) => {
     // 获取当前星星自带的分数（1-5）
        const starRating = parseInt(star.getAttribute('data-rating'));
         // 获取星星里面的图标元素（i标签）
        const icon = star.querySelector('i');
        // 判断：如果当前星星的分数 ≤ 用户选的分数 → 点亮
        if (starRating <= rating) {
          // 给星星添加激活样式
            star.classList.add('active');
               // 切换为实心星星（fas = 实心）
            icon.classList.remove('far');
            icon.classList.add('fas');
        } else {
            star.classList.remove('active');
            icon.classList.remove('fas');
            icon.classList.add('far');
        }
    });
}

// 提交评价
function submitReview(event, productId) {
    const rating = document.getElementById('ratingInput' + productId).value;
    if (!rating) {
        alert('请选择评分');
        event.preventDefault();
        return false;
    }
    return true;
}

// 页面加载时初始化评分显示
document.addEventListener('DOMContentLoaded', function() {
    // 为所有评价表单初始化5星评分
    document.querySelectorAll('[id^="ratingSelector"]').forEach(selector => {
        const productId = selector.id.replace('ratingSelector', '');
        selectRating(5, productId);
    });
});

