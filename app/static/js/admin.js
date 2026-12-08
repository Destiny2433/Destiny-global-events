function decodeKey(s) {
  const p = '='.repeat((4 - (s.length % 4)) % 4);
  const b = atob((s + p).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from([...b].map((c) => c.charCodeAt(0)));
}

const btn = document.getElementById('enable-push');
const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

async function syncPushButtonState() {
  if (!btn || !('serviceWorker' in navigator) || !('PushManager' in window)) return;
  try {
    const reg = await navigator.serviceWorker.getRegistration('/service-worker.js');
    if (!reg) return;
    const existing = await reg.pushManager.getSubscription();
    if (existing && Notification.permission === 'granted') {
      btn.textContent = 'Phone alerts enabled';
    }
  } catch (_) {}
}

syncPushButtonState();

if (btn) {
  btn.addEventListener('click', async () => {
    try {
      if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
        throw Error('Push notifications are not supported in this browser.');
      }
      if (!window.DG_PUSH_PUBLIC_KEY) {
        throw Error('Push alerts are not configured yet. Add VAPID keys to the server environment.');
      }
      if ((await Notification.requestPermission()) !== 'granted') {
        throw Error('Notification permission was not granted.');
      }
      const reg = await navigator.serviceWorker.register('/service-worker.js');
      await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: decodeKey(window.DG_PUSH_PUBLIC_KEY),
      });
      const r = await fetch('/admin/push-subscription', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken,
        },
        body: JSON.stringify(sub),
      });
      if (r.redirected || !r.ok) {
        const data = await r.json().catch(() => ({}));
        throw Error(data.error || 'Could not save this device subscription.');
      }
      btn.textContent = 'Phone alerts enabled';
      btn.disabled = true;
      alert('Phone alerts enabled on this device.');
    } catch (e) {
      alert(e.message);
    }
  });
}

document.querySelectorAll('[data-copy]').forEach((el) => {
  el.addEventListener('click', async () => {
    const val = el.getAttribute('data-copy');
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      const old = el.textContent;
      el.textContent = 'Copied!';
      setTimeout(() => {
        el.textContent = old;
      }, 1600);
    } catch (_) {
      alert(`Reference: ${val}`);
    }
  });
});
