const menuBtn = document.querySelector('.menu');
const nav = document.querySelector('nav');
if (menuBtn && nav) {
  menuBtn.addEventListener('click', () => nav.classList.toggle('open'));
}

const yearEl = document.getElementById('year');
if (yearEl) {
  yearEl.textContent = new Date().getFullYear();
}

const reducedMotion =
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// Scroll progress bar
const progressBar = document.getElementById('scroll-progress');
if (progressBar) {
  const updateProgress = () => {
    const doc = document.documentElement;
    const total = doc.scrollHeight - doc.clientHeight;
    const pct = total > 0 ? Math.min(100, (window.scrollY / total) * 100) : 0;
    progressBar.style.width = `${pct}%`;
  };
  window.addEventListener('scroll', updateProgress, { passive: true });
  updateProgress();
}

// Stagger sibling reveal elements automatically
document.querySelectorAll('.cards, .steps, .portfolio-grid, .faq-list').forEach((group) => {
  group.querySelectorAll('.reveal').forEach((el, idx) => {
    el.style.setProperty('--d', `${Math.min(idx, 6) * 75}ms`);
  });
});

// Scroll-triggered animations (fade-up, zoom-in, zoom-out, slide-left, slide-right)
const revealEls = document.querySelectorAll('.reveal');
if (reducedMotion || !('IntersectionObserver' in window)) {
  revealEls.forEach((el) => el.classList.add('visible'));
} else {
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12 }
  );
  revealEls.forEach((el) => observer.observe(el));
}

// Auto-type / typewriter effect
document.querySelectorAll('[data-typewriter]').forEach((el) => {
  let words = [];
  try {
    words = JSON.parse(el.getAttribute('data-typewriter') || '[]');
  } catch (_) {
    words = [];
  }
  if (!words.length || reducedMotion) return;

  let wordIdx = 0;
  let charIdx = words[0].length;
  let deleting = true;

  const tick = () => {
    const current = words[wordIdx];
    if (deleting) {
      charIdx -= 1;
      el.textContent = current.slice(0, charIdx);
      if (charIdx <= 0) {
        deleting = false;
        wordIdx = (wordIdx + 1) % words.length;
        setTimeout(tick, 350);
        return;
      }
      setTimeout(tick, 38);
    } else {
      charIdx += 1;
      el.textContent = current.slice(0, charIdx);
      if (charIdx >= current.length) {
        deleting = true;
        setTimeout(tick, 2000);
        return;
      }
      setTimeout(tick, 68);
    }
  };

  setTimeout(tick, 2200);
});

// FAQ accordion
document.querySelectorAll('.faq-q').forEach((btn) => {
  btn.addEventListener('click', () => {
    const item = btn.closest('.faq-item');
    const panel = item?.querySelector('.faq-a');
    if (!item || !panel) return;
    const willOpen = !item.classList.contains('open');

    document.querySelectorAll('.faq-item.open').forEach((openItem) => {
      if (openItem !== item) {
        openItem.classList.remove('open');
        const openPanel = openItem.querySelector('.faq-a');
        if (openPanel) openPanel.style.maxHeight = null;
        openItem.querySelector('.faq-q')?.setAttribute('aria-expanded', 'false');
      }
    });

    item.classList.toggle('open', willOpen);
    btn.setAttribute('aria-expanded', String(willOpen));
    panel.style.maxHeight = willOpen ? `${panel.scrollHeight}px` : null;
  });
});

// Portfolio category filter pills
document.querySelectorAll('[data-filter]').forEach((pill) => {
  pill.addEventListener('click', () => {
    const target = pill.getAttribute('data-filter');
    document.querySelectorAll('[data-filter]').forEach((p) => p.classList.remove('active'));
    pill.classList.add('active');
    document.querySelectorAll('[data-category]').forEach((card) => {
      const cat = card.getAttribute('data-category');
      const show = target === 'all' || cat === target;
      card.classList.toggle('is-hidden', !show);
    });
  });
});
