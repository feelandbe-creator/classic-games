// =========================================================================
// MindDeck — 공통 UI 스크립트
//  · 화면 테마 3단 전환 (시스템 | 라이트 | 다크 · localStorage['md:theme'])
//  · 좌측 사이드 메뉴 (모바일 < 960px 왼쪽 드로어)
//  · 게임 페이지 상단 탭 (게임 플레이 | 규칙 및 공략 | FAQ · #tab=... 해시 지원)
//  · 토스트 · 연도 표시 · 문의 메일 복사
// 외부 요청 없음 · 의존성 없음
// =========================================================================
(function () {
  'use strict';

  var BRAND = 'MindDeck';
  window.MD_BRAND = BRAND;

  // ---- 화면 테마 (시스템 · 라이트 · 다크 3단 슬라이드 세그먼트) ----
  var THEME_KEY = 'md:theme';
  var THEME_CHOICES = ['system', 'light', 'dark'];
  var themeSwitch = document.getElementById('theme-switch');
  var themeButtons = themeSwitch ? Array.prototype.slice.call(themeSwitch.querySelectorAll('.theme-switch-btn')) : [];
  var themeMedia = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var themeMeta = document.querySelector('meta[name="theme-color"]');

  function readStoredTheme() {
    try {
      var v = window.localStorage.getItem(THEME_KEY);
      return (v === 'light' || v === 'dark' || v === 'system') ? v : null;
    } catch (e) { return null; }
  }
  function systemTheme() { return (themeMedia && themeMedia.matches) ? 'dark' : 'light'; }

  var themeChoice = readStoredTheme() || 'system';

  function applyTheme(choice) {
    if (THEME_CHOICES.indexOf(choice) === -1) choice = 'system';
    themeChoice = choice;
    var effective = choice === 'system' ? systemTheme() : choice;
    var dark = effective === 'dark';
    document.documentElement.dataset.themeChoice = choice;
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    if (themeMeta) themeMeta.setAttribute('content', dark ? '#0b1220' : '#15803d');
    themeButtons.forEach(function (btn) {
      var on = btn.getAttribute('data-theme-value') === choice;
      btn.setAttribute('aria-checked', on ? 'true' : 'false');
      btn.setAttribute('tabindex', on ? '0' : '-1');
    });
  }

  function chooseTheme(choice, save) {
    applyTheme(choice);
    if (save) {
      try { window.localStorage.setItem(THEME_KEY, choice); } catch (e) { /* 저장소를 못 쓰는 환경에서도 이번 화면에는 적용 */ }
    }
  }

  applyTheme(document.documentElement.dataset.themeChoice || themeChoice);

  themeButtons.forEach(function (btn, idx) {
    btn.addEventListener('click', function () { chooseTheme(btn.getAttribute('data-theme-value'), true); });
    btn.addEventListener('keydown', function (e) {
      var next = -1;
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (idx + 1) % themeButtons.length;
      else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (idx - 1 + themeButtons.length) % themeButtons.length;
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = themeButtons.length - 1;
      if (next === -1) return;
      e.preventDefault();
      var target = themeButtons[next];
      chooseTheme(target.getAttribute('data-theme-value'), true);
      target.focus();
    });
  });

  function followSystemTheme() { if (themeChoice === 'system') applyTheme('system'); }
  if (themeMedia) {
    if (themeMedia.addEventListener) themeMedia.addEventListener('change', followSystemTheme);
    else if (themeMedia.addListener) themeMedia.addListener(followSystemTheme);
  }
  window.addEventListener('storage', function (e) {
    if (e.key === THEME_KEY) applyTheme(readStoredTheme() || 'system');
  });

  // ---- 좌측 사이드 메뉴 (모바일 < 960px 왼쪽 드로어) ----
  var sidebar = document.getElementById('site-sidebar');
  var sidebarToggle = document.getElementById('nav-toggle');
  var sidebarBackdrop = document.getElementById('sidebar-backdrop');
  var sidebarClose = document.getElementById('sidebar-close');
  if (sidebar && sidebarToggle) {
    var sidebarMq = window.matchMedia ? window.matchMedia('(max-width: 959px)') : null;
    var sidebarOpen = function () { return document.body.classList.contains('sidebar-open'); };
    var setSidebar = function (open, restoreFocus) {
      document.body.classList.toggle('sidebar-open', open);
      sidebar.classList.toggle('open', open);
      sidebarToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      sidebarToggle.setAttribute('aria-label', open ? '메뉴 닫기' : '메뉴 열기');
      if (sidebarBackdrop) sidebarBackdrop.hidden = !open;
      if (open) { if (sidebarClose) sidebarClose.focus(); }
      else if (restoreFocus) sidebarToggle.focus();
    };
    sidebarToggle.addEventListener('click', function () {
      if (sidebarMq && !sidebarMq.matches) return;
      setSidebar(!sidebarOpen(), false);
    });
    if (sidebarBackdrop) sidebarBackdrop.addEventListener('click', function () { setSidebar(false, true); });
    if (sidebarClose) sidebarClose.addEventListener('click', function () { setSidebar(false, true); });
    sidebar.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('a')) setSidebar(false, false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && sidebarOpen()) setSidebar(false, true);
    });
    var onSidebarMq = function () {
      if (sidebarMq && !sidebarMq.matches && sidebarOpen()) setSidebar(false, false);
    };
    if (sidebarMq) {
      if (sidebarMq.addEventListener) sidebarMq.addEventListener('change', onSidebarMq);
      else if (sidebarMq.addListener) sidebarMq.addListener(onSidebarMq);
    }
  }

  // ---- 게임 페이지 상단 탭 (게임 플레이 · 규칙 및 공략 · FAQ) ----
  var tablist = document.querySelector('.tabs[role="tablist"]');
  if (tablist) {
    var tabs = Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]'));
    var TAB_KEYS = ['play', 'guide', 'faq'];
    var panels = TAB_KEYS.map(function (k) { return document.getElementById('panel-' + k); });

    var selectTab = function (key, updateHash, focusTab) {
      var idx = TAB_KEYS.indexOf(key);
      if (idx === -1) idx = 0;
      tabs.forEach(function (tab, i) {
        var on = i === idx;
        tab.setAttribute('aria-selected', on ? 'true' : 'false');
        tab.setAttribute('tabindex', on ? '0' : '-1');
        if (panels[i]) panels[i].hidden = !on;
      });
      // 모바일 컴팩트 레이아웃: '게임 플레이' 탭일 때만 게임 머리를 접는다 (CSS body[data-tab="play"])
      document.body.dataset.tab = TAB_KEYS[idx];
      if (focusTab) tabs[idx].focus();
      if (updateHash && window.history && window.history.replaceState) {
        var h = idx === 0 ? '' : '#tab=' + TAB_KEYS[idx];
        try { window.history.replaceState(null, '', window.location.pathname + window.location.search + h); } catch (e) {}
      }
    };

    tabs.forEach(function (tab, idx) {
      tab.addEventListener('click', function () { selectTab(TAB_KEYS[idx], true, false); });
      tab.addEventListener('keydown', function (e) {
        var next = -1;
        if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (idx + 1) % tabs.length;
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (idx - 1 + tabs.length) % tabs.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = tabs.length - 1;
        if (next === -1) return;
        e.preventDefault();
        selectTab(TAB_KEYS[next], true, true);
      });
    });

    window.addEventListener('hashchange', function () {
      var m = /[#&]tab=([a-z]+)/.exec(window.location.hash || '');
      if (m && TAB_KEYS.indexOf(m[1]) !== -1) selectTab(m[1], false, false);
    });
    var m0 = /[#&]tab=([a-z]+)/.exec(window.location.hash || '');
    if (m0 && TAB_KEYS.indexOf(m0[1]) !== -1) selectTab(m0[1], false, false);
  }

  // ---- 모바일: 접힌 게임 머리(제목·설명·배지) 펼치기 토글 ----
  var headToggle = document.getElementById('mobileHeadToggle');
  var gameHead = document.getElementById('gameHead');
  if (headToggle && gameHead) {
    headToggle.addEventListener('click', function () {
      var open = gameHead.classList.toggle('open');
      headToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      var more = headToggle.querySelector('.mht-more');
      if (more) more.textContent = open ? '접기' : '소개·정보';
      if (open && gameHead.scrollIntoView) gameHead.scrollIntoView({ block: 'nearest' });
    });
  }

  // ---- 모바일: 툴바 '⋯' 더 보기 토글 ----
  Array.prototype.forEach.call(document.querySelectorAll('.game-toolbar .tb-more'), function (btn) {
    btn.addEventListener('click', function () {
      var tb = btn.closest ? btn.closest('.game-toolbar') : btn.parentNode.parentNode;
      if (!tb) return;
      var open = tb.classList.toggle('expanded');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });

  // ---- FAQ 아코디언: 한 번에 하나만 열기 (선택 사항) ----
  document.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('.faq-item summary') : null;
    if (!t) return;
    var item = t.parentElement;
    var list = item.parentElement;
    if (!item.open) {
      Array.prototype.forEach.call(list.querySelectorAll('.faq-item[open]'), function (o) {
        if (o !== item) o.open = false;
      });
    }
  });

  // ---- 연도 표시 ----
  Array.prototype.forEach.call(document.querySelectorAll('[data-year]'), function (el) {
    el.textContent = String(new Date().getFullYear());
  });

  // ---- 문의 메일 복사 버튼 ----
  Array.prototype.forEach.call(document.querySelectorAll('[data-copy-mail]'), function (btn) {
    btn.addEventListener('click', function () {
      var mail = btn.getAttribute('data-copy-mail');
      var done = function () { if (window.MD && window.MD.toast) window.MD.toast('메일 주소를 복사했습니다: ' + mail); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(mail).then(done).catch(function () { fallbackCopy(mail, done); });
      } else fallbackCopy(mail, done);
    });
  });
  function fallbackCopy(text, done) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); document.body.removeChild(ta); done();
    } catch (e) { /* noop */ }
  }

  // ---- 서비스 워커 등록 (PWA · 오프라인) ----
  if ('serviceWorker' in navigator && window.location.protocol.indexOf('http') === 0) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('sw.js').catch(function () { /* 오프라인 캐시는 있으면 좋은 기능 */ });
    });
  }
})();
