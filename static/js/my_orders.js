let currentProductId = null;

function showReviewModal(productId, productName, orderId) {
    currentProductId = productId;
    document.getElementById('reviewProductName').textContent = productName;
    document.getElementById('reviewForm').action = '/add_review/' + productId;
    // 添加订单ID隐藏字段
    let orderIdInput = document.getElementById('reviewOrderId');
    if (!orderIdInput) {
        orderIdInput = document.createElement('input');
        orderIdInput.type = 'hidden';
        orderIdInput.name = 'order_id';
        orderIdInput.id = 'reviewOrderId';
        document.getElementById('reviewForm').appendChild(orderIdInput);
    }
    orderIdInput.value = orderId;
    document.getElementById('reviewModal').style.display = 'flex';
    selectModalRating(5); // 默认5星
}

function closeReviewModal() {
    document.getElementById('reviewModal').style.display = 'none';
    document.getElementById('modalComment').value = '';
    currentProductId = null;
}

function selectModalRating(rating) {
    document.getElementById('modalRatingInput').value = rating;
    const stars = document.querySelectorAll('#modalRatingSelector .rating-star');
    stars.forEach((star, index) => {
        const starRating = parseInt(star.getAttribute('data-rating'));
        const icon = star.querySelector('i');
        if (starRating <= rating) {
            icon.classList.remove('far');
            icon.classList.add('fas');
            star.style.color = '#fbbf24';
        } else {
            icon.classList.remove('fas');
            icon.classList.add('far');
            star.style.color = '#e5e7eb';
        }
    });
}

function submitReviewForm(event) {
    const rating = document.getElementById('modalRatingInput').value;
    if (!rating) {
        alert('请选择评分');
        event.preventDefault();
        return false;
    }
    return true;
}

// 点击弹窗外部关闭
document.getElementById('reviewModal').addEventListener('click', function(e) {
    if (e.target === this) {
        closeReviewModal();
    }
});

