// =========================================================================
// Hey, My Brain! — 공통 UI 스크립트
//  · 화면 테마 2단 전환 (라이트 | 다크 · localStorage['md:theme'], 저장 전에는 기기 설정을 따름)
//  · 좌측 사이드 메뉴 (모바일 < 960px 왼쪽 드로어)
//  · 게임 페이지 '규칙 · 공략 · FAQ' 접힌 섹션 (#guideFaq · #btn-guide-faq · #tab=... 해시 호환)
//  · 토스트 · 연도 표시 · 문의 메일 복사
// 외부 요청 없음 · 의존성 없음
// =========================================================================
(function () {
  'use strict';

  var BRAND = 'Hey, My Brain!';
  window.MD_BRAND = BRAND;

  // ---- 화면 테마 (라이트 · 다크 2단 슬라이드 세그먼트) ----
  //  · 저장값이 없으면 기기(시스템) 설정을 따르고, 단추를 누르면 그 선택을 저장한다.
  var THEME_KEY = 'md:theme';
  var THEME_CHOICES = ['light', 'dark'];
  var themeSwitch = document.getElementById('theme-switch');
  var themeButtons = themeSwitch ? Array.prototype.slice.call(themeSwitch.querySelectorAll('.theme-switch-btn')) : [];
  var themeMedia = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var themeMeta = document.querySelector('meta[name="theme-color"]');

  function readStoredTheme() {
    try {
      var v = window.localStorage.getItem(THEME_KEY);
      return (v === 'light' || v === 'dark') ? v : null;
    } catch (e) { return null; }
  }
  function systemTheme() { return (themeMedia && themeMedia.matches) ? 'dark' : 'light'; }
  function currentThemeChoice() { return readStoredTheme() || systemTheme(); }

  function applyTheme(choice) {
    if (THEME_CHOICES.indexOf(choice) === -1) choice = systemTheme();
    var dark = choice === 'dark';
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
    if (THEME_CHOICES.indexOf(choice) === -1) return;
    applyTheme(choice);
    if (save) {
      try { window.localStorage.setItem(THEME_KEY, choice); } catch (e) { /* 저장소를 못 쓰는 환경에서도 이번 화면에는 적용 */ }
    }
  }

  applyTheme(document.documentElement.dataset.themeChoice || currentThemeChoice());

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

  function followSystemTheme() { if (!readStoredTheme()) applyTheme(systemTheme()); }
  if (themeMedia) {
    if (themeMedia.addEventListener) themeMedia.addEventListener('change', followSystemTheme);
    else if (themeMedia.addListener) themeMedia.addListener(followSystemTheme);
  }
  window.addEventListener('storage', function (e) {
    if (e.key === THEME_KEY) applyTheme(currentThemeChoice());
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

  // ---- 게임 페이지: 게임판 아래 접힌 '규칙 · 공략 · FAQ' + 머리의 규칙·FAQ 버튼 ----
  //  · 헤더 버튼(#btn-guide-faq)을 누르면 접힌 섹션(#guideFaq)을 펼치고 그 위치로 이동한다.
  //  · 예전 딥링크(#tab=guide / #tab=faq)도 그대로 열리도록 호환을 유지한다.
  var guideFaq = document.getElementById('guideFaq');
  var guideBtn = document.getElementById('btn-guide-faq');
  if (guideFaq) {
    var syncGuideBtn = function () {
      if (guideBtn) guideBtn.setAttribute('aria-expanded', guideFaq.open ? 'true' : 'false');
    };
    guideFaq.addEventListener('toggle', syncGuideBtn);
    if (guideBtn) {
      guideBtn.addEventListener('click', function () {
        guideFaq.open = true;
        syncGuideBtn();
        if (guideFaq.scrollIntoView) guideFaq.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
    var openGuideFromHash = function () {
      var m = /[#&]tab=(guide|faq)/.exec(window.location.hash || '');
      if (!m) return;
      guideFaq.open = true;
      syncGuideBtn();
      var target = document.getElementById(m[1] === 'faq' ? 'panel-faq' : 'panel-guide') || guideFaq;
      if (target.scrollIntoView) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    window.addEventListener('hashchange', openGuideFromHash);
    openGuideFromHash();
    syncGuideBtn();
  }

  // ---- 모바일: 툴바 '⋯' 더 보기 토글 ----
  Array.prototype.forEach.call(document.querySelectorAll('.game-toolbar .tb-more'), function (btn) {
    btn.addEventListener('click', function () {
      var tb = btn.closest ? btn.closest('.game-toolbar') : btn.parentNode.parentNode;
      if (!tb) return;
      var open = tb.classList.toggle('expanded');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      // 20261226b · '⋯' 패널을 열면 화면·테마 설정 팝오버는 닫아 서로 겹치지 않게 합니다.
      if (open) {
        var pop = document.getElementById('settingsPop'), sb = document.getElementById('btn-settings');
        if (pop) pop.hidden = true;
        if (sb) sb.setAttribute('aria-expanded', 'false');
      }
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
