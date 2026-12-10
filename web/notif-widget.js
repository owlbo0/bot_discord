(function () {
  'use strict';

  const POLL_INTERVAL_MS = 60000;

  const MEGAPHONE_SVG =
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M18.5 3.6c-.45-.23-1-.16-1.38.18C14.7 5.95 11.75 7.2 8.4 7.2H6a3 3 0 0 0-3 3v2.6a3 3 0 0 0 2.5 2.96l.85 3.64A1.5 1.5 0 0 0 7.81 20.5h1.52a1.5 1.5 0 0 0 1.45-1.88l-.68-2.67c2.92.25 5.44 1.45 7.02 2.86.38.34.93.41 1.38.18.46-.23.75-.7.75-1.22V4.82c0-.52-.29-.99-.75-1.22ZM8.9 18.7H8l-.62-2.65h.9l.62 2.65ZM21 9.25a.75.75 0 0 0-.75.75v3a.75.75 0 0 0 1.5 0v-3a.75.75 0 0 0-.75-.75Z"/>' +
    '</svg>';

  const KIND_ICONS = {
    goal:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.3 2.3 4.7-5.1"/></svg>',
    streak:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M13 2 4 14h7l-1 8 10-12h-7l0-8Z"/></svg>',
    note:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>',
    study:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    pomo:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 1.5M9 2h6M12 2v3"/></svg>',
    record:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 21a7 7 0 0 0 7-7c0-3.5-3.5-8.2-6.2-11.2a1 1 0 0 0-1.6 0C8.5 5.8 5 10.5 5 14a7 7 0 0 0 7 7Z"/></svg>',
    done:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M20 6 9 17l-5-5"/></svg>',
  };

  function getAuthToken() {
    try {
      return new URLSearchParams(location.search).get('token') || '';
    } catch (_) {
      return '';
    }
  }

  function apiUrl(path) {
    const tok = getAuthToken();
    return tok ? path + '?token=' + encodeURIComponent(tok) : path;
  }

  function mount() {
    if (document.querySelector('.xy-notif-fab')) return;

    const fab = document.createElement('button');
    fab.type = 'button';
    fab.className = 'xy-notif-fab';
    fab.setAttribute('aria-label', 'Thông báo hoàn thành');
    fab.setAttribute('aria-expanded', 'false');
    fab.title = 'Thông báo việc đã xong';
    fab.innerHTML = MEGAPHONE_SVG + '<span class="xy-notif-badge" hidden>0</span>';

    const panel = document.createElement('section');
    panel.className = 'xy-notif-panel';
    panel.setAttribute('aria-label', 'Danh sách thông báo');
    panel.hidden = true;
    panel.innerHTML =
      '<div class="xy-notif-head">' +
        '<div class="xy-notif-title-wrap">' + MEGAPHONE_SVG + '<span class="xy-notif-title">Thông báo</span></div>' +
        '<div class="xy-notif-head-actions">' +
          '<button type="button" class="xy-notif-action-btn" id="xyNotifReadAll">Đã đọc</button>' +
          '<button type="button" class="xy-notif-action-btn" id="xyNotifClearAll" title="Xoá toàn bộ thông báo">Xoá hết</button>' +
          '<button type="button" class="xy-notif-close-btn" id="xyNotifClose" aria-label="Đóng">×</button>' +
        '</div>' +
      '</div>' +
      '<div class="xy-notif-tabs">' +
        '<button type="button" class="xy-notif-tab active" data-filter="all">Tất cả</button>' +
        '<button type="button" class="xy-notif-tab" data-filter="today">Hôm nay</button>' +
      '</div>' +
      '<div class="xy-notif-list" id="xyNotifList"><div class="xy-notif-empty">Đang tải thông báo...</div></div>';

    document.body.append(fab, panel);

    const badgeEl = fab.querySelector('.xy-notif-badge');
    const listEl = panel.querySelector('#xyNotifList');
    const readAllBtn = panel.querySelector('#xyNotifReadAll');
    const clearAllBtn = panel.querySelector('#xyNotifClearAll');
    const closeBtn = panel.querySelector('#xyNotifClose');
    const tabBtns = Array.from(panel.querySelectorAll('.xy-notif-tab'));

    let items = [];
    let unreadCount = 0;
    let activeFilter = 'all';
    let isFetching = false;

    function updateBadge() {
      if (unreadCount > 0) {
        badgeEl.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
        badgeEl.hidden = false;
      } else {
        badgeEl.hidden = true;
      }
    }

    function renderList() {
      const visible = activeFilter === 'today' ? items.filter(it => it.isToday) : items;
      listEl.innerHTML = '';
      if (!visible.length) {
        const empty = document.createElement('div');
        empty.className = 'xy-notif-empty';
        empty.textContent =
          activeFilter === 'today'
            ? 'Hôm nay chưa có mục nào hoàn thành.'
            : 'Chưa có thông báo nào. Khi bạn hoàn thành mục tiêu, Pomodoro, Note hoặc Ghi nhận, thông báo sẽ hiện tại đây.';
        listEl.append(empty);
        return;
      }
      for (const it of visible) {
        const card = document.createElement('article');
        card.className = 'xy-notif-card' + (it.unread ? ' is-unread' : '');

        const iconBox = document.createElement('div');
        const kind = KIND_ICONS[it.kind] ? it.kind : 'done';
        iconBox.className = 'xy-notif-card-icon kind-' + kind;
        iconBox.innerHTML = KIND_ICONS[kind];

        const body = document.createElement('div');
        body.className = 'xy-notif-card-body';

        const title = document.createElement('div');
        title.className = 'xy-notif-card-title';
        title.textContent = it.title || 'Đã hoàn thành';

        const sub = document.createElement('div');
        sub.className = 'xy-notif-card-sub';
        sub.textContent = it.subtitle || '';
        if (!it.subtitle) sub.hidden = true;

        const foot = document.createElement('div');
        foot.className = 'xy-notif-card-foot';

        const tm = document.createElement('span');
        tm.className = 'xy-notif-card-time';
        tm.textContent = it.timeLabel || '';

        const bd = document.createElement('span');
        bd.className = 'xy-notif-card-badge';
        bd.textContent = it.badge || 'Đã xong';

        foot.append(tm, bd);
        body.append(title, sub, foot);

        const delBtn = document.createElement('button');
        delBtn.type = 'button';
        delBtn.className = 'xy-notif-card-del';
        delBtn.setAttribute('aria-label', 'Xoá thông báo này');
        delBtn.title = 'Xoá thông báo';
        delBtn.textContent = '×';
        delBtn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          dismissItem(it.id);
        });

        card.append(iconBox, body, delBtn);
        listEl.append(card);
      }
    }

    async function dismissItem(notifId) {
      if (!notifId) return;
      const target = items.find(x => x.id === notifId);
      items = items.filter(x => x.id !== notifId);
      if (target && target.unread) {
        unreadCount = Math.max(0, unreadCount - 1);
        updateBadge();
      }
      renderList();
      try {
        await fetch(apiUrl('/api/notifications/dismiss'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: notifId }),
        });
      } catch (_) {}
    }

    async function clearAll() {
      if (!items.length) return;
      items = [];
      unreadCount = 0;
      updateBadge();
      renderList();
      try {
        await fetch(apiUrl('/api/notifications/clear'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
      } catch (_) {}
    }

    async function fetchNotifications() {
      if (isFetching) return;
      isFetching = true;
      try {
        const res = await fetch(apiUrl('/api/notifications'), { credentials: 'same-origin' });
        if (!res.ok) return;
        const data = await res.json();
        if (Array.isArray(data.items)) {
          items = data.items;
          unreadCount = Number(data.unreadCount) || 0;
          updateBadge();
          if (!panel.hidden) renderList();
        }
      } catch (_) {
        // Keep last state silently on network hiccup
      } finally {
        isFetching = false;
      }
    }

    async function markAllRead() {
      unreadCount = 0;
      items = items.map(it => Object.assign({}, it, { unread: false }));
      updateBadge();
      if (!panel.hidden) renderList();
      try {
        await fetch(apiUrl('/api/notifications/read'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
      } catch (_) {}
    }

    async function pushNotification(detail) {
      if (!detail || !detail.title) {
        fetchNotifications();
        return;
      }
      if (detail.persist !== false) {
        try {
          const res = await fetch(apiUrl('/api/notifications'), {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title: detail.title,
              subtitle: detail.subtitle || '',
              kind: detail.kind || 'done',
              badge: detail.badge || 'Đã xong',
            }),
          });
          if (res.ok) {
            const data = await res.json();
            if (data && data.item) {
              items = [data.item].concat(items).slice(0, 30);
              if (panel.hidden) {
                unreadCount += 1;
                updateBadge();
              } else {
                renderList();
              }
              return;
            }
          }
        } catch (_) {}
      }
      // Local fallback if offline
      const nowItem = {
        id: 'local:' + Date.now(),
        kind: detail.kind || 'done',
        title: String(detail.title),
        subtitle: String(detail.subtitle || ''),
        badge: String(detail.badge || 'Đã xong'),
        ts: Math.floor(Date.now() / 1000),
        unread: panel.hidden,
        isToday: true,
        timeLabel: 'Vừa xong',
      };
      items = [nowItem].concat(items).slice(0, 30);
      if (panel.hidden) {
        unreadCount += 1;
        updateBadge();
      } else {
        renderList();
      }
    }

    function openPanel() {
      // Close AI panel if open
      const aiPanel = document.querySelector('.xy-ai-panel');
      const aiFab = document.querySelector('.xy-ai-fab');
      if (aiPanel && !aiPanel.hidden) {
        aiPanel.hidden = true;
        if (aiFab) aiFab.setAttribute('aria-expanded', 'false');
      }
      panel.hidden = false;
      fab.setAttribute('aria-expanded', 'true');
      renderList();
      fetchNotifications();
    }

    function closePanel() {
      panel.hidden = true;
      fab.setAttribute('aria-expanded', 'false');
    }

    fab.addEventListener('click', (e) => {
      e.stopPropagation();
      if (panel.hidden) openPanel();
      else closePanel();
    });

    closeBtn.addEventListener('click', () => closePanel());
    readAllBtn.addEventListener('click', () => markAllRead());
    clearAllBtn.addEventListener('click', () => clearAll());

    tabBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        activeFilter = btn.dataset.filter || 'all';
        tabBtns.forEach(b => b.classList.toggle('active', b === btn));
        renderList();
      });
    });

    document.addEventListener('click', (e) => {
      if (panel.hidden) return;
      if (panel.contains(e.target) || fab.contains(e.target)) return;
      closePanel();
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !panel.hidden) closePanel();
    });

    window.addEventListener('xyallia:notify', (e) => {
      pushNotification(e && e.detail ? e.detail : null);
    });

    window.addEventListener('xyallia:refresh-notifications', () => {
      fetchNotifications();
    });

    window.addEventListener('xyallia:close-notifications', () => {
      if (!panel.hidden) closePanel();
    });

    window.addEventListener('message', (e) => {
      if (e.origin !== location.origin || !e.data || typeof e.data !== 'object') return;
      if (e.data.type === 'xyallia-notify') {
        pushNotification(e.data.detail || null);
      } else if (e.data.type === 'xyallia-refresh-notifications') {
        fetchNotifications();
      }
    });

    fetchNotifications();
    setInterval(() => {
      if (!document.hidden) fetchNotifications();
    }, POLL_INTERVAL_MS);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
