/* ═══════════════ SCRIPT.JS ═══════════════ */

// ─── Navbar scroll & mobile toggle ───
const navbar = document.getElementById('navbar');
const navToggle = document.getElementById('navToggle');
const navLinks = document.getElementById('navLinks');

window.addEventListener('scroll', () => {
  navbar.classList.toggle('scrolled', window.scrollY > 30);
});

if (navToggle && navLinks) {
  navToggle.addEventListener('click', () => {
    const open = navLinks.classList.toggle('open');
    navToggle.setAttribute('aria-expanded', String(open));
  });
  navLinks.querySelectorAll('a').forEach(a =>
    a.addEventListener('click', () => {
      navLinks.classList.remove('open');
      navToggle.setAttribute('aria-expanded', 'false');
    })
  );
}

// ─── Typing animation ───
const typingEl = document.getElementById('typingText');
const words = ['Ayush Saini', 'a Developer', 'a Problem Solver', 'a Builder'];
let wordIdx = 0, charIdx = 0, deleting = false;

function typeLoop() {
  const word = words[wordIdx];
  if (!deleting) {
    typingEl.textContent = word.slice(0, ++charIdx);
    if (charIdx === word.length) {
      setTimeout(() => { deleting = true; typeLoop(); }, 1800);
      return;
    }
  } else {
    typingEl.textContent = word.slice(0, --charIdx);
    if (charIdx === 0) {
      deleting = false;
      wordIdx = (wordIdx + 1) % words.length;
    }
  }
  setTimeout(typeLoop, deleting ? 40 : 90);
}
typeLoop();

// ─── Particle canvas (bokeh dots matching reference) ───
const canvas = document.getElementById('particleCanvas');
if (canvas) {
  const ctx = canvas.getContext('2d');
  const palette = ['#00ff88', '#ff6b35', '#3b82f6', '#fbbf24', '#a855f7'];
  let particles = [];
  let W, H;

  function resize() {
    W = canvas.width = canvas.offsetWidth;
    H = canvas.height = canvas.offsetHeight;
    const count = Math.min(90, Math.max(40, Math.floor((W * H) / 12000)));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 2.4 + 1,
      vx: (Math.random() - 0.5) * 0.28,
      vy: (Math.random() - 0.5) * 0.28,
      a: Math.random() * 0.55 + 0.2,
      c: palette[Math.floor(Math.random() * palette.length)],
    }));
  }

  function draw() {
    ctx.clearRect(0, 0, W, H);
    for (const p of particles) {
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0) p.x = W; if (p.x > W) p.x = 0;
      if (p.y < 0) p.y = H; if (p.y > H) p.y = 0;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = p.c;
      ctx.globalAlpha = p.a;
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    requestAnimationFrame(draw);
  }

  resize(); draw();
  window.addEventListener('resize', resize);
}

// ─── Skill bars animate on scroll ───
const skillBars = document.querySelectorAll('.sb-fill');
const observerOptions = { threshold: 0.3 };

const observer = new IntersectionObserver((entries) => {
  entries.forEach(e => {
    if (e.isIntersecting) {
      e.target.style.width = e.target.style.width; // trigger reflow
      observer.unobserve(e.target);
    }
  });
}, observerOptions);

skillBars.forEach(bar => {
  const w = bar.style.width;
  bar.style.width = '0';
  const obs = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting) {
      bar.style.width = w;
      obs.unobserve(bar);
    }
  }, { threshold: 0.2 });
  obs.observe(bar);
});

// ─── Fade-in on scroll ───
const fadeEls = document.querySelectorAll('.tl-item, .project-card, .ach-stat-card, .cert-item, .skill-group');
const fadeObs = new IntersectionObserver((entries) => {
  entries.forEach(e => {
    if (e.isIntersecting) {
      e.target.style.opacity = '1';
      e.target.style.transform = 'translateY(0)';
      fadeObs.unobserve(e.target);
    }
  });
}, { threshold: 0.15 });

fadeEls.forEach(el => {
  el.style.opacity = '0';
  el.style.transform = 'translateY(18px)';
  el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
  fadeObs.observe(el);
});

// ─── Copy email & toast ───
const copyBtn = document.getElementById('copyEmailBtn');
const toast = document.getElementById('toast');
let toastTimer;

function showToast(msg) {
  if (!toast) return;
  toast.textContent = msg;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2600);
}

if (copyBtn) {
  copyBtn.addEventListener('click', async () => {
    const email = copyBtn.dataset.email;
    try {
      await navigator.clipboard.writeText(email);
      showToast('✓ Copied ' + email);
    } catch {
      showToast('Email: ' + email);
    }
  });
}

// ─── Active nav link highlight on scroll ───
const sections = document.querySelectorAll('section[id]');
window.addEventListener('scroll', () => {
  const scrollY = window.scrollY + 100;
  sections.forEach(section => {
    const top = section.offsetTop;
    const height = section.offsetHeight;
    const id = section.getAttribute('id');
    const link = document.querySelector('.nav-links a[href="#' + id + '"]');
    if (link) {
      if (scrollY >= top && scrollY < top + height) {
        link.style.color = '#00ff88';
      } else {
        link.style.color = '';
      }
    }
  });
});
