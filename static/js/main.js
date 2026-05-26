/* =========================================================
   NEWAWEAR — Main JavaScript
   Handles: AJAX add-to-cart, toast notifications, UI polish
   ========================================================= */

// ── Toast notification ───────────────────────────────────
function showToast(message, type = 'success', duration = 3200) {
  let toast = document.getElementById('nw-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'nw-toast';
    document.body.appendChild(toast);
  }
  toast.className = `show ${type}`;
  toast.textContent = message;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => {
    toast.style.opacity = '0';
    setTimeout(() => { toast.className = ''; toast.style.opacity = ''; }, 300);
  }, duration);
}

// ── Cart badge bounce animation ──────────────────────────
function updateCartBadge(count) {
  const badge = document.getElementById('cart-badge');
  if (!badge) return;
  badge.textContent = count;
  badge.classList.add('bump');
  setTimeout(() => badge.classList.remove('bump'), 300);
}

// ── Add to Cart (AJAX) ───────────────────────────────────
function addToCart(productId, quantity = 1) {
  fetch('/cart/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify({ product_id: productId, quantity: quantity })
  })
  .then(async res => {
    const data = await res.json();
    if (res.status === 401) {
      showToast('Please log in to add items to your cart.', 'warning');
      setTimeout(() => { window.location.href = '/login'; }, 1200);
      return;
    }
    if (data.success) {
      showToast(data.message, 'success');
      updateCartBadge(data.cart_count);
    } else {
      showToast(data.message || 'Could not add to cart.', 'danger');
    }
  })
  .catch(() => showToast('Network error. Please try again.', 'danger'));
}

// ── Bind all "Add to Cart" buttons on product listing pages ─
document.addEventListener('DOMContentLoaded', () => {
  // Product card buttons (listings)
  document.querySelectorAll('.add-to-cart-btn, .nw-btn-cart[data-product-id]').forEach(btn => {
    if (btn.disabled) return;
    btn.addEventListener('click', e => {
      e.preventDefault();
      const pid = parseInt(btn.dataset.productId);
      if (!pid) return;
      addToCart(pid, 1);

      // Micro-interaction: brief scale
      btn.style.transform = 'scale(.95)';
      setTimeout(() => btn.style.transform = '', 150);
    });
  });

  // Auto-dismiss flash alerts after 4s
  document.querySelectorAll('.nw-alert').forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 4000);
  });

  // Smooth scroll for anchor links
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', e => {
      const target = document.querySelector(anchor.getAttribute('href'));
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Lazy-load images with fade-in
  if ('IntersectionObserver' in window) {
    const imgObserver = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.style.opacity = '1';
          imgObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.1 });

    document.querySelectorAll('.nw-card-img, .nw-product-img').forEach(img => {
      img.style.opacity = '0';
      img.style.transition = 'opacity 0.4s ease';
      if (img.complete) {
        img.style.opacity = '1';
      } else {
        img.addEventListener('load', () => img.style.opacity = '1');
        img.addEventListener('error', () => img.style.opacity = '1');
        imgObserver.observe(img);
      }
    });
  }

  // Staggered card reveal on scroll
  if ('IntersectionObserver' in window) {
    const cardObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry, i) => {
        if (entry.isIntersecting) {
          setTimeout(() => {
            entry.target.style.opacity = '1';
            entry.target.style.transform = 'translateY(0)';
          }, i * 60);
          cardObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });

    document.querySelectorAll('.nw-card').forEach(card => {
      card.style.opacity = '0';
      card.style.transform = 'translateY(20px)';
      card.style.transition = 'opacity 0.45s ease, transform 0.45s ease';
      cardObserver.observe(card);
    });
  }
});
