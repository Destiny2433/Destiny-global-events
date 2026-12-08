self.addEventListener('push', (e) => {
  let d = {};
  try {
    d = e.data ? e.data.json() : {};
  } catch (_) {}
  e.waitUntil(
    self.registration.showNotification(d.title || 'Destiny Global Admin', {
      body: d.body || 'You have a new website message.',
      icon: '/static/images/icon-192.png',
      badge: '/static/images/icon-192.png',
      data: { url: d.url || '/admin/messages' },
    })
  );
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const u = e.notification.data?.url || '/admin/messages';
  e.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((cs) => {
      for (const c of cs) {
        if ('focus' in c) {
          c.navigate(u);
          return c.focus();
        }
      }
      return clients.openWindow(u);
    })
  );
});
