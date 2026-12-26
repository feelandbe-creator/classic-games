// =========================================================================
// Hey, My Brain! — 게임 공통 유틸리티 (100% 자체 구현 · 외부 라이브러리 없음)
//  · 트럼프 카드 모델 · SVG 수트 심볼 · 자체 미니멀 코트 엠블럼
//  · 시드 난수/셔플 · localStorage 기록(승수·연승·최고 기록·최근 기록·데일리 완료)
//  · 토스트 · 결과 오버레이 · 시간 표기 · 점수 계산
//  · 드래그 고스트(60fps 추적 · scale(1.03) · 깊은 그림자) · 드롭 스냅 하이라이트
//  · FLIP 날아가는 이동 애니메이션 · 카드 뒤집힘 공개 애니메이션
//  · Web Audio 효과음 합성(음소거 토글) · 승리 콘페티 + 카드 폭포(canvas)
// =========================================================================
(function () {
  'use strict';

  var SUITS = [
    { k: 'S', name: '스페이드', color: 'black' },
    { k: 'H', name: '하트', color: 'red' },
    { k: 'D', name: '다이아', color: 'red' },
    { k: 'C', name: '클럽', color: 'black' }
  ];
  var RANK = ['', 'A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
  var GAME_NAMES = {
    freecell: '프리셀', klondike: '클론다이크', spider: '스파이더',
    sudoku: '스도쿠', minesweeper: '지뢰찾기', mahjong: '마작 솔리테어',
    shisensho: '사천성', gomoku: '오목', kakuro: '크로스 섬',
    pyramid: '피라미드 솔리테어', nonogram: '노노그램', memory: '기억력 짝 맞추기'
  };


  // =========================================================================
  // 자체 제작 UI 선형 SVG 아이콘 세트 (2026-12-24b)
  //  · 24×24 · stroke 1.8 · round cap/join · currentColor → 라이트/다크 모드에서 모두 또렷
  //  · 외부 아이콘 폰트·이모지·이미지에 의존하지 않습니다.
  // =========================================================================
  var ICON_PATHS = {
    undo: '<path d="M9 14.5 4.5 10 9 5.5"/><path d="M4.5 10h9.8a5.2 5.2 0 0 1 0 10.4H10"/>',
    redo: '<path d="m15 14.5 4.5-4.5L15 5.5"/><path d="M19.5 10h-9.8a5.2 5.2 0 0 0 0 10.4H14"/>',
    bulb: '<path d="M9.2 18.2h5.6"/><path d="M10.2 21h3.6"/><path d="M12 3.2a6.2 6.2 0 0 0-3.7 11.2c.5.4.8 1 .9 1.6l.1.4h5.4l.1-.4c.1-.6.4-1.2.9-1.6A6.2 6.2 0 0 0 12 3.2Z"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/>',
    calendarCheck: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/><path d="m8.5 14.7 2.3 2.3 4.7-4.6"/>',
    calendarBack: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 9.7h17M8 3v4M16 3v4"/><path d="M12 12.2v5.6M9.4 15l2.6 2.8 2.6-2.8"/>',
    gear: '<circle cx="12" cy="12" r="3.2"/><path d="M10.4 3.4h3.2l.5 2.1 1.2.7 1.9-.7 1.6 2.8-1.5 1.4v1.4l1.5 1.4-1.6 2.8-1.9-.7-1.2.7-.5 2.1h-3.2l-.5-2.1-1.2-.7-1.9.7-1.6-2.8 1.5-1.4v-1.4L4.1 11.8l1.6-2.8 1.9.7 1.2-.7.6-2.1Z"/>',
    refresh: '<path d="M19.6 12a7.6 7.6 0 1 1-2.2-5.4"/><path d="M19.6 4.2v4.2h-4.2"/>',
    pin: '<path d="M9.2 3.8h5.6l-.9 5.1 2.8 2.6H7.3l2.8-2.6-.9-5.1Z"/><path d="M12 11.5v8"/>',
    bookmark: '<path d="M7 4.2h10a1 1 0 0 1 1 1v15l-6-4-6 4v-15a1 1 0 0 1 1-1Z"/>',
    link: '<path d="M10.2 13.8a4.2 4.2 0 0 0 5.9 0l2.4-2.4a4.2 4.2 0 0 0-5.9-5.9l-1.2 1.2"/><path d="M13.8 10.2a4.2 4.2 0 0 0-5.9 0l-2.4 2.4a4.2 4.2 0 0 0 5.9 5.9l1.2-1.2"/>',
    bolt: '<path d="M13.2 2.8 5.4 13.2h5.7L11 21.2l7.6-10.4h-5.6l.2-8Z"/>',
    book: '<path d="M12 6.6C10.2 5.2 8 4.6 4.8 4.6v12.8c3.2 0 5.4.6 7.2 2 1.8-1.4 4-2 7.2-2V4.6c-3.2 0-5.4.6-7.2 2Z"/><path d="M12 6.6v12.8"/>',
    soundOn: '<path d="M4 9.4v5.2h3.3L12 18.6V5.4L7.3 9.4H4Z"/><path d="M15.2 9.2a4 4 0 0 1 0 5.6"/><path d="M17.9 6.6a7.7 7.7 0 0 1 0 10.8"/>',
    soundOff: '<path d="M4 9.4v5.2h3.3L12 18.6V5.4L7.3 9.4H4Z"/><path d="m15.6 9.6 4.6 4.8M20.2 9.6l-4.6 4.8"/>',
    close: '<path d="M6.2 6.2l11.6 11.6M17.8 6.2 6.2 17.8"/>',
    more: '<circle cx="5.2" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/><circle cx="18.8" cy="12" r="1.7" fill="currentColor" stroke="none"/>',
    flag: '<path d="M6.2 21V3.8"/><path d="M6.2 4.8c2.8-1.5 5.7 1.4 8.5 0v7.8c-2.8 1.4-5.7-1.5-8.5 0"/>',
    tap: '<circle cx="12" cy="12" r="3"/><path d="M12 5.6V3.2M12 20.8v-2.4M5.6 12H3.2M20.8 12h-2.4M7.5 7.5 5.8 5.8M18.2 18.2l-1.7-1.7M16.5 7.5l1.7-1.7M5.8 18.2l1.7-1.7"/>',
    wand: '<path d="m4.4 19.6 10.8-10.8"/><path d="m13.6 7.2 3.2 3.2"/><path d="M17.6 3.2v3M16.1 4.7h3M20.4 9v2.4M19.2 10.2h2.4M5.6 4.4v2M4.6 5.4h2"/>',
    bigText: '<path d="m3.2 19.2 4.6-12.4h1l4.6 12.4"/><path d="M4.9 15h7"/><path d="M18.8 19.2v-5.4a2.6 2.6 0 0 0-5.2 0v.3"/><path d="M18.8 16.2a2.6 2.6 0 1 0-4.9-1.1"/>',
    palette: '<path d="M12 3.2a8.8 8.8 0 1 0 0 17.6h1.1a1.7 1.7 0 0 0 1.2-2.9 1.7 1.7 0 0 1 1.2-2.9h1.5a4 4 0 0 0 4-4 8.8 8.8 0 0 0-9-7.8Z"/><circle cx="7.8" cy="11.6" r="1.05" fill="currentColor" stroke="none"/><circle cx="10.4" cy="7.8" r="1.05" fill="currentColor" stroke="none"/><circle cx="15" cy="8.2" r="1.05" fill="currentColor" stroke="none"/>',
    phone: '<rect x="6.5" y="2.6" width="11" height="18.8" rx="2.4"/><path d="M10.6 18.4h2.8"/>',
    compass: '<circle cx="12" cy="12" r="8.8"/><path d="m15.4 8.6-1.9 4.9-4.9 1.9 1.9-4.9 4.9-1.9Z"/>',
    check: '<path d="m5 12.6 4.4 4.4L19 7.4"/>',
    lock: '<rect x="5" y="10.4" width="14" height="10.2" rx="2.2"/><path d="M8.2 10.4V7.8a3.8 3.8 0 0 1 7.6 0v2.6"/>',
    share: '<path d="M12 15.2V4"/><path d="m8 7.8 4-4 4 4"/><path d="M5 13v5.4A1.6 1.6 0 0 0 6.6 20h10.8a1.6 1.6 0 0 0 1.6-1.6V13"/>',
    rain: '<path d="M7.2 15.4a4 4 0 0 1 .5-7.9 5.4 5.4 0 0 1 10.2 1.3 3.5 3.5 0 0 1-.6 6.6H7.2Z"/><path d="M8.4 18.4v1.8M12 18.4v1.8M15.6 18.4v1.8"/>',
    flame: '<path d="M12 21a6 6 0 0 0 6-6c0-3.4-2.3-5.1-3.5-7.6C13.8 5.8 13.2 4.2 12 2.6c-.6 2.7-2.9 4.4-3.8 7-.7 1.8-2.2 3.3-2.2 5.4A6 6 0 0 0 12 21Z"/>',
    trophy: '<path d="M8 4.4h8v5.1a4 4 0 0 1-8 0V4.4Z"/><path d="M8 6H4.8v1.6a3.2 3.2 0 0 0 3.2 3.2M16 6h3.2v1.6A3.2 3.2 0 0 1 16 10.8"/><path d="M12 13.5v3.6M8.4 20.4h7.2M10 17.1h4"/>',
    search: '<circle cx="11" cy="11" r="6.4"/><path d="m15.8 15.8 4.4 4.4"/>',
    play: '<path d="M8 5.4 18.6 12 8 18.6Z"/>',
    first: '<path d="M6.4 5.4v13.2"/><path d="m17.6 6.2-5.8 5.8 5.8 5.8"/>',
    prev: '<path d="m14.8 6.2-5.8 5.8 5.8 5.8"/>',
    next: '<path d="m9.2 6.2 5.8 5.8-5.8 5.8"/>',
    last: '<path d="M17.6 5.4v13.2"/><path d="m6.4 6.2 5.8 5.8-5.8 5.8"/>',
    pencil: '<path d="M4.6 19.4 5.5 15 15.8 4.7a1.7 1.7 0 0 1 2.4 0l1.1 1.1a1.7 1.7 0 0 1 0 2.4L9 18.5l-4.4.9Z"/><path d="m14.2 6.3 3.5 3.5"/>',
    shuffle: '<path d="M4 7h3.2c1.4 0 2.5.7 3.2 1.9l3.2 6.2c.7 1.2 1.8 1.9 3.2 1.9H20"/><path d="m17.4 14.4 2.6 2.6-2.6 2.6"/><path d="M4 17h3.2c1.4 0 2.5-.7 3.2-1.9l3.2-6.2c.7-1.2 1.8-1.9 3.2-1.9H20"/><path d="m17.4 4.4 2.6 2.6-2.6 2.6"/>',
    sparkle: '<path d="M12 3.2 13.8 9l5.8 1.8-5.8 1.8L12 18.4l-1.8-5.8L4.4 10.8 10.2 9 12 3.2Z"/><path d="M18.6 16.2v3.4M16.9 17.9h3.4"/>',
    target: '<circle cx="12" cy="12" r="8.4"/><circle cx="12" cy="12" r="4.4"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/>',
    faceHappy: '<circle cx="12" cy="12" r="8.8"/><path d="M8.2 14.2a4.6 4.6 0 0 0 7.6 0"/><circle cx="9" cy="9.6" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="9.6" r="1" fill="currentColor" stroke="none"/>',
    faceSad: '<circle cx="12" cy="12" r="8.8"/><path d="M8.4 16a4.5 4.5 0 0 1 7.2 0"/><circle cx="9" cy="9.8" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="9.8" r="1" fill="currentColor" stroke="none"/>',
    mine: '<circle cx="12" cy="13.4" r="5.4"/><path d="M12 4.6V6M4.6 13.4H6M18 13.4h1.4M6.8 8l1.5 1.5M18.8 7l-1.4 1.4M12 5.6l4.6 4.6"/><circle cx="10.2" cy="11.8" r="1" fill="currentColor" stroke="none"/>',
    draw: '<circle cx="8.4" cy="12" r="4"/><circle cx="15.6" cy="12" r="4"/>',
    stoneBlack: '<circle cx="12" cy="12" r="7.6" fill="currentColor" stroke="none"/>',
    stoneWhite: '<circle cx="12" cy="12" r="7.6" fill="#ffffff" stroke="currentColor" stroke-width="1.8"/>',
    type: '<path d="M4.4 6.2h15.2M12 6.2v12.6M8.6 18.8h6.8"/>',
    shield: '<path d="M12 3.4 19 6v5.4c0 4.2-2.9 7.5-7 9.2-4.1-1.7-7-5-7-9.2V6l7-2.6Z"/>',
    user: '<circle cx="12" cy="8" r="3.6"/><path d="M5.2 20a6.8 6.8 0 0 1 13.6 0"/>',
    chart: '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-7"/>',
    save: '<path d="M5 4.6h11l3 3V19a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5.6a1 1 0 0 1 1-1Z"/><path d="M8 4.6v5h7v-5M8 20v-5.6h8V20"/>',
    copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 8.5v-2a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>',
    warn: '<path d="M12 4 21 19.5H3L12 4Z"/><path d="M12 9.8v4.4"/><circle cx="12" cy="16.9" r=".9" fill="currentColor" stroke="none"/>',
    gamepad: '<path d="M7.4 8.6h9.2a4 4 0 0 1 3.9 3.2l.8 4.4a2.4 2.4 0 0 1-4.2 2l-1.9-2H8.8l-1.9 2a2.4 2.4 0 0 1-4.2-2l.8-4.4a4 4 0 0 1 3.9-3.2Z"/><path d="M8 11.2v2.8M6.6 12.6h2.8"/><circle cx="15.6" cy="11.8" r=".9" fill="currentColor" stroke="none"/><circle cx="17.2" cy="13.6" r=".9" fill="currentColor" stroke="none"/>',
    freecell: '<rect x="3" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="3.5" width="5.5" height="7" rx="1.2"/><rect x="3" y="13.5" width="5.5" height="7" rx="1.2"/><rect x="15.5" y="13.5" width="5.5" height="7" rx="1.2"/><path d="M10 7h4M10 17h4"/>',
    klondike: '<rect x="4" y="4.5" width="11" height="15" rx="2"/><path d="M8 4.5V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v11.5a2 2 0 0 1-2 2h-1"/>',
    spider: '<circle cx="12" cy="12" r="3.4"/><path d="M12 8.6V4.2M8.8 10 5 6.8M15.2 10 19 6.8M8.8 14 5 17.2M15.2 14 19 17.2M9 12H4.2M15 12h4.8M12 15.4v4.4"/>',
    sudoku: '<rect x="3" y="3" width="18" height="18" rx="2.2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><circle cx="6" cy="6" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="18" cy="18" r="1.1" fill="currentColor" stroke="none"/>',
    minesweeper: '<circle cx="12" cy="13" r="5.2"/><path d="M12 4.2V6M5 7l1.5 1.3M19 7l-1.5 1.3M3.5 13H5M19 13h1.5M12 5.5l5.5 5.5M12 5.5 6.5 11"/><circle cx="10.3" cy="11.3" r="1" fill="currentColor" stroke="none"/>',
    mahjong: '<rect x="5.5" y="2.6" width="13" height="18.8" rx="2.6"/><circle cx="12" cy="8" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.35" fill="currentColor" stroke="none"/><circle cx="12" cy="16" r="1.35" fill="currentColor" stroke="none"/>',
    shisensho: '<rect x="2.6" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="2.6" width="7.6" height="7.6" rx="1.6"/><rect x="2.6" y="13.8" width="7.6" height="7.6" rx="1.6"/><rect x="13.8" y="13.8" width="6" height="6" rx="1.4" stroke-dasharray="2 2"/><path d="M6.4 12h11.2M12 6.4v11.2M17.6 12v-1.6"/>',
    gomoku: '<rect x="2.8" y="2.8" width="18.4" height="18.4" rx="2.2"/><path d="M8.5 2.8v18.4M15.5 2.8v18.4M2.8 8.5h18.4M2.8 15.5h18.4"/><circle cx="8.5" cy="8.5" r="2.3" fill="currentColor" stroke="none"/><circle cx="15.5" cy="15.5" r="2.1"/>',
    kakuro: '<rect x="3" y="3" width="18" height="18" rx="2.4"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/><path d="m10.2 13.8 1.6 1.6 3-3.2"/>',
    learn: '<path d="M3.2 9.2 12 5l8.8 4.2L12 13.4 3.2 9.2Z"/><path d="M6.4 11.2v4.2c1.6 1.4 3.4 2.1 5.6 2.1s4-.7 5.6-2.1v-4.2"/><path d="M20.8 9.4v4.6"/>',
    pyramid: '<path d="M12 3.4 3.4 20.6h17.2L12 3.4Z"/><path d="M8.6 12.6h6.8M6.6 16.6h10.8M10.6 8.6h2.8"/>',
    nonogram: '<rect x="3" y="3" width="18" height="18" rx="2.2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><rect x="4.2" y="4.2" width="3.6" height="3.6" rx=".5" fill="currentColor" stroke="none"/><rect x="16.2" y="16.2" width="3.6" height="3.6" rx=".5" fill="currentColor" stroke="none"/>',
    memory: '<rect x="3" y="5" width="11" height="14" rx="2"/><rect x="10" y="4" width="11" height="14" rx="2" transform="rotate(8 15.5 11)"/><path d="M14.6 12.2c-.8-1-2.3-.7-2.3.6 0 1.2 2.3 2.6 2.3 2.6s2.3-1.4 2.3-2.6c0-1.3-1.5-1.6-2.3-.6Z" fill="currentColor" stroke="none"/>',
    // 20261225h · 도파민 보상 4종(크라운·두뇌·도감·백업 파일)
    crown: '<path d="M4 8.4 8.2 12 12 5.6 15.8 12 20 8.4l-1.6 10H5.6L4 8.4Z"/><path d="M6.4 21h11.2"/>',
    brain: '<path d="M12 5.4A3.1 3.1 0 0 0 6.6 6.6 3.2 3.2 0 0 0 4.8 12.4 3.3 3.3 0 0 0 8.2 18.6 3.1 3.1 0 0 0 12 19.6V5.4Z"/><path d="M12 5.4a3.1 3.1 0 0 1 5.4 1.2 3.2 3.2 0 0 1 1.8 5.8 3.3 3.3 0 0 1-3.4 6.2A3.1 3.1 0 0 1 12 19.6"/>',
    gallery: '<rect x="3.4" y="4.6" width="17.2" height="14.8" rx="2.4"/><circle cx="8.4" cy="9.4" r="1.5"/><path d="m4.6 17.2 4.6-4.4 3.2 3 2.6-2.4 4.4 4.2"/>',
    download: '<path d="M12 4.4v10.8"/><path d="m7.6 11 4.4 4.4 4.4-4.4"/><path d="M4.6 19.6h14.8"/>',
    upload: '<path d="M12 15.6V4.8"/><path d="m7.6 9 4.4-4.4L16.4 9"/><path d="M4.6 19.6h14.8"/>'
  };
  function icon(name, size) {
    var p = ICON_PATHS[name];
    if (!p) return '';
    var s = size || 16;
    return '<svg class="ui-svg" viewBox="0 0 24 24" width="' + s + '" height="' + s + '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + p + '</svg>';
  }
  // 게임 결과 모달에 넘어오는 이모지 아이콘 → 자체 SVG 아이콘 이름
  var EMOJI_ICON_MAP = {
    '🏆': 'trophy', '🎉': 'sparkle', '🕷️': 'spider', '🕷': 'spider', '😎': 'trophy', '😵': 'mine', '🙂': 'faceHappy',
    '🤝': 'draw', '⚫': 'stoneBlack', '⚪': 'stoneWhite', '😢': 'faceSad', '💥': 'mine', '📤': 'share', '🔍': 'search',
    '🔄': 'refresh', '📌': 'pin', '🔗': 'link', '⚡': 'bolt', '📅': 'calendar', '📖': 'book', '💡': 'bulb', '↩': 'undo', '↶': 'undo',
    '🖼️': 'gallery', '🖼': 'gallery', '💾': 'download', '📂': 'upload', '👑': 'crown', '🧠': 'brain'
  };
  // '📤 결과 공유' 처럼 이모지로 시작하는 버튼 라벨을 자체 SVG + 글자로 바꿉니다.
  function iconLabelHtml(label) {
    var s = String(label == null ? '' : label);
    var chars = Array.from(s);
    var first = chars.length ? chars[0] : '';
    if (first && EMOJI_ICON_MAP[first]) {
      var rest = chars.slice(1).join('').replace(/^\uFE0F?\s*/, '');
      return '<span class="btn-ico" aria-hidden="true">' + icon(EMOJI_ICON_MAP[first], 15) + '</span><span class="btn-label">' + escHtml(rest) + '</span>';
    }
    return escHtml(s);
  }

  var SUIT_PATHS = {
    S: 'M12 2.2C9.4 5.7 4 8.8 4 12.9c0 2.7 2.1 4.3 4.3 4.3 1.4 0 2.7-.7 3.3-1.8-.2 2.7-1.3 4.7-3 6.4h6.8c-1.7-1.7-2.8-3.7-3-6.4.6 1.1 1.9 1.8 3.3 1.8 2.2 0 4.3-1.6 4.3-4.3 0-4.1-5.4-7.2-8-10.7Z',
    H: 'M12 20.8S4.6 16.2 2.5 11.8C1 8.3 3.2 4.6 6.9 4.6c2 0 3.7 1 5.1 2.6 1.3-1.6 3.1-2.6 5.1-2.6 3.7 0 5.9 3.7 4.4 7.2-2.1 4.4-9.5 9-9.5 9Z',
    D: 'M12 2.2 20.2 12 12 21.8 3.8 12Z',
    C: 'M12 2.3c-1.9 0-3.4 1.5-3.4 3.4 0 .6.1 1.1.4 1.6-.5-.2-1-.3-1.6-.3-1.9 0-3.4 1.5-3.4 3.4s1.5 3.4 3.4 3.4c1.3 0 2.4-.7 3-1.7-.1 2.6-1.2 4.9-2.8 6.6h8.8c-1.6-1.7-2.7-4-2.8-6.6.6 1 1.7 1.7 3 1.7 1.9 0 3.4-1.5 3.4-3.4s-1.5-3.4-3.4-3.4c-.6 0-1.1.1-1.6.3.3-.5.4-1 .4-1.6 0-1.9-1.5-3.4-3.4-3.4Z'
  };

  // =========================================================================
  // 실제 트럼프 카드 아트 (100% 자체 SVG · 2026-12-23e)
  //  · 몸통 좌표계 viewBox 0 0 100 96 (가로 100 = 카드 폭, 세로 96 = 카드 높이 − 인덱스 탭)
  //  · 우하단 뒤집힌 인덱스 자리(x≥67, y≥78.7)는 비워 두어 인덱스와 절대 겹치지 않습니다.
  //  · 모든 색은 currentColor(무늬색) · --court-gold(장식 금색) · --card-bg(카드 종이)만 사용해
  //    4색 카드(♠검 ♥빨 ♦파 ♣초)에서도 무늬색이 핍·에이스·코트 장식까지 그대로 따라갑니다.
  // =========================================================================
  var SUIT_KEYS = ['S', 'H', 'D', 'C'];
  var PIP_BOX = { S: 20.6, H: 22, D: 20.4, C: 20.2 };
  var PIP_CENTER = { S: [12, 11.05], H: [12, 12.7], D: [12, 12], C: [12, 10.95] };

  // 정통 트럼프 핍 배열 [x, y, 회전(1=180°)] — 아래쪽 절반 핍은 180° 회전
  //  2: 상하 2 · 3: 세로 3 · 4: 네 모서리 · 5: 네 모서리+중앙 · 6: 좌우 3×2
  //  7: 6+상중 · 8: 6+상중하중 · 9: 좌우 4×2+중앙 · 10: 좌우 4×2+상중하중
  var PIP_LAYOUT = {
    2: [[50, 13, 0], [50, 83, 1]],
    3: [[50, 12.5, 0], [50, 48, 0], [50, 83, 1]],
    4: [[27, 13, 0], [73, 13, 0], [27, 68.5, 1], [73, 68.5, 1]],
    5: [[27, 13, 0], [73, 13, 0], [50, 40.75, 0], [27, 68.5, 1], [73, 68.5, 1]],
    6: [[27, 13, 0], [73, 13, 0], [27, 40.75, 0], [73, 40.75, 0], [27, 68.5, 1], [73, 68.5, 1]],
    7: [[27, 13, 0], [73, 13, 0], [50, 26.9, 0], [27, 40.75, 0], [73, 40.75, 0], [27, 68.5, 1], [73, 68.5, 1]],
    8: [[27, 13, 0], [73, 13, 0], [50, 26.9, 0], [27, 40.75, 0], [73, 40.75, 0], [50, 54.6, 1], [27, 68.5, 1], [73, 68.5, 1]],
    9: [[27, 13, 0], [73, 13, 0], [27, 31.5, 0], [73, 31.5, 0], [50, 40.75, 0], [27, 50, 1], [73, 50, 1], [27, 68.5, 1], [73, 68.5, 1]],
    10: [[27, 13, 0], [73, 13, 0], [50, 22.25, 0], [27, 31.5, 0], [73, 31.5, 0], [27, 50, 1], [73, 50, 1], [50, 59.25, 1], [27, 68.5, 1], [73, 68.5, 1]]
  };

  function pipEl(suitIdx, x, y, rot) {
    var k = SUIT_KEYS[suitIdx], c = PIP_CENTER[k], s = PIP_BOX[k] / 24;
    var tf = 'translate(' + x + ' ' + y + ')' + (rot ? ' rotate(180)' : '') +
      ' scale(' + s.toFixed(4) + ') translate(' + (-c[0]) + ' ' + (-c[1]) + ')';
    return '<g class="pip" transform="' + tf + '"><path class="cv-ink" d="' + SUIT_PATHS[k] + '"/></g>';
  }

  function pipArtSVG(rank, suitIdx) {
    var lay = PIP_LAYOUT[rank] || [];
    var s = '<svg class="pip-svg" viewBox="0 0 100 96" preserveAspectRatio="xMidYMid meet" aria-hidden="true">';
    for (var i = 0; i < lay.length; i++) s += pipEl(suitIdx, lay[i][0], lay[i][1], lay[i][2]);
    return s + '</svg>';
  }

  // ---- 에이스 장식 (클래식 카르투슈 프레임 + 스크롤 필리그리 + 왕관/보석 + 빅 에이스 심볼) ----
  function mirrorX(inner) { return '<g transform="translate(100 0) scale(-1 1)">' + inner + '</g>'; }

  // 배경 카르투슈(베사) — 스페이드 에이스용 이중선 장식 프레임
  var ACE_CARTOUCHE =
    '<path class="cv-frame-soft" d="M50 6.6C63 12.4 78.4 25 78.4 42.6 78.4 57 65.4 68.6 50 76.4 34.6 68.6 21.6 57 21.6 42.6 21.6 25 37 12.4 50 6.6Z"/>' +
    '<path class="cv-frame-softer" d="M50 9.8C61.4 14.8 75 26 75 42.4 75 55.2 63.4 65.8 50 72.8 36.6 65.8 25 55.2 25 42.4 25 26 38.6 14.8 50 9.8Z"/>' +
    '<path class="cv-gold" d="M50 78.6l2 2-2 2-2-2z"/>' +
    '<path class="cv-gold" d="M21.6 42.6l1.5 1.5-1.5 1.5-1.5-1.5z"/><path class="cv-gold" d="M78.4 42.6l1.5 1.5-1.5 1.5-1.5-1.5z"/>';

  // 스크롤 필리그리 (오른쪽 절반 — 왼쪽은 mirrorX 로 대칭)
  var ACE_SCROLL_R =
    '<path class="cv-stroke" d="M67.4 33.6C74 29.6 84.4 31 86.6 37.4c1.6 5.4-2.6 9.6-7 7.7-3.1-1.4-2.8-5.7.8-6.3 2.6-.4 4.2 1.7 3 3.7" stroke-width="1.5" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M79.6 44.6c3.4 1.4 6.4 4 8.2 7.4-3.8-.4-7.2-2-9.8-4.6" stroke-width="1.2" stroke-linecap="round"/>' +
    '<path class="cv-gold" d="M66.2 30C69.8 24.8 76.4 21.8 84.6 22.6c-3.4 3-7.4 5-11.6 5.8-2.4.5-4.4 1.1-6.8 1.6Z"/>' +
    '<path class="cv-gold" d="M73.6 25.4C76.4 21.8 81.8 19.4 87.6 19.8c-2.6 2.6-5.8 4.2-9.2 4.8Z"/>' +
    '<path class="cv-ink-soft" d="M67.2 58.6c4 3.4 10.4 4.4 15.8 2.6-3-2.8-6.8-4.2-11-4.4-1.8 0-3.4.6-4.8 1.8Z"/>' +
    '<path class="cv-gold" d="M82.8 14.4l1.3 2.9 2.9 1.3-2.9 1.3-1.3 2.9-1.3-2.9-2.9-1.3 2.9-1.3z"/>';

  var ACE_CROWN =
    '<path class="cv-gold cv-edge" d="M36 13.8C36.6 11 37 9.2 37.6 6.6 39.4 8.2 41.4 9.4 43.8 10.2 45.8 8 47.8 6.2 50 5.4c2.2.8 4.2 2.6 6.2 4.8 2.4-.8 4.4-2 6.2-3.6.6 2.6 1 4.4 1.6 7.2Z"/>' +
    '<rect class="cv-gold cv-edge" x="35.4" y="13.4" width="29.2" height="3.5" rx="1.1"/>' +
    '<circle class="cv-ink" cx="37.6" cy="5.9" r="1.25"/><circle class="cv-ink" cx="50" cy="4.2" r="1.45"/><circle class="cv-ink" cx="62.4" cy="5.9" r="1.25"/>' +
    '<circle class="cv-ink" cx="41.4" cy="15.15" r=".85"/><circle class="cv-paper" cx="45.8" cy="15.15" r=".75"/><circle class="cv-ink" cx="50" cy="15.15" r=".95"/><circle class="cv-paper" cx="54.2" cy="15.15" r=".75"/><circle class="cv-ink" cx="58.6" cy="15.15" r=".85"/>';

  var ACE_RIBBON =
    '<path class="cv-gold cv-edge" d="M38.6 82.6C43.2 85.4 56.8 85.4 61.4 82.6L61.4 87.8C56.8 90.6 43.2 90.6 38.6 87.8Z"/>' +
    '<path class="cv-stroke" d="M38.6 82.6C43.2 85.4 56.8 85.4 61.4 82.6" stroke-width=".9"/>' +
    '<path class="cv-paper" d="M46.8 85.8l1.1 1.4-1.1 1.4-1.1-1.4z"/><path class="cv-paper" d="M53.2 85.8l1.1 1.4-1.1 1.4-1.1-1.4z"/><circle class="cv-paper" cx="50" cy="87.2" r="1.1"/>' +
    '<path class="cv-gold cv-edge" d="M38.6 83.4 33.2 81.4 34.6 86.6 33 90.6 38.6 88.4Z"/><path class="cv-gold cv-edge" d="M61.4 83.4 66.8 81.4 65.4 86.6 67 90.6 61.4 88.4Z"/>';

  function aceArtSVG(suitIdx) {
    var k = SUIT_KEYS[suitIdx], d = SUIT_PATHS[k], cx = PIP_CENTER[k][0], cy = PIP_CENTER[k][1], s;
    var out = '<svg class="ace-svg" viewBox="0 0 100 96" preserveAspectRatio="xMidYMid meet" aria-hidden="true">';
    if (k === 'S') {
      s = 3.28;
      out += ACE_CARTOUCHE + ACE_CROWN + ACE_SCROLL_R + mirrorX(ACE_SCROLL_R) +
        '<g transform="translate(50 44.6) scale(' + s + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-ink" d="' + d + '"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.72).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-paper" d="' + d + '" stroke-width="1.05" opacity=".5"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.5).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-gold" d="' + d + '" stroke-width="1.5" opacity=".9"/></g>' +
        ACE_RIBBON;
    } else if (k === 'H') {
      s = 3.16;
      out += ACE_CARTOUCHE + ACE_CROWN + ACE_SCROLL_R + mirrorX(ACE_SCROLL_R) +
        '<g transform="translate(50 44.6) scale(' + s + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-ink" d="' + d + '"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.72).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-paper" d="' + d + '" stroke-width="1.05" opacity=".5"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.5).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-gold" d="' + d + '" stroke-width="1.5" opacity=".9"/></g>' +
        ACE_RIBBON;
    } else if (k === 'D') {
      s = 3.3;
      out += ACE_CARTOUCHE +
        '<path class="cv-gold cv-edge" d="M50 2.4l1.8 3.9 3.9 1.8-3.9 1.8-1.8 3.9-1.8-3.9-3.9-1.8 3.9-1.8z"/>' +
        ACE_SCROLL_R + mirrorX(ACE_SCROLL_R) +
        '<g transform="translate(50 45.4) scale(' + s + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-ink" d="' + d + '"/></g>' +
        '<g transform="translate(50 45.4) scale(' + (s * 0.72).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-paper" d="' + d + '" stroke-width="1.05" opacity=".55"/></g>' +
        '<path class="cv-stroke-paper" d="M50 17.4V73.4M23.6 45.4H76.4" stroke-width=".55" opacity=".45"/>' +
        '<g transform="translate(50 45.4) scale(' + (s * 0.34).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-gold" d="' + d + '" stroke-width="1.7"/></g>' +
        ACE_RIBBON;
    } else {
      s = 3.22;
      out += ACE_CARTOUCHE + ACE_CROWN + ACE_SCROLL_R + mirrorX(ACE_SCROLL_R) +
        '<circle class="cv-stroke-soft" cx="50" cy="44.6" r="30.4" stroke-width="1.1"/>' +
        '<circle class="cv-stroke-soft" cx="50" cy="44.6" r="32.8" stroke-width=".6" stroke-dasharray="1.5 2.6"/>' +
        '<g transform="translate(50 44.6) scale(' + s + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-ink" d="' + d + '"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.72).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-paper" d="' + d + '" stroke-width="1.05" opacity=".5"/></g>' +
        '<g transform="translate(50 44.6) scale(' + (s * 0.5).toFixed(3) + ') translate(' + (-cx) + ' ' + (-cy) + ')"><path class="cv-stroke-gold" d="' + d + '" stroke-width="1.5" opacity=".9"/></g>' +
        ACE_RIBBON;
    }
    return out + '</svg>';
  }

  // ---- J · Q · K 로열 코트 (상단 절반을 그려 180° 돌려 아래에 복제하는 더블엔드 구도) ----
  var COURT_FRAME =
    '<path class="cv-frame" d="M5 2H95V78.7H67V94H5Z"/>' +
    '<path class="cv-frame-in" d="M7.7 4.7H92.3V76H64.7V91.3H7.7Z"/>' +
    '<path class="cv-gold" d="M11.2 6.6l1.7 1.7-1.7 1.7-1.7-1.7z"/><path class="cv-gold" d="M88.8 6.6l1.7 1.7-1.7 1.7-1.7-1.7z"/>' +
    '<path class="cv-gold" d="M11.2 86l1.7 1.7-1.7 1.7-1.7-1.7z"/>' +
    '<path class="cv-stroke-soft" d="M8.6 12.4Q8.6 8.6 12.4 8.6M91.4 12.4Q91.4 8.6 87.6 8.6" stroke-width=".7"/>' +
    '<path class="cv-stroke-soft" d="M8.6 84.8Q8.6 88.8 12.6 88.8" stroke-width=".7"/>' +
    '<path class="cv-stroke-soft" d="M69.8 87.6Q69.8 90.2 72.4 90.2" stroke-width=".7"/>';

  // 왕관(King) — 아치·진주·보석 장식 금관
  var CR_KING =
    '<path class="cv-gold cv-edge" d="M31.8 15.4C32.6 12.8 32.8 11 33.2 8.8 35 10.4 37.4 11.8 39.8 12.6 43.4 10.2 46.8 8.2 50 7.6c3.2.6 6.6 2.6 10.2 5 2.4-.8 4.8-2.2 6.6-3.8.4 2.2.6 4 .8 6.6Z"/>' +
    '<path class="cv-stroke" d="M34.4 14.6C36.2 12 39.2 10.4 42.6 9.6M65.6 14.6C63.8 12 60.8 10.4 57.4 9.6" stroke-width=".65" opacity=".45"/>' +
    '<rect class="cv-gold cv-edge" x="30.8" y="13.6" width="38.4" height="4.2" rx="1.2"/>' +
    '<circle class="cv-ink" cx="33.2" cy="7.6" r="1.2"/><circle class="cv-ink" cx="50" cy="6.4" r="1.35"/><circle class="cv-ink" cx="66.8" cy="7.6" r="1.2"/>' +
    '<circle class="cv-ink" cx="36.8" cy="15.7" r=".9"/><circle class="cv-paper" cx="43.4" cy="15.7" r=".78"/><circle class="cv-ink" cx="50" cy="15.7" r="1"/><circle class="cv-paper" cx="56.6" cy="15.7" r=".78"/><circle class="cv-ink" cx="63.2" cy="15.7" r=".9"/>';

  // 티아라(Queen) — 진주 장식
  var CR_QUEEN =
    '<path class="cv-gold cv-edge" d="M34.4 17.6C35.2 15.2 35.6 13.2 36 10.4 37.8 12 40 13.4 42 14 44.8 12 47.4 10 50 7.8c2.6 2.2 5.2 4.2 8 6.2 2-.6 4.2-2 6-3.6.4 2.8.8 4.8 1.6 7.2Z"/>' +
    '<rect class="cv-gold cv-edge" x="34" y="15.8" width="32" height="4" rx="1.2"/>' +
    '<circle class="cv-ink" cx="36" cy="9.4" r="1.25"/><circle class="cv-ink" cx="50" cy="7.3" r="1.4"/><circle class="cv-ink" cx="64" cy="9.4" r="1.25"/>' +
    '<circle class="cv-paper" cx="39" cy="17.8" r=".8"/><circle class="cv-paper" cx="44.5" cy="17.8" r=".9"/><circle class="cv-paper" cx="50" cy="17.8" r="1"/><circle class="cv-paper" cx="55.5" cy="17.8" r=".9"/><circle class="cv-paper" cx="61" cy="17.8" r=".8"/>';

  // ----- KING -----
  var COURT_KING_HALF =
    // 망토
    '<path class="cv-ink" d="M27.4 48.4 29.4 42.2Q31.8 36.2 39.2 33.4L60.8 33.4Q68.2 36.2 70.6 42.2L72.6 48.4Z"/>' +
    '<path class="cv-stroke-gold" d="M31 46.4Q33.6 39.6 39.8 36" stroke-width="1.1" stroke-dasharray="1.3 1.5"/>' +
    '<path class="cv-stroke-gold" d="M69 46.4Q66.4 39.6 60.2 36" stroke-width="1.1" stroke-dasharray="1.3 1.5"/>' +
    // 견장(epaulette)
    '<path class="cv-gold cv-edge" d="M29.8 44.6Q32.4 36.6 41.4 34L42.2 37.4Q35.8 39.6 33.6 46.2Z"/>' +
    '<path class="cv-gold cv-edge" d="M70.2 44.6Q67.6 36.6 58.6 34L57.8 37.4Q64.2 39.6 66.4 46.2Z"/>' +
    '<circle class="cv-paper" cx="34.6" cy="41.4" r=".8"/><circle class="cv-paper" cx="37.2" cy="38.6" r=".8"/><circle class="cv-paper" cx="40.4" cy="36.8" r=".8"/>' +
    '<circle class="cv-paper" cx="65.4" cy="41.4" r=".8"/><circle class="cv-paper" cx="62.8" cy="38.6" r=".8"/><circle class="cv-paper" cx="59.6" cy="36.8" r=".8"/>' +
    // 로브 중앙 패널
    '<path class="cv-paper" d="M44 36 56 36 58.6 48.4 41.4 48.4Z"/>' +
    '<path class="cv-stroke" d="M44 36 41.4 48.4M56 36 58.6 48.4" stroke-width=".8"/>' +
    '<path class="cv-gold" d="M50 38.2l1.3 1.5-1.3 1.5-1.3-1.5z"/><path class="cv-gold" d="M50 46.2l1.3 1.4-1.3 1.4-1.3-1.4z"/>' +
    // 모피 깃 + 클래스프
    '<path class="cv-paper cv-outline" d="M38 32.6Q50 38.4 62 32.6L64.2 36.2Q50 43.8 35.8 36.2Z"/>' +
    '<path class="cv-ink" d="M41 35.1l1.1 1.1-1.1 1.1-1.1-1.1z"/><path class="cv-ink" d="M46.2 37.7l1.1 1.1-1.1 1.1-1.1-1.1z"/><path class="cv-ink" d="M53.8 37.7l1.1 1.1-1.1 1.1-1.1-1.1z"/><path class="cv-ink" d="M59 35.1l1.1 1.1-1.1 1.1-1.1-1.1z"/>' +
    '<circle class="cv-gold cv-edge" cx="50" cy="38.9" r="2.5"/>' +
    '<path class="cv-ink" d="M50 37.3l1.1 1.6-1.1 1.6-1.1-1.6z"/>' +
    // 허리 금띠
    '<rect class="cv-gold cv-edge" x="29.4" y="45.2" width="41.2" height="3.4" rx="1"/>' +
    '<path class="cv-ink" d="M50 44.6l1.7 1.7-1.7 1.7-1.7-1.7z"/>' +
    '<circle class="cv-paper" cx="36" cy="46.9" r=".8"/><circle class="cv-paper" cx="43" cy="46.9" r=".8"/><circle class="cv-paper" cx="57" cy="46.9" r=".8"/><circle class="cv-paper" cx="64" cy="46.9" r=".8"/>' +
    // 머리카락
    '<path class="cv-ink cv-edge-paper" d="M39 15.6Q32.6 20.2 33.2 27.4 33.8 33.8 38.2 37.4L43.4 39.4 43.4 15.6Z"/>' +
    '<path class="cv-ink cv-edge-paper" d="M61 15.6Q67.4 20.2 66.8 27.4 66.2 33.8 61.8 37.4L56.6 39.4 56.6 15.6Z"/>' +
    '<path class="cv-stroke-paper" d="M37.2 20.8Q34.8 25.6 37.2 30.6M39.8 22.8Q38.2 28 40.2 32.6" stroke-width=".75"/>' +
    '<path class="cv-stroke-paper" d="M62.8 20.8Q65.2 25.6 62.8 30.6M60.2 22.8Q61.8 28 59.8 32.6" stroke-width=".75"/>' +
    // 귀 · 얼굴
    '<circle class="cv-paper cv-outline" cx="40.6" cy="24" r="2.1"/>' +
    '<circle class="cv-paper cv-outline" cx="59.4" cy="24" r="2.1"/>' +
    '<path class="cv-paper cv-outline" d="M41.8 17.4C41.8 21.6 42.4 26 44 28.8 45.4 31.2 47.6 32.7 50 32.7s4.6-1.5 6-3.9c1.6-2.8 2.2-7.2 2.2-11.4 0-2.8-3.6-4.6-8.2-4.6s-8.2 1.8-8.2 4.6Z"/>' +
    // 눈썹 (테이퍼)
    '<path class="cv-ink" d="M43.4 20.3Q46.4 18.5 49.4 19.9 46.6 19.4 43.8 21.2Z"/>' +
    '<path class="cv-ink" d="M56.6 20.3Q53.6 18.5 50.6 19.9 53.4 19.4 56.2 21.2Z"/>' +
    // 눈 (눈꺼풀·눈동자)
    '<path class="cv-ink" d="M44.2 22.4Q46.5 20.4 48.8 22.4Q46.5 24.2 44.2 22.4Z"/>' +
    '<path class="cv-ink" d="M51.2 22.4Q53.5 20.4 55.8 22.4Q53.5 24.2 51.2 22.4Z"/>' +
    '<circle class="cv-paper" cx="46.5" cy="22.2" r=".5"/><circle class="cv-paper" cx="53.5" cy="22.2" r=".5"/>' +
    // 코 · 콧방울
    '<path class="cv-stroke" d="M50.1 22.7L49.5 26.5Q50.1 27.5 51.2 26.6" stroke-width=".9" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M48.3 27.1Q48.8 27.8 49.5 27.5M51.7 27.1Q51.2 27.8 50.5 27.5" stroke-width=".65" stroke-linecap="round"/>' +
    // 수염 · 콧수염
    '<path class="cv-ink cv-edge" d="M42.6 29.4C43.4 33.4 45.8 36.6 50 37.6c4.2-1 6.6-4.2 7.4-8.2-2 1.8-4.4 2.8-7.4 2.8s-5.4-1-7.4-2.8Z"/>' +
    '<path class="cv-stroke-paper" d="M47.4 34.6Q49 35.6 50.6 35.4M52.4 34.4Q53.4 34.8 54.2 34.2" stroke-width=".65"/>' +
    '<path class="cv-ink cv-edge-paper" d="M43.2 28.6Q46.6 26.4 50 27.8Q53.4 26.4 56.8 28.6Q54.8 30.4 52.8 31.4 51.2 30.3 50 30.1 48.8 30.3 47.2 31.4 45.2 30.4 43.2 28.6Z"/>' +
    CR_KING +
    // 검
    '<path class="cv-ink cv-edge-paper" d="M81.4 4.4 85.8 9.8 85.8 30.6 80.6 30.6 80.6 9.8Z"/>' +
    '<path class="cv-stroke-paper" d="M83.2 10.6V29.6" stroke-width=".7"/>' +
    '<path class="cv-stroke-paper" d="M82 12.4 82 28" stroke-width=".45" opacity=".7"/>' +
    '<rect class="cv-gold cv-edge" x="76.2" y="30.2" width="14" height="3.2" rx="1.4"/>' +
    '<circle class="cv-ink" cx="76.8" cy="31.8" r="1.1"/><circle class="cv-ink" cx="89.6" cy="31.8" r="1.1"/>' +
    '<rect class="cv-ink" x="81.4" y="33.2" width="5" height="8.2" rx="1.1"/>' +
    '<path class="cv-stroke-paper" d="M82.4 35.4H85.4M82.4 37.2H85.4M82.4 39H85.4" stroke-width=".6"/>' +
    '<circle class="cv-gold cv-edge" cx="83.9" cy="43.8" r="2.4"/>' +
    '<path class="cv-ink" d="M83.9 42.6l.9 1.2-.9 1.2-.9-1.2z"/>';

  // ----- QUEEN -----
  var COURT_QUEEN_HALF =
    // 드레스
    '<path class="cv-ink" d="M27.2 48.4 29.4 42.2Q31.8 36.2 39.4 33.4L60.6 33.4Q68.2 36.2 70.6 42.2L72.8 48.4Z"/>' +
    // 스탠딩 칼라(금)
    '<path class="cv-gold cv-edge" d="M36.8 34.6C31.4 31.2 28.6 27.2 28.8 21.6 32.6 24 36.4 27.4 39.8 31.8Z"/>' +
    '<path class="cv-gold cv-edge" d="M63.2 34.6C68.6 31.2 71.4 27.2 71.2 21.6 67.4 24 63.6 27.4 60.2 31.8Z"/>' +
    // 퍼프 소매 + 금 슬래시
    '<ellipse class="cv-ink cv-edge-paper" cx="33" cy="42.4" rx="5.8" ry="5.2"/>' +
    '<ellipse class="cv-ink cv-edge-paper" cx="67" cy="42.4" rx="5.8" ry="5.2"/>' +
    '<path class="cv-stroke-gold" d="M28.2 41.8Q33 38.6 37.8 41.8M28 44.4Q33 41.2 38 44.4" stroke-width=".95"/>' +
    '<path class="cv-stroke-gold" d="M71.8 41.8Q67 38.6 62.2 41.8M72 44.4Q67 41.2 62 44.4" stroke-width=".95"/>' +
    '<path class="cv-gold" d="M32.2 46.4l1.6 1.4-1.6 1.4-1.6-1.4z"/><path class="cv-gold" d="M67.8 46.4l1.6 1.4-1.6 1.4-1.6-1.4z"/>' +
    // 코르셋 보디스
    '<path class="cv-paper" d="M43.6 35.4 56.4 35.4 58.6 48.4 41.4 48.4Z"/>' +
    '<path class="cv-stroke" d="M43.6 35.4 41.4 48.4M56.4 35.4 58.6 48.4" stroke-width=".8"/>' +
    '<path class="cv-stroke-gold" d="M46.4 38 53.6 38M45.4 41.4 54.6 41.4M44.6 44.6 55.4 44.6" stroke-width=".95"/>' +
    // 네크라인 + 레이스
    '<path class="cv-paper cv-outline" d="M40.8 32.8Q50 41.2 59.2 32.8L60.4 35.2Q50 45.2 39.6 35.2Z"/>' +
    '<path class="cv-stroke-gold" d="M40.8 32.8Q50 41.2 59.2 32.8" stroke-width="1.25"/>' +
    '<circle class="cv-paper" cx="42.4" cy="34.9" r="1"/><circle class="cv-paper" cx="46.2" cy="37.5" r="1"/><circle class="cv-paper" cx="50" cy="38.6" r="1.1"/><circle class="cv-paper" cx="53.8" cy="37.5" r="1"/><circle class="cv-paper" cx="57.6" cy="34.9" r="1"/>' +
    // 진주 목걸이 + 펜던트
    '<path class="cv-stroke-gold" d="M43.6 36.2Q50 42.8 56.4 36.2" stroke-width=".7"/>' +
    '<circle class="cv-gold cv-edge" cx="50" cy="40.2" r="1.5"/>' +
    // 허리 금띠
    '<rect class="cv-gold cv-edge" x="29.6" y="45.2" width="40.8" height="3.4" rx="1"/>' +
    '<path class="cv-ink" d="M50 44.6l1.6 1.7-1.6 1.7-1.6-1.7z"/>' +
    '<circle class="cv-paper" cx="36.2" cy="46.9" r=".8"/><circle class="cv-paper" cx="43" cy="46.9" r=".8"/><circle class="cv-paper" cx="57" cy="46.9" r=".8"/><circle class="cv-paper" cx="63.8" cy="46.9" r=".8"/>' +
    // 긴 머리 (웨이브 컬)
    '<path class="cv-ink cv-edge-paper" d="M39.4 15.4Q31.8 20.4 32.4 29.4 33 36.2 36.6 40.4Q40.4 42.4 43.4 38.8L43.4 15.4Z"/>' +
    '<path class="cv-ink cv-edge-paper" d="M60.6 15.4Q68.2 20.4 67.6 29.4 67 36.2 63.4 40.4Q59.6 42.4 56.6 38.8L56.6 15.4Z"/>' +
    '<path class="cv-stroke-paper" d="M36.6 21Q34 27 36.4 32.4Q37.8 35.4 36.2 37.8M39.6 22.6Q38.6 28 40.4 32.8" stroke-width=".75"/>' +
    '<path class="cv-stroke-paper" d="M63.4 21Q66 27 63.6 32.4Q62.2 35.4 63.8 37.8M60.4 22.6Q61.4 28 59.6 32.8" stroke-width=".75"/>' +
    // 귀 · 얼굴
    '<circle class="cv-paper cv-outline" cx="40.8" cy="24" r="1.9"/>' +
    '<circle class="cv-paper cv-outline" cx="59.2" cy="24" r="1.9"/>' +
    '<path class="cv-paper cv-outline" d="M42 17.6C42 21.4 42.6 25.4 44 27.8 45.4 30 47.6 31.8 50 31.8s4.6-1.8 6-4c1.4-2.4 2-6.4 2-10.2 0-2.8-3.6-4.6-8-4.6s-8 1.8-8 4.6Z"/>' +
    // 눈썹 · 눈 · 속눈썹 · 코 · 입술
    '<path class="cv-stroke" d="M43.8 20.4Q46.5 18.7 49.2 20" stroke-width=".85" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M56.2 20.4Q53.5 18.7 50.8 20" stroke-width=".85" stroke-linecap="round"/>' +
    '<path class="cv-ink" d="M44.4 22.5Q46.6 20.7 48.8 22.5Q46.6 24.1 44.4 22.5Z"/>' +
    '<path class="cv-ink" d="M51.2 22.5Q53.4 20.7 55.6 22.5Q53.4 24.1 51.2 22.5Z"/>' +
    '<circle class="cv-paper" cx="46.6" cy="22.3" r=".45"/><circle class="cv-paper" cx="53.4" cy="22.3" r=".45"/>' +
    '<path class="cv-stroke" d="M44 22.1L42.5 21.2M56 22.1L57.5 21.2" stroke-width=".75" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M50.1 22.8L49.5 26.3Q50.1 27.3 51.2 26.5" stroke-width=".85" stroke-linecap="round"/>' +
    '<path class="cv-ink" d="M47.2 28.6Q50 27.2 52.8 28.6Q51.6 30.4 50 30.4 48.4 30.4 47.2 28.6Z"/>' +
    '<path class="cv-stroke-paper" d="M48.4 29.2Q50 30 51.6 29.2" stroke-width=".5"/>' +
    CR_QUEEN +
    // 장미 (오른쪽)
    '<path class="cv-stroke" d="M83.4 47Q80.8 34 83.2 21" stroke-width="1.3" stroke-linecap="round"/>' +
    '<path class="cv-gold cv-edge" d="M83 37.4C78.4 36 75.2 32.6 73.8 27.8c4.2 1 7.4 3.4 9.4 7Z"/>' +
    '<path class="cv-gold cv-edge" d="M83.4 32.4C88 30.6 90.8 27 91.4 22c-4.2 1.4-7.2 4-8.6 8Z"/>' +
    '<path class="cv-stroke" d="M82.6 40.2q-1.8-1.2-3-2.4M84 44.2q1.8-.8 2.8-1.8" stroke-width=".7"/>' +
    '<g transform="translate(83.2 15.2)">' +
      '<circle class="cv-ink" r="7"/>' +
      '<g class="cv-stroke-paper" stroke-width=".85" fill="none">' +
        '<path d="M0 0C-2.6-2.2-2.6-5.8 0-6.6 2.6-5.8 2.6-2.2 0 0Z"/>' +
        '<path d="M0 0C-2.6-2.2-2.6-5.8 0-6.6 2.6-5.8 2.6-2.2 0 0Z" transform="rotate(72)"/>' +
        '<path d="M0 0C-2.6-2.2-2.6-5.8 0-6.6 2.6-5.8 2.6-2.2 0 0Z" transform="rotate(144)"/>' +
        '<path d="M0 0C-2.6-2.2-2.6-5.8 0-6.6 2.6-5.8 2.6-2.2 0 0Z" transform="rotate(216)"/>' +
        '<path d="M0 0C-2.6-2.2-2.6-5.8 0-6.6 2.6-5.8 2.6-2.2 0 0Z" transform="rotate(288)"/>' +
        '<circle r="2.6"/>' +
      '</g>' +
      '<circle class="cv-gold" r="1.5"/>' +
    '</g>';

  // ----- JACK -----
  var COURT_JACK_HALF =
    // 더블릿
    '<path class="cv-ink" d="M27.4 48.4 29.6 42Q32 36.2 39.4 33.4L60.6 33.4Q68 36.2 70.4 42L72.6 48.4Z"/>' +
    '<path class="cv-stroke-gold" d="M31 44.4 36.4 40.2M32.4 46.8 37.8 42.6" stroke-width="1.15"/>' +
    '<path class="cv-stroke-gold" d="M69 44.4 63.6 40.2M67.6 46.8 62.2 42.6" stroke-width="1.15"/>' +
    // V 깃(종이) + 줄무늬
    '<path class="cv-paper cv-outline" d="M42.6 33 50 41.8 57.4 33 60 34.2 50 46.2 40 34.2Z"/>' +
    '<path class="cv-stroke" d="M45 36.6H55M46.4 38.8H53.6" stroke-width=".8"/>' +
    // 대각선 어깨띠 (금) + 점선
    '<path class="cv-stroke-gold2" d="M33.4 39.2 66.6 46.6" stroke-width="3.5" fill="none"/>' +
    '<path class="cv-stroke" d="M32.6 38.6 67.4 47.2" stroke-width=".6" opacity=".55"/>' +
    '<path class="cv-stroke-paper" d="M36 40.4 64 47.3" stroke-width=".75" stroke-dasharray="1.1 1.5"/>' +
    // 허리 금띠
    '<rect class="cv-gold cv-edge" x="29.6" y="45.2" width="40.8" height="3.4" rx="1"/>' +
    '<circle class="cv-paper" cx="37" cy="46.9" r=".8"/><circle class="cv-paper" cx="50" cy="46.9" r=".95"/><circle class="cv-paper" cx="63" cy="46.9" r=".8"/>' +
    // 머리카락 (짧은 곱슬)
    '<path class="cv-ink cv-edge-paper" d="M39.4 15.6Q33 19.8 33.6 26.4 34.2 31.4 38 34.6L43.4 36.4 43.4 15.6Z"/>' +
    '<path class="cv-ink cv-edge-paper" d="M60.6 15.6Q67 19.8 66.4 26.4 65.8 31.4 62 34.6L56.6 36.4 56.6 15.6Z"/>' +
    '<path class="cv-stroke-paper" d="M37.2 20.8Q35.4 25.4 37.8 29.6M39.8 22.4Q38.4 26.6 40.2 30.4" stroke-width=".75"/>' +
    '<path class="cv-stroke-paper" d="M62.8 20.8Q64.6 25.4 62.2 29.6M60.2 22.4Q61.6 26.6 59.8 30.4" stroke-width=".75"/>' +
    // 귀 · 얼굴
    '<circle class="cv-paper cv-outline" cx="40.6" cy="24" r="2"/>' +
    '<circle class="cv-paper cv-outline" cx="59.4" cy="24" r="2"/>' +
    '<path class="cv-paper cv-outline" d="M41.8 17.2C41.8 21.4 42.4 25.8 44 28.4 45.4 30.8 47.6 32.3 50 32.3s4.6-1.5 6-3.9c1.6-2.6 2.2-7 2.2-11.2 0-2.8-3.6-4.6-8.2-4.6s-8.2 1.8-8.2 4.6Z"/>' +
    // 눈썹 · 눈 · 코 · 미소
    '<path class="cv-stroke" d="M44 20.3Q46.5 18.6 49 19.9" stroke-width=".95" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M56 20.3Q53.5 18.6 51 19.9" stroke-width=".95" stroke-linecap="round"/>' +
    '<path class="cv-ink" d="M44.4 22.5Q46.6 20.7 48.8 22.5Q46.6 24.1 44.4 22.5Z"/>' +
    '<path class="cv-ink" d="M51.2 22.5Q53.4 20.7 55.6 22.5Q53.4 24.1 51.2 22.5Z"/>' +
    '<circle class="cv-paper" cx="46.6" cy="22.3" r=".45"/><circle class="cv-paper" cx="53.4" cy="22.3" r=".45"/>' +
    '<path class="cv-stroke" d="M50.1 22.9L49.5 26.4Q50.1 27.4 51.2 26.5" stroke-width=".85" stroke-linecap="round"/>' +
    '<path class="cv-stroke" d="M46.6 28.9Q50 30.8 53.4 28.9" stroke-width="1.1" stroke-linecap="round"/>' +
    '<path class="cv-stroke-paper" d="M48 30.1Q50 31 52 30.1" stroke-width=".5"/>' +
    // 깃털 모자
    '<path class="cv-ink cv-edge-paper" d="M35 16.8C35 10.8 41.8 7.8 50 7.8s15 3 15 9Z"/>' +
    '<path class="cv-stroke-paper" d="M39.4 13.4Q41.6 10.4 45.4 9.2M60.6 13.4Q58.4 10.4 54.6 9.2" stroke-width=".7"/>' +
    '<rect class="cv-gold cv-edge" x="33.4" y="14.8" width="33.2" height="4.2" rx="1.4"/>' +
    '<circle class="cv-paper" cx="38.6" cy="16.9" r=".85"/><circle class="cv-ink" cx="44.2" cy="16.9" r=".85"/><circle class="cv-paper" cx="50" cy="16.9" r=".95"/><circle class="cv-ink" cx="55.8" cy="16.9" r=".85"/><circle class="cv-paper" cx="61.4" cy="16.9" r=".85"/>' +
    '<path class="cv-ink cv-edge-paper" d="M40.6 14.4C39.4 11 37.6 8.8 34.6 7.6c2 1.8 3.4 4.2 4.2 7.4 1-.4 1.4-.6 1.8-.6Z"/>' +
    '<path class="cv-stroke-paper" d="M38.8 12.6C37.4 10.4 36 9 34.8 8.4" stroke-width=".65"/>' +
    // 창/도끼
    '<rect class="cv-ink" x="82.6" y="8.8" width="2.4" height="37.6" rx="1"/>' +
    '<path class="cv-ink cv-edge-paper" d="M83.8 5.8 86.8 11.8 80.8 11.8Z"/>' +
    '<path class="cv-ink cv-edge-paper" d="M84.8 13C87.4 12.6 90 13.4 91.6 15 90.2 17.4 88.2 19.2 85.8 20.2L84.8 19.4Z"/>' +
    '<path class="cv-stroke-paper" d="M86.4 14.8C87.6 15.2 88.6 15.8 89.4 16.6" stroke-width=".6"/>' +
    '<path class="cv-gold cv-edge" d="M84.6 21.8 88.2 22.6 87.8 25.2 84.6 24.6Z"/>';

  function courtArtSVG(rank) {
    var half = rank === 11 ? COURT_JACK_HALF : rank === 12 ? COURT_QUEEN_HALF : COURT_KING_HALF;
    return '<svg class="court-svg" viewBox="0 0 100 96" preserveAspectRatio="xMidYMid meet" aria-hidden="true">' +
      COURT_FRAME +
      '<g class="court-fig">' + half + '</g>' +
      '<g class="court-fig" transform="translate(100 96) scale(-1 -1)">' + half + '</g>' +
      '</svg>';
  }

  function cardArtSVG(rank, suitIdx) {
    if (rank === 1) return '<span class="c-mid ace-art">' + aceArtSVG(suitIdx) + '</span>';
    if (rank >= 11) return '<span class="c-mid court-emblem">' + courtArtSVG(rank) + '</span>';
    return '<span class="c-mid pip-field">' + pipArtSVG(rank, suitIdx) + '</span>';
  }

  function suitSVG(s) {
    var k = typeof s === 'number' ? SUITS[s].k : s;
    return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[k] + '"/></svg>';
  }
  function isRed(s) { return s === 1 || s === 2; }
  function cardName(c) { return RANK[c.r] + SUITS[c.s].k; }
  function cardText(c) { return RANK[c.r] + (c.s === 0 ? '♠' : c.s === 1 ? '♥' : c.s === 2 ? '♦' : '♣'); }

  // 52장 트럼프 덱 (id: '1-0' ... '13-3') — suit 0=스페이드, 1=하트, 2=다이아, 3=클럽
  function makeDeck(copies) {
    copies = copies || 1;
    var deck = [];
    for (var c = 0; c < copies; c++) {
      for (var s = 0; s < 4; s++) {
        for (var r = 1; r <= 13; r++) deck.push({ id: r + '-' + s + (c ? '-' + c : ''), r: r, s: s });
      }
    }
    return deck;
  }

  // ---- 시드 난수 (결정론적: 같은 번호 → 같은 판) ----
  function mulberry32(a) {
    a = a >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function hashStr(str) {
    var h = 2166136261 >>> 0;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }
  function shuffle(arr, rng) {
    for (var i = arr.length - 1; i > 0; i--) {
      var j = Math.floor(rng() * (i + 1));
      var t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  }

  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function dateKey(d) {
    d = d || new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }
  function prevDateKey(d) {
    var x = d ? new Date(d.getTime()) : new Date();
    x.setDate(x.getDate() - 1);
    return dateKey(x);
  }
  function dateLabel(key) {
    var p = key.split('-');
    return Number(p[1]) + '월 ' + Number(p[2]) + '일';
  }
  function dailyNumber(game, dk) {
    dk = dk || dateKey();
    return (hashStr('minddeck:' + game + ':' + dk) % 1000000) + 1;
  }
  function dailySeedInt(game, dk) {
    dk = dk || dateKey();
    return hashStr('minddeck:' + game + ':' + dk) >>> 0;
  }

  // ---- localStorage 래퍼 ----
  var PREFIX = 'md:';
  function readJSON(key, fallback) {
    try {
      var raw = window.localStorage.getItem(PREFIX + key);
      if (!raw) return fallback;
      var v = JSON.parse(raw);
      return v == null ? fallback : v;
    } catch (e) { return fallback; }
  }
  function writeJSON(key, value) {
    try { window.localStorage.setItem(PREFIX + key, JSON.stringify(value)); } catch (e) { /* 저장 불가 환경 무시 */ }
  }
  function get(key, fallback) { return readJSON(key, fallback); }
  function set(key, value) { writeJSON(key, value); }

  // ---- 통계·기록 ----
  var STATS_KEY = 'stats';
  var RECENT_KEY = 'recent';
  var DAY_KEEP = 21; // 일자별 전적 보관 일수(오늘 화면용 · 누적은 byMode에 계속 보관)
  var GAME_IDS = ['freecell', 'klondike', 'spider', 'pyramid', 'sudoku', 'minesweeper', 'mahjong', 'shisensho', 'gomoku', 'kakuro', 'nonogram', 'memory'];
  // 점수형 게임(한 판 종료 시 최고 점수 기록을 따로 보관하는 게임): 게임 id → 설정 키
  var SCORE_BEST_KEY = {};
  function isScoreGame(game) { return !!SCORE_BEST_KEY[game]; }
  // 게임별 난이도·모드 구분 (홈 '게임 전적'과 게임 내 기록이 같은 기준을 쓴다)
  var GAME_MODES = {
    freecell: [ { id: 'standard', name: '기본' }, { id: 'daily', name: '오늘의 도전' } ],
    klondike: [ { id: '1', name: '1장' }, { id: '3', name: '3장' } ],
    spider: [ { id: '1', name: '1무늬' }, { id: '2', name: '2무늬' }, { id: '4', name: '4무늬' } ],
    sudoku: [ { id: 'easy', name: '쉬움' }, { id: 'medium', name: '보통' }, { id: 'hard', name: '어려움' } ],
    minesweeper: [ { id: 'beginner', name: '초급' }, { id: 'intermediate', name: '중급' }, { id: 'expert', name: '고급' }, { id: 'daily', name: '오늘의 도전' } ],
    mahjong: [ { id: 'turtle', name: '거북이' }, { id: 'fortress', name: '성' }, { id: 'pyramid', name: '피라미드' } ],
    pyramid: [ { id: 'standard', name: '기본' }, { id: 'daily', name: '오늘의 도전' } ],
    shisensho: [ { id: 'standard', name: '기본' }, { id: 'daily', name: '오늘의 도전' } ],
    gomoku: [ { id: 'easy', name: 'AI 초급' }, { id: 'medium', name: 'AI 중급' }, { id: 'expert', name: 'AI 고급' } ],
    kakuro: [ { id: 'easy', name: '입문 5×5' }, { id: 'medium', name: '보통 7×7' }, { id: 'hard', name: '어려움 9×9' }, { id: 'daily', name: '오늘의 도전' } ],
    nonogram: [ { id: 'easy', name: '입문 5×5' }, { id: 'medium', name: '보통 10×10' }, { id: 'hard', name: '어려움 15×15' } ],
    memory: [ { id: 'easy', name: '쉬움 4×3' }, { id: 'normal', name: '보통 4×4' }, { id: 'hard', name: '어려움 6×4' }, { id: 'daily', name: '오늘의 도전' } ]
  };
  var LEGACY_MODE = 'legacy';
  function blankModeEntry() { return { wins: 0, losses: 0, bestTime: null, bestScore: null, bestMoves: null }; }
  // opts.mode/daily를 게임별 난이도(모드) 키 하나로 정규화한다.
  function normalizeMode(game, opts) {
    opts = opts || {};
    var mode = opts.mode == null ? null : String(opts.mode);
    if (game === 'freecell' || game === 'shisensho') {
      if (mode === 'daily' || mode === 'standard') return mode;
      return opts.daily ? 'daily' : 'standard';
    }
    if (game === 'klondike') return mode === '3' ? '3' : '1';
    if (game === 'spider') return (mode === '2' || mode === '4') ? mode : '1';
    if (game === 'sudoku') {
      if (mode === 'daily') return 'medium'; // 오늘의 퍼즐(힌트 32개)은 보통 난이도와 같다
      return (mode === 'easy' || mode === 'hard') ? mode : 'medium';
    }
    if (game === 'minesweeper') {
      if (mode === 'daily' || opts.daily) return 'daily'; // 오늘의 도전(초급 9×9 고정 판)은 별도 모드로 기록
      return (mode === 'intermediate' || mode === 'expert') ? mode : 'beginner';
    }
    if (game === 'mahjong') return (mode === 'fortress' || mode === 'pyramid') ? mode : 'turtle';
    if (game === 'gomoku') return (mode === 'easy' || mode === 'expert') ? mode : 'medium';
    if (game === 'pyramid') {
      if (mode === 'daily' || mode === 'standard') return mode;
      return opts.daily ? 'daily' : 'standard';
    }
    if (game === 'nonogram') {
      if (mode === 'daily') return 'medium'; // 오늘의 퍼즐은 보통(10×10)과 같다
      return (mode === 'easy' || mode === 'hard') ? mode : 'medium';
    }
    if (game === 'memory') {
      if (mode === 'daily' || opts.daily) return 'daily';
      return (mode === 'easy' || mode === 'hard') ? mode : 'normal';
    }
    if (game === 'kakuro') {
      if (mode === 'daily' || opts.daily) return 'daily';
      return (mode === 'easy' || mode === 'hard') ? mode : 'medium';
    }
    return mode || 'default';
  }
  function touchMode(container, game, mode) {
    if (!container[game]) container[game] = {};
    if (!container[game][mode]) container[game][mode] = blankModeEntry();
    return container[game][mode];
  }
  // 2026-12-24e: 모드별 최고 기록에 점수(최고점) · 이동 수(최소 이동)도 함께 남깁니다.
  function bumpMode(entry, result, time, score, moves) {
    if (result === 'lose') { entry.losses = (entry.losses || 0) + 1; return; }
    entry.wins = (entry.wins || 0) + 1;
    if (typeof time === 'number' && time >= 0 && (entry.bestTime == null || time < entry.bestTime)) entry.bestTime = time;
    if (typeof score === 'number' && score >= 0 && (entry.bestScore == null || score > entry.bestScore)) entry.bestScore = score;
    if (typeof moves === 'number' && moves > 0 && (entry.bestMoves == null || moves < entry.bestMoves)) entry.bestMoves = moves;
  }
  function pruneByDay(s) {
    if (!s.byDay) return;
    var keys = Object.keys(s.byDay).sort();
    while (keys.length > DAY_KEEP) delete s.byDay[keys.shift()];
  }
  // 예전 형식(md:stats의 게임별 합계만 있던 기록)을 모드별 전적과 호환한다.
  // 모드를 알 수 없는 예전 승리·패배는 LEGACY_MODE('이전 기록')로 보존해 합계에서 유실되지 않게 한다.
  function migrateModes(s) {
    var changed = false;
    if (!s.byMode || typeof s.byMode !== 'object') { s.byMode = {}; changed = true; }
    if (!s.byDay || typeof s.byDay !== 'object') { s.byDay = {}; changed = true; }
    GAME_IDS.forEach(function (game) {
      var g = s[game] || {};
      var mm = s.byMode[game] || (s.byMode[game] = {});
      var modeWins = 0, modeLosses = 0;
      for (var mk in mm) {
        if (mk === LEGACY_MODE) continue;
        modeWins += mm[mk].wins || 0;
        modeLosses += mm[mk].losses || 0;
      }
      var legacyWins = Math.max(0, (g.wins || 0) - modeWins);
      var legacyLosses = Math.max(0, (g.losses || 0) - modeLosses);
      // 예전 sudoku·minesweeper 최고 기록(난이도별 객체)을 모드별 최고 기록으로 옮겨 둔다.
      // 예전 기록에는 모드별 승수가 없으므로, 승수가 남아 있는 모드에만 모드 최고 기록으로 붙이고
      // 나머지는 아래 '이전 기록'(legacy) 행의 최고 기록으로만 보존한다.
      if (g.bestTime && typeof g.bestTime === 'object') {
        for (var bk in g.bestTime) {
          var tm = (game === 'sudoku' && bk === 'daily') ? 'medium' : bk;
          var bt = g.bestTime[bk];
          if (typeof bt !== 'number') continue;
          var tEntry = mm[tm];
          if (tEntry && (tEntry.wins || 0) > 0) {
            if (tEntry.bestTime == null || bt < tEntry.bestTime) { tEntry.bestTime = bt; changed = true; }
          } else if (!legacyWins && !legacyLosses) {
            tEntry = mm[tm] || (mm[tm] = blankModeEntry());
            if (tEntry.bestTime == null || bt < tEntry.bestTime) { tEntry.bestTime = bt; changed = true; }
          }
        }
      }
      if (legacyWins || legacyLosses) {
        var lg = mm[LEGACY_MODE] || (mm[LEGACY_MODE] = blankModeEntry());
        var lBest = (typeof g.bestTime === 'number') ? g.bestTime : null;
        if (g.bestTime && typeof g.bestTime === 'object') {
          for (var bk2 in g.bestTime) {
            if (typeof g.bestTime[bk2] === 'number' && (lBest == null || g.bestTime[bk2] < lBest)) lBest = g.bestTime[bk2];
          }
        }
        if (lg.wins !== legacyWins || lg.losses !== legacyLosses || lBest !== lg.bestTime) {
          lg.wins = legacyWins; lg.losses = legacyLosses; lg.bestTime = lBest; changed = true;
        }
      } else if (mm[LEGACY_MODE]) {
        delete mm[LEGACY_MODE]; changed = true;
      }
    });
    return changed;
  }
  function blankStats() {
    return {
      freecell: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      klondike: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      spider:   { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      sudoku:   { wins: 0, bestTime: {} },
      minesweeper: { wins: 0, bestTime: {} },
      mahjong: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      shisensho: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      gomoku: { wins: 0, losses: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      kakuro: { wins: 0, bestTime: {} },
      pyramid: { wins: 0, streak: 0, bestStreak: 0, bestTime: null, lastWinDate: '' },
      nonogram: { wins: 0, bestTime: {} },
      memory: { wins: 0, bestTime: {} },
      byMode: {},
      byDay: {},
      daily: {}
    };
  }
  function getStats() {
    var s = readJSON(STATS_KEY, null);
    if (!s || typeof s !== 'object') s = blankStats();
    var b = blankStats();
    for (var k in b) if (s[k] == null) s[k] = b[k];
    if (migrateModes(s)) saveStats(s);
    return s;
  }
  function saveStats(s) { writeJSON(STATS_KEY, s); }

  // 승리 기록. opts: { time(초), score(점), moves(이동), noHint(불리언), mode(문자열), daily(불리언), dateKey, label }
  //  · 돌려주는 값: 이번 판이 직전 기록보다 얼마나 나아졌는지(info) — 결과 모달의 ‘새 최고 기록!’ 강조에 씁니다.
  function recordWin(game, opts) {
    if (typeof TUT !== 'undefined' && TUT.active) return null; // 배우기 중에는 전적을 건드리지 않습니다(격리)
    opts = opts || {};
    var s = getStats();
    var g = s[game] || (s[game] = { wins: 0 });
    var dk = opts.dateKey || dateKey();
    var mode = normalizeMode(game, opts);
    g.wins = (g.wins || 0) + 1;
    if (game === 'freecell' || game === 'klondike' || game === 'spider' || game === 'pyramid' || game === 'mahjong' || game === 'shisensho' || game === 'gomoku') {
      if (g.lastWinDate === dk || g.lastWinDate === prevDateKey(new Date(dk + 'T12:00:00'))) {
        g.streak = (g.streak || 0) + 1;
      } else g.streak = 1;
      g.bestStreak = Math.max(g.bestStreak || 0, g.streak);
      g.lastWinDate = dk;
    }
    if (typeof opts.time === 'number' && opts.time >= 0) {
      if (game === 'sudoku' || game === 'minesweeper' || game === 'nonogram') {
        if (!g.bestTime) g.bestTime = {};
        var mk = opts.mode || 'default';
        if (g.bestTime[mk] == null || opts.time < g.bestTime[mk]) g.bestTime[mk] = opts.time;
      } else {
        if (g.bestTime == null || opts.time < g.bestTime) g.bestTime = opts.time;
      }
    }
    // 난이도(모드)별 누적 · 오늘 전적 (갱신 직전의 모드별 최고 기록을 먼저 기억)
    var prevEntry = (s.byMode && s.byMode[game] && s.byMode[game][mode]) || null;
    var prevBest = {
      time: prevEntry && typeof prevEntry.bestTime === 'number' ? prevEntry.bestTime : null,
      score: prevEntry && typeof prevEntry.bestScore === 'number' ? prevEntry.bestScore : null,
      moves: prevEntry && typeof prevEntry.bestMoves === 'number' ? prevEntry.bestMoves : null
    };
    bumpMode(touchMode(s.byMode, game, mode), 'win', opts.time, opts.score, opts.moves);
    if (!s.byDay[dk]) s.byDay[dk] = {};
    bumpMode(touchMode(s.byDay[dk], game, mode), 'win', opts.time, opts.score, opts.moves);
    pruneByDay(s);
    if (opts.daily) {
      if (!s.daily) s.daily = {};
      if (!s.daily[dk]) s.daily[dk] = {};
      s.daily[dk][game] = 'win';
    }
    saveStats(s);
    addRecent({ game: game, mode: mode, label: opts.label || GAME_NAMES[game] || game, result: 'win', time: opts.time, date: dk, daily: !!opts.daily });
    // 새 최고 기록 비교
    var info = {
      newTime: false, timeDelta: 0, firstTime: false,
      newScore: false, scoreDelta: 0, firstScore: false,
      newMoves: false, movesDelta: 0, firstMoves: false,
      prevBestTime: prevBest.time
    };
    if (typeof opts.time === 'number' && opts.time >= 0) {
      if (prevBest.time == null) { info.newTime = true; info.firstTime = true; }
      else if (opts.time < prevBest.time) { info.newTime = true; info.timeDelta = prevBest.time - opts.time; }
    }
    if (typeof opts.score === 'number' && opts.score >= 0) {
      if (prevBest.score == null) { info.newScore = true; info.firstScore = true; }
      else if (opts.score > prevBest.score) { info.newScore = true; info.scoreDelta = opts.score - prevBest.score; }
    }
    if (typeof opts.moves === 'number' && opts.moves > 0) {
      if (prevBest.moves == null) { info.newMoves = true; info.firstMoves = true; }
      else if (opts.moves < prevBest.moves) { info.newMoves = true; info.movesDelta = prevBest.moves - opts.moves; }
    }
    // 배지 · 연속 달성(도파민 업그레이드 2026-12-24e)
    try {
      var totalWins = 0, clearedGames = 0;
      GAME_IDS.forEach(function (gid) { var w = (s[gid] && s[gid].wins) || 0; totalWins += w; if (w > 0) clearedGames++; });
      if (totalWins >= 1) awardBadge('first-win');
      if (opts.noHint) awardBadge('no-hint');
      if (game === 'gomoku' && totalWins > 0 && ((s.gomoku && s.gomoku.wins) || 0) >= 3) awardBadge('gomoku3');
      if (opts.daily) { awardBadge('daily-first'); markStreak('daily', dk); }
      if ((game === 'freecell' || game === 'klondike' || game === 'spider' || game === 'pyramid') && typeof opts.time === 'number' && opts.time <= 180) awardBadge('speedster');
      if (clearedGames >= 5) awardBadge('explorer');
      if (totalWins >= 10) awardBadge('veteran');
    } catch (eBadge) { /* 배지 실패는 기록에 영향 없음 */ }
    // 20261225h · 도파민 보상 4종 — 두뇌 점수(XP)·티어 승급 · 테마 해금 · 직전 기록 추월 연출
    try {
      info.xp = xpForWin(game, opts, info);
      var xpRes = addBrainXp(info.xp, { reason: 'win:' + game, game: game });
      if (xpRes) { info.xpTotal = xpRes.xp; info.tier = xpRes.tier; info.tierUp = xpRes.tierUp; }
      var ov = overtakeInfo(info);
      if (ov) { info.overtake = ov; overtakeFx(info, game); }
      info.unlocked = checkUnlocks({});
      checkBackupNudge();
    } catch (eReward) { /* 보상 계산 실패는 기록에 영향 없음 */ }
    challengeStop(true);
    notifyStatsChanged();
    return info;
  }
  function recordLose(game, opts) {
    if (typeof TUT !== 'undefined' && TUT.active) return; // 배우기 중에는 전적을 건드리지 않습니다(격리)
    opts = opts || {};
    var dk = opts.dateKey || dateKey();
    var s = getStats();
    var g = s[game] || (s[game] = { wins: 0 });
    var mode = normalizeMode(game, opts);
    g.losses = (g.losses || 0) + 1;
    if (g.streak) g.streak = 0; // 패배 시 연승 초기화
    bumpMode(touchMode(s.byMode, game, mode), 'lose', opts.time);
    if (!s.byDay[dk]) s.byDay[dk] = {};
    bumpMode(touchMode(s.byDay[dk], game, mode), 'lose', opts.time);
    pruneByDay(s);
    saveStats(s);
    addRecent({ game: game, mode: mode, label: opts.label || GAME_NAMES[game] || game, result: 'lose', time: opts.time, date: dk, daily: !!opts.daily });
    challengeStop(true);
    notifyStatsChanged();
  }
  // 진행 중인 판을 버리고 새 게임을 시작할 때 연승 초기화
  function resetStreak(game) {
    var s = getStats();
    if (s[game] && s[game].streak) { s[game].streak = 0; saveStats(s); }
  }
  function addRecent(entry) {
    var list = readJSON(RECENT_KEY, []);
    if (!Array.isArray(list)) list = [];
    entry.ts = Date.now();
    list.unshift(entry);
    if (list.length > 8) list = list.slice(0, 8);
    writeJSON(RECENT_KEY, list);
  }
  function getRecent() {
    var list = readJSON(RECENT_KEY, []);
    return Array.isArray(list) ? list : [];
  }
  function isDailyDone(game, dk) {
    var s = getStats();
    return !!(s.daily && s.daily[dk || dateKey()] && s.daily[dk || dateKey()][game] === 'win');
  }

  // ---- 20261225c · 클리어한 판 중복 방지 ----
  //  한 판을 클리어/종료하면 그 시드를 게임별로 기억(md:<game>:cleared)해 두고,
  //  일반 진입에서 오늘의 도전을 이미 깼으면 같은 판을 다시 열지 않고 새 무작위 판을 엽니다.
  var CLEARED_KEEP = 120;
  function clearedSeeds(game) {
    var a = get(game + ':cleared', []);
    return Array.isArray(a) ? a : [];
  }
  function markClearedSeed(game, seed) {
    if (seed == null || !isFinite(+seed)) return;
    seed = (+seed) >>> 0;
    var a = clearedSeeds(game).filter(function (x) { return ((+x) >>> 0) !== seed; });
    a.push(seed);
    if (a.length > CLEARED_KEEP) a = a.slice(a.length - CLEARED_KEEP);
    set(game + ':cleared', a);
  }
  function seedWasCleared(game, seed) {
    if (seed == null) return false;
    var v = (+seed) >>> 0, a = clearedSeeds(game);
    for (var i = 0; i < a.length; i++) if (((+a[i]) >>> 0) === v) return true;
    return false;
  }
  // 새 무작위 시드 — 이미 클리어한 시드·오늘의 도전 시드(이미 깼을 때)를 피해 고릅니다.
  function freshSeed(game, max) {
    max = max || 1000000;
    var dn = dailyNumber(game) >>> 0;
    var dd = (isDailyDone(game) || seedWasCleared(game, dn)) ? dn : null;
    for (var i = 0; i < 60; i++) {
      var s = 1 + Math.floor(Math.random() * max);
      if (dd != null && s === dd) continue;
      if (seedWasCleared(game, s)) continue;
      return s;
    }
    return 1 + Math.floor(Math.random() * max);
  }
  // 일반 진입(저장 복원·장면·공유 링크 없음)에서 오늘의 도전을 열어도 되는지 — 이미 깼거나 그 시드를 클리어했으면 false
  function shouldOpenDaily(game, dk) {
    dk = dk || dateKey();
    if (isDailyDone(game, dk)) return false;
    var dn = dailyNumber(game, dk);
    if (seedWasCleared(game, dn)) return false;
    return true;
  }

  // ---- 게임 페이지 전적 블록 (게임판 아래 · 규칙/FAQ 위) ----
  //  · 게임 한 판이 끝나 기록이 바뀌면 notifyStatsChanged()가 즉시 다시 그린다(새로고침 불필요).
  function gsReadRec(container, game, mode) {
    var e = container && container[game] && container[game][mode];
    if (!e) return blankModeEntry();
    return { wins: e.wins || 0, losses: e.losses || 0, bestTime: (typeof e.bestTime === 'number') ? e.bestTime : null };
  }
  // 점수형 게임이 생기면 SCORE_BEST_KEY 에 설정 키를 등록합니다(현재 12종은 모두 시간·완료형).
  function bestScoreMap(game) { var m = get(SCORE_BEST_KEY[game] || ((game || 'memory') + ':best'), {}); return (m && typeof m === 'object') ? m : {}; }
  function gsPlayText(rec, game) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (w + l === 0) return '';
    if (isScoreGame(game)) return (w + l) + '판';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }
  function gsAllText(rec, game, mode) {
    var parts = [];
    var p = gsPlayText(rec, game);
    if (p) parts.push(p);
    if (isScoreGame(game)) {
      var bs = bestScoreMap(game)[mode];
      if (typeof bs === 'number' && bs > 0) parts.push('최고 ' + commaNum(bs) + '점');
      return parts.length ? parts.join(' · ') : '—';
    }
    var w = rec.wins || 0, l = rec.losses || 0;
    if (l > 0 && w + l > 0) parts.push('승률 ' + Math.round(w / (w + l) * 100) + '%');
    if (rec.bestTime != null) parts.push('최고 ' + fmtTime(rec.bestTime));
    return parts.length ? parts.join(' · ') : '—';
  }
  function gsTotalText(rec, game) {
    var w = rec.wins || 0, l = rec.losses || 0;
    if (isScoreGame(game)) return (w + l) + '판';
    return w + '승' + (l > 0 ? ' ' + l + '패' : '');
  }
  function gsSum(container, game) {
    var t = blankModeEntry();
    var modes = container && container[game];
    if (!modes) return t;
    for (var mk in modes) {
      var e = modes[mk] || {};
      t.wins += e.wins || 0; t.losses += e.losses || 0;
      if (typeof e.bestTime === 'number' && (t.bestTime == null || e.bestTime < t.bestTime)) t.bestTime = e.bestTime;
    }
    return t;
  }
  function gsPaintRow(row, mode, today, all, game) {
    var tEl = row.querySelector('[data-gs-cell="' + mode + ':today"]');
    var aEl = row.querySelector('[data-gs-cell="' + mode + ':all"]');
    var isBp = isScoreGame(game);
    if (tEl) {
      tEl.textContent = gsPlayText(today, game) || '—';
      tEl.title = (today.wins + today.losses > 0) ? ('오늘 ' + gsTotalText(today, game)) : '오늘 기록 없음';
    }
    if (aEl) {
      aEl.textContent = gsAllText(all, game, mode);
      var tip = ['누적 ' + gsTotalText(all, game)];
      if (!isBp && all.losses > 0) tip.push('승률 ' + Math.round(all.wins / (all.wins + all.losses) * 100) + '%');
      if (isBp) {
        var bs = bestScoreMap(game)[mode];
        if (typeof bs === 'number' && bs > 0) tip.push('최고 점수 ' + commaNum(bs) + '점');
      } else if (all.bestTime != null) tip.push('최고 기록 ' + fmtTime(all.bestTime));
      aEl.title = (all.wins + all.losses > 0 || all.bestTime != null) ? tip.join(' · ') : '누적 기록 없음';
    }
    var active = (today.wins + today.losses + all.wins + all.losses) > 0 || all.bestTime != null;
    row.classList.toggle('has-record', active);
    row.classList.toggle('is-empty', !active);
  }
  function renderGameStats() {
    var box = document.querySelector('[data-game-stats]');
    if (!box) return;
    var game = box.getAttribute('data-game-stats');
    if (!GAME_MODES[game]) return;
    var s = getStats();
    var dk = dateKey();
    var now = new Date();
    var byMode = s.byMode || {};
    var byDay = (s.byDay && s.byDay[dk]) || {};
    var dateEl = box.querySelector('[data-gs-date]');
    if (dateEl) dateEl.textContent = dateLabel(dk) + ' (' + ['일', '월', '화', '수', '목', '금', '토'][now.getDay()] + ') 기준';
    GAME_MODES[game].forEach(function (m) {
      var row = box.querySelector('[data-gs-row="' + m.id + '"]');
      if (!row) return;
      gsPaintRow(row, m.id, gsReadRec(byDay, game, m.id), gsReadRec(byMode, game, m.id), game);
    });
    var legacyAll = gsReadRec(byMode, game, LEGACY_MODE);
    var hasLegacy = (legacyAll.wins + legacyAll.losses) > 0 || legacyAll.bestTime != null;
    var legacyRow = box.querySelector('[data-gs-row="' + LEGACY_MODE + '"]');
    if (hasLegacy) {
      if (!legacyRow) {
        var table = box.querySelector('.gs-table');
        if (table) {
          legacyRow = document.createElement('div');
          legacyRow.className = 'gs-row';
          legacyRow.setAttribute('data-gs-row', LEGACY_MODE);
          legacyRow.innerHTML = '<span class="gs-mode">이전 기록</span>' +
            '<span class="gs-today" data-gs-cell="' + LEGACY_MODE + ':today">—</span>' +
            '<span class="gs-all" data-gs-cell="' + LEGACY_MODE + ':all">—</span>';
          table.appendChild(legacyRow);
        }
      }
      if (legacyRow) gsPaintRow(legacyRow, LEGACY_MODE, blankModeEntry(), legacyAll, game);
    } else if (legacyRow) {
      legacyRow.parentNode.removeChild(legacyRow);
    }
    var totalEl = box.querySelector('[data-gs-total]');
    if (totalEl) {
      totalEl.textContent = '오늘 ' + gsTotalText(gsSum(byDay, game), game) + ' · 누적 ' + gsTotalText(gsSum(byMode, game), game);
    }
    var brainEl = box.querySelector('[data-gs-brain]');
    if (brainEl) paintBrainLine(brainEl);
  }
  // 20261225h · 게임 전적 블록의 두뇌 점수·티어 줄(프로그레스 바 포함)
  function paintBrainLine(el) {
    if (!el) return;
    var bi = brainInfo();
    el.innerHTML = '<span class="gsb-ico" aria-hidden="true">' + icon('brain', 14) + '</span>' +
      '<b class="gsb-tier">' + escHtml(bi.name) + ' 티어</b>' +
      '<span class="gsb-xp">두뇌 점수 ' + commaNum(bi.xp) + '점</span>' +
      '<span class="gsb-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + bi.pct + '" aria-label="' + escHtml(bi.next ? bi.next + ' 티어까지' : '최고 티어') + '"><i style="width:' + bi.pct + '%"></i></span>' +
      '<span class="gsb-next">' + escHtml(bi.next ? (bi.next + '까지 ' + bi.remaining + '점') : '최고 티어') + '</span>';
    el.dataset.tier = bi.id;
  }
  function notifyStatsChanged() {
    try { renderGameStats(); } catch (e) { /* noop */ }
    try { window.dispatchEvent(new CustomEvent('md:stats-changed')); } catch (e2) { /* noop */ }
  }

  // ---- 표시 도우미 ----
  function fmtTime(sec) {
    if (sec == null || isNaN(sec)) return '—';
    sec = Math.max(0, Math.floor(sec));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), ss = sec % 60;
    if (h > 0) return h + ':' + pad2(m) + ':' + pad2(ss);
    return pad2(m) + ':' + pad2(ss);
  }
  function commaNum(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  // 승리 점수 (시간·이동 횟수 기반, 0~10,000)
  function calcScore(sec, moves) {
    var t = Math.max(0, Math.round(sec || 0));
    var m = Math.max(0, Math.round(moves || 0));
    return Math.max(0, 10000 - t * 4 - m * 20);
  }
  function toast(msg) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    var dur = Math.max(2200, Math.min(4200, 1400 + String(msg || '').length * 28));
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
    el.dataset.hideAt = String(Date.now() + dur);
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove('show'); }, dur);
  }
  // 20261226b · 토스트 잔류 방지 감시기 — 타이머가 탭 숨김·중복 호출 등으로 늦어도 제때 사라지게 합니다.
  function sweepToasts() {
    try {
      var now = Date.now();
      var t = document.getElementById('toast');
      if (t && t.classList.contains('show')) {
        var until = Number(t.dataset.hideAt || 0);
        if (until && now > until + 600) t.classList.remove('show');
      }
      var b = document.getElementById('badgeToast');
      if (b && b.classList.contains('show')) {
        var bUntil = Number(b.dataset.hideAt || 0);
        if (bUntil && now > bUntil + 900) {
          b.classList.remove('show');
          var nx = b._afterHide; b._afterHide = null;
          if (typeof nx === 'function') setTimeout(nx, 280);
        }
      }
    } catch (e) { /* noop */ }
  }
  try { setInterval(sweepToasts, 500); } catch (eSw0) { /* noop */ }

  // ---- 전략 힌트 말풍선 (왜 이 수가 좋은지 한 줄 이유) + 이유를 보여주는 단계별 힌트 ----
  //  · 1단계: 어디를 볼지 → 2단계: 왜 그런지(규칙·논리 이유) → 3단계: 정답 실행/강조
  //  · 게임은 MD.hintFlow({ where, why, answer, onStep, onFinal, onClose }) 로 3단계 힌트를 띄운다.
  //  · 단순 안내(가능한 수 없음 등)는 기존 MD.hintBubble(text) 를 그대로 쓴다.
  function escHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  // ---- 20261226b · 한국어 조사 받침 맞춤 (을/를 · 이/가 · 은/는 …) ----
  //  · 한글은 마지막 글자의 받침 번호, 숫자는 읽는 소리(0영·1일·3삼·6육·7칠·8팔 = 받침 있음),
  //    영문 한 글자는 이름의 끝소리(L 엘 · M 엠 · N 엔 · R 알 = 받침 있음)로 판단합니다.
  //  · 최소 1음절은 재미있게 도와주려고, 말이 잘못된 조사를 고치면 "위" → "위를", "카드" → "카드와",
  //    "스페이드 10" → "을", "스페이드 A" → "를" 처럼 카드 이름·숫자·라벨 뒤에 붙는 조사를 정확히 고릅니다.
  //  kind: '을' → 을/를 · '이' → 이/가 · '은' → 은/는 · '과' → 과/와 · '으로' → 으로/로 · '이에요' → 이에요/예요
  function josaBatchimIdx(word) {
    var w = String(word == null ? '' : word);
    var ch = '', i;
    for (i = w.length - 1; i >= 0; i--) { var c0 = w.charAt(i); if (/[가-힣0-9A-Za-z]/.test(c0)) { ch = c0; break; } }
    if (!ch) return 0;
    var code = ch.charCodeAt(0);
    if (code >= 0xAC00 && code <= 0xD7A3) return (code - 0xAC00) % 28;
    if (ch >= '0' && ch <= '9') return '013678'.indexOf(ch) !== -1 ? 4 : 0;   // 영·일·삼·육·칠·팔
    if (ch >= 'A' && ch <= 'Z') ch = ch.toLowerCase();
    if (ch >= 'a' && ch <= 'z') return 'lmnr'.indexOf(ch) !== -1 ? 8 : 0;     // 엘·엠·엔·알
    return 0;
  }
  function josa(word, kind) {
    var b = josaBatchimIdx(word);
    var has = b !== 0;
    switch (kind) {
      case '을': case '를': return has ? '을' : '를';
      case '이': case '가': return has ? '이' : '가';
      case '은': case '는': return has ? '은' : '는';
      case '과': case '와': return has ? '과' : '와';
      case '으로': case '로': return (has && b !== 8) ? '으로' : '로';   // ㄹ 받침은 '로'
      case '이에요': case '예요': return has ? '이에요' : '예요';
      default: return kind == null ? '' : String(kind);
    }
  }
  var HINT_STEP_LABEL = ['1단계 · 어디를 볼지', '2단계 · 왜 그런지', '3단계 · 정답'];
  var hintFlowState = null;
  // ---- 20261226b · 힌트 안내바 — 보드 아래 고정 안내바(#hintBar)에 내려 보드를 가리지 않게 ----
  //  · 게임 페이지에는 보드 바로 아래에 '#hintBar' 가 있어 힌트 말풍선을 그 안에 넣습니다.
  //    (없는 페이지는 예전처럼 document.body 에 띄움)
  //  · 모바일(≤720px)에서는 화면 아래 고정 바(bottom dock)로 보드 밖에 뜨고, 엄지 조작 바는 잠시 숨깁니다.
  //  · 데스크톱에서는 보드 아래 흐름 안에 자리 잡고, 힌트가 뜨면 화면 안으로 가볍게 스크롤합니다.
  function hintBarEl() { return document.getElementById('hintBar'); }
  function syncHintBarOpen() {
    var bar = hintBarEl();
    var on = !!(bar && bar.firstElementChild && bar.querySelector('#hintBubble.show'));
    if (bar) bar.classList.toggle('open', on);
    if (document.body && document.body.classList) document.body.classList.toggle('hint-open', on);
  }
  function revealHintBar() {
    syncHintBarOpen();
    var bar = hintBarEl();
    if (!bar) return;
    var fixed = false;
    try { fixed = window.getComputedStyle(bar).position === 'fixed'; } catch (e) { /* noop */ }
    if (!fixed) { try { bar.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e2) { /* noop */ } }
  }
  function ensureHintBubble() {
    var el = document.getElementById('hintBubble');
    if (!el) {
      el = document.createElement('div');
      el.id = 'hintBubble';
      el.className = 'hint-bubble';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      el.innerHTML = '<span class="hb-ico" aria-hidden="true">' + icon('bulb', 16) + '</span><span class="hb-text"></span>' +
        '<span class="hb-actions"><button type="button" class="hb-next" aria-label="힌트 다음 단계"></button>' +
        '<button type="button" class="hb-close" aria-label="힌트 닫기">' + icon('close', 12) + '</button></span>';
      var host = hintBarEl();
      if (host) { host.appendChild(el); el.classList.add('in-bar'); }
      else document.body.appendChild(el);
      el.querySelector('.hb-next').addEventListener('click', function (e) { if (e && e.stopPropagation) e.stopPropagation(); hintNext(); });
      el.querySelector('.hb-close').addEventListener('click', function (e) { if (e && e.stopPropagation) e.stopPropagation(); cancelHintFlow(); });
    }
    return el;
  }
  function hideHintBubble() {
    hintFlowState = null;
    var el = document.getElementById('hintBubble');
    if (el) { el.classList.remove('show', 'hint-final'); el.removeAttribute('data-step'); el.removeAttribute('data-steps'); }
    syncHintBarOpen();
  }
  function hintBubble(text) {
    if (!text) return;
    hintFlowState = null;
    var el = ensureHintBubble();
    el.classList.remove('hint-final');
    el.removeAttribute('data-step'); el.removeAttribute('data-steps');
    var t = el.querySelector('.hb-text');
    if (t) t.textContent = text;
    var nx = el.querySelector('.hb-next'); if (nx) nx.hidden = true;
    var cl = el.querySelector('.hb-close'); if (cl) cl.hidden = false;
    el.classList.add('show');
    revealHintBar();
    clearTimeout(hintBubble._t);
    hintBubble._t = setTimeout(function () { el.classList.remove('show'); syncHintBarOpen(); }, 9500);
  }
  function paintHintStep(idx) {
    if (!hintFlowState) return;
    var o = hintFlowState.opts;
    hintFlowState.idx = idx;
    hintFlowState.steps = [o.where, o.why, o.answer];
    var el = ensureHintBubble();
    clearTimeout(hintBubble._t);
    el.classList.add('show');
    el.classList.toggle('hint-final', idx === 2);
    el.setAttribute('data-step', String(idx + 1));
    el.setAttribute('data-steps', '3');
    var t = el.querySelector('.hb-text');
    if (t) t.innerHTML = '<b class="hb-step">' + HINT_STEP_LABEL[idx] + '</b> <span class="hb-body">' + escHtml(hintFlowState.steps[idx] || '') + '</span>';
    var nx = el.querySelector('.hb-next');
    if (nx) {
      nx.hidden = idx >= 2;
      nx.textContent = idx === 0 ? '2단계 · 왜 그런지 →' : '3단계 · 정답 보기 →';
    }
    var cl = el.querySelector('.hb-close'); if (cl) cl.hidden = false;
    revealHintBar();
  }
  function hintFlow(opts) {
    opts = opts || {};
    hintFlowState = { opts: opts, idx: 0 };
    paintHintStep(0);
    if (typeof opts.onStep === 'function') { try { opts.onStep(0, opts); } catch (e) { /* noop */ } }
    return hintFlowState;
  }
  function hintNext() {
    if (!hintFlowState) return 0;
    var next = hintFlowState.idx + 1;
    if (next > 2) { cancelHintFlow(); return 0; }
    var o = hintFlowState.opts;
    paintHintStep(next);
    if (typeof o.onStep === 'function') { try { o.onStep(next, o); } catch (e) { /* noop */ } }
    if (next === 2 && typeof o.onFinal === 'function') { try { o.onFinal(o); } catch (e2) { /* noop */ } }
    return next;
  }
  // 힌트를 소리 없이 닫는다(이동·입력 등 게임 상태가 바뀔 때)
  function cancelHintFlow() {
    var f = hintFlowState;
    hintFlowState = null;
    var el = document.getElementById('hintBubble');
    if (el) { el.classList.remove('show', 'hint-final'); el.removeAttribute('data-step'); el.removeAttribute('data-steps'); }
    syncHintBarOpen();
    if (f && f.opts && typeof f.opts.onClose === 'function') { try { f.opts.onClose(); } catch (e) { /* noop */ } }
  }
  function hintStepNow() { return hintFlowState ? hintFlowState.idx + 1 : 0; }

  // =========================================================================
  // 환경 설정 — 큰 글씨 모드 · 테이블 테마 4종 · 집중 사운드(Web Audio 합성)
  // =========================================================================
  var TABLE_THEMES = ['green', 'navy', 'emerald', 'wood', 'sky', 'white', 'gold'];
  var TABLE_THEME_LABEL = { green: '클래식 그린', navy: '미드나잇 네이비', emerald: '다크 에메랄드', wood: '원목 우드', sky: '밤하늘', white: '미니멀 화이트', gold: '로얄 골드' };
  // ---- 20261225h · 보상 해금형 테마 & 카드 뒷면 ----
  var CARD_BACKS = ['classic', 'hanji', 'emerald', 'nightsky', 'gold'];
  var CARD_BACK_LABEL = { classic: '클래식 블루', hanji: '한지 아이보리', emerald: '다크 에메랄드', nightsky: '밤하늘', gold: '로얄 골드' };
  var THEME_UNLOCK = {
    green: null,
    navy: { kind: 'wins', n: 3, label: '누적 3승' },
    emerald: { kind: 'streak', n: 3, label: '3일 연속' },
    wood: { kind: 'wins', n: 5, label: '누적 5승' },
    sky: { kind: 'wins', n: 7, label: '누적 7승' },
    white: { kind: 'games', n: 5, label: '5종 게임 클리어' },
    gold: { kind: 'tier', n: 2, label: '골드 티어' }
  };
  var BACK_UNLOCK = {
    classic: null,
    hanji: { kind: 'wins', n: 3, label: '누적 3승' },
    emerald: { kind: 'streak', n: 3, label: '3일 연속' },
    nightsky: { kind: 'wins', n: 7, label: '누적 7승' },
    gold: { kind: 'wins', n: 10, label: '누적 10승' }
  };
  var UNLOCK_KEY = 'unlocks';
  function cardBack() {
    var v = get('cardback', 'classic');
    return CARD_BACKS.indexOf(v) !== -1 ? v : 'classic';
  }
  function setCardBack(v) {
    if (CARD_BACKS.indexOf(v) === -1) v = 'classic';
    set('cardback', v);
    document.documentElement.dataset.cardback = v;
  }
  function applyCardBack() { document.documentElement.dataset.cardback = cardBack(); }
  function unlockAllWins() {
    var s = getStats(), n = 0;
    GAME_IDS.forEach(function (g) { n += (s[g] && s[g].wins) || 0; });
    return n;
  }
  function unlockAllGames() {
    var s = getStats(), n = 0;
    GAME_IDS.forEach(function (g) { var w = (s[g] && s[g].wins) || 0; if (w > 0) n++; });
    return n;
  }
  function sanitizeUnlocks(src) {
    var out = { themes: [], backs: [] };
    if (!src || typeof src !== 'object') return out;
    if (Array.isArray(src.themes)) src.themes.forEach(function (x) { if (TABLE_THEMES.indexOf(x) !== -1 && out.themes.indexOf(x) === -1) out.themes.push(x); });
    if (Array.isArray(src.backs)) src.backs.forEach(function (x) { if (CARD_BACKS.indexOf(x) !== -1 && out.backs.indexOf(x) === -1) out.backs.push(x); });
    if (out.themes.indexOf('green') === -1) out.themes.push('green');
    if (out.backs.indexOf('classic') === -1) out.backs.push('classic');
    return out;
  }
  // 지금 예전에 선택해 둔 테마·카드 뒷면은 기존 사용자 보호를 위해 해금으로 인정합니다.
  function getUnlocked() {
    var m = sanitizeUnlocks(get(UNLOCK_KEY, null));
    var tt = tableTheme(), cb = cardBack();
    if (m.themes.indexOf(tt) === -1) m.themes.push(tt);
    if (m.backs.indexOf(cb) === -1) m.backs.push(cb);
    return m;
  }
  function unlockProgress(def) {
    if (!def) return { ok: true, cur: 0, need: 0, unit: '', text: '', short: '' };
    var cur = 0, ok = false, unit = '';
    if (def.kind === 'wins') { cur = unlockAllWins(); ok = cur >= def.n; unit = '승'; }
    else if (def.kind === 'games') { cur = unlockAllGames(); ok = cur >= def.n; unit = '종'; }
    else if (def.kind === 'streak') { cur = bestStreak(); ok = cur >= def.n; unit = '일'; }
    else if (def.kind === 'tier') { cur = brainTierIndex(getBrain().xp); ok = cur >= def.n; unit = '티어'; }
    var denom = def.kind === 'tier' ? BRAIN_TIERS[Math.min(def.n, BRAIN_TIERS.length - 1)].name : String(def.n);
    var curTxt = def.kind === 'tier' ? (BRAIN_TIERS[Math.min(cur, BRAIN_TIERS.length - 1)].name) : (String(Math.min(cur, def.n)) + '/' + def.n + unit);
    var prog = def.kind === 'tier' ? curTxt : (String(cur) + '/' + def.n);
    return { ok: ok, cur: cur, need: def.n, unit: unit, short: def.label + ' ' + prog, text: def.label + ' 시 해금 · 현재 ' + prog };
  }
  function unlockTextFor(kind, id) {
    var def = kind === 'backs' ? BACK_UNLOCK[id] : THEME_UNLOCK[id];
    if (!def) return '';
    var pr = unlockProgress(def);
    return pr.ok ? '' : (pr.text || def.label + ' 시 해금');
  }
  function unlockedFor(kind, id) {
    var u = getUnlocked();
    return (kind === 'backs' ? u.backs : u.themes).indexOf(id) !== -1;
  }
  // 조건을 만족한 테마·카드 뒷면을 해금 저장소에 넣고, 새로 열린 것이 있으면 안내 토스트를 띄웁니다.
  function checkUnlocks(opts) {
    opts = opts || {};
    var u = getUnlocked(), changed = [];
    TABLE_THEMES.forEach(function (id) {
      if (u.themes.indexOf(id) !== -1) return;
      if (unlockProgress(THEME_UNLOCK[id]).ok) { u.themes.push(id); changed.push({ kind: 'themes', id: id, name: TABLE_THEME_LABEL[id], type: '테마', icon: 'palette' }); }
    });
    CARD_BACKS.forEach(function (id) {
      if (u.backs.indexOf(id) !== -1) return;
      if (unlockProgress(BACK_UNLOCK[id]).ok) { u.backs.push(id); changed.push({ kind: 'backs', id: id, name: CARD_BACK_LABEL[id], type: '카드 뒷면', icon: 'sparkle' }); }
    });
    if (changed.length) {
      set(UNLOCK_KEY, u);
      try { window.dispatchEvent(new CustomEvent('md:unlocks-changed', { detail: { items: changed } })); } catch (eU) { /* noop */ }
      if (!opts.silent) changed.forEach(function (c) { queueUnlockToast(c); });
    }
    return changed;
  }
  // ---- 🧠 두뇌 점수(XP) · 티어 (20261225h) ----
  //  · 판을 클리어할 때마다 두뇌 점수가 차오르고, 브론즈 → 실버 → 골드 → 플래티넘 → 마스터로 승급합니다.
  var BRAIN_KEY = 'brain';
  var BRAIN_TIERS = [
    { id: 'bronze', name: '브론즈', min: 0 },
    { id: 'silver', name: '실버', min: 150 },
    { id: 'gold', name: '골드', min: 450 },
    { id: 'platinum', name: '플래티넘', min: 1000 },
    { id: 'master', name: '마스터', min: 2000 }
  ];
  function getBrain() {
    var m = get(BRAIN_KEY, null);
    if (!m || typeof m !== 'object' || Array.isArray(m)) m = {};
    m.xp = numOr0(m.xp);
    return m;
  }
  function brainTierIndex(xp) {
    var idx = 0;
    for (var i = 0; i < BRAIN_TIERS.length; i++) if (xp >= BRAIN_TIERS[i].min) idx = i;
    return idx;
  }
  function brainInfo(xp) {
    if (xp == null) xp = getBrain().xp;
    var idx = brainTierIndex(xp), t = BRAIN_TIERS[idx], next = BRAIN_TIERS[idx + 1] || null;
    var into = xp - t.min;
    var span = next ? (next.min - t.min) : 1;
    return {
      xp: xp, tier: idx, id: t.id, name: t.name, min: t.min,
      next: next ? next.name : null, nextMin: next ? next.min : null,
      remaining: next ? Math.max(0, next.min - xp) : 0,
      pct: next ? Math.max(0, Math.min(100, Math.round(into / span * 100))) : 100,
      max: !next
    };
  }
  function xpForWin(game, opts, info) {
    var base = { freecell: 40, klondike: 35, spider: 45, pyramid: 25, mahjong: 30, shisensho: 30, sudoku: 30, minesweeper: 30, gomoku: 30, kakuro: 30, nonogram: 30, memory: 30 }[game] || 25;
    var xp = base;
    var mode = normalizeMode(game, opts);
    if (game === 'spider') xp += mode === '4' ? 20 : (mode === '2' ? 10 : 0);
    if (game === 'sudoku') xp += mode === 'hard' ? 15 : (mode === 'easy' ? -10 : 0);
    if (game === 'minesweeper') xp += mode === 'expert' ? 15 : (mode === 'intermediate' ? 8 : 0);
    if (game === 'nonogram') xp += mode === 'hard' ? 15 : (mode === 'easy' ? -10 : 0);
    if (opts.daily) xp += 15;
    if (opts.noHint) xp += 15;
    if (info && (info.newTime || info.newScore)) xp += 10;
    return Math.max(5, Math.round(xp));
  }
  // 두뇌 점수 더하기. 티어가 오르면 승급 배너 + 팡파레, 돌려주는 값: { gained, xp, tier, tierName, tierUp }
  function addBrainXp(amount, opts) {
    if (typeof TUT !== 'undefined' && TUT.active) return null;
    opts = opts || {};
    amount = Math.max(0, Math.round(amount || 0));
    if (!amount) return null;
    var b = getBrain();
    var before = brainTierIndex(b.xp);
    b.xp = Math.max(0, Math.round(b.xp + amount));
    b.updated = Date.now();
    set(BRAIN_KEY, b);
    var after = brainTierIndex(b.xp);
    var info = brainInfo(b.xp);
    var res = { gained: amount, xp: b.xp, tier: after, tierName: info.name, tierUp: null };
    if (after > before) {
      res.tierUp = { from: before, fromName: BRAIN_TIERS[before].name, to: after, toName: BRAIN_TIERS[after].name };
      if (!opts.silent) showTierUp(res.tierUp, info);
      checkBackupNudge();
    }
    try { window.dispatchEvent(new CustomEvent('md:brain-changed', { detail: res })); } catch (eB) { /* noop */ }
    return res;
  }
  function showTierUp(tierUp, info) {
    if (!tierUp) return;
    playSound('tierup');
    vibrate(40);
    try { confetti({ count: 130 }); } catch (eC) { /* noop */ }
    var el = document.getElementById('tierUpBanner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'tierUpBanner';
      el.className = 'tierup-banner';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    var sub = info.next ? (info.next + '까지 ' + info.remaining + '점 남았어요') : '최고 티어 달성!'; 
    el.innerHTML = '<span class="tub-ico" aria-hidden="true">' + icon('crown', 24) + '</span>' +
      '<span class="tub-text"><b>티어 승급! ' + escHtml(tierUp.toName) + '</b><span>두뇌 점수 ' + commaNum(info.xp) + '점 · ' + escHtml(sub) + '</span></span>';
    el.dataset.tier = BRAIN_TIERS[tierUp.to].id;
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.classList.remove('show'); }, 4200);
  }
  // 기록을 잃지 않게 백업 파일로 저장하도록 첫 3승(또는 첫 티어 승급) 때 한 번만 부드럽게 안내합니다.
  function checkBackupNudge() {
    try {
      if (get('backup-nudge', '0') === '1') return false;
      if (unlockAllWins() < 3 && getBrain().xp < 150) return false;
      set('backup-nudge', '1');
      setTimeout(function () {
        toast('기록을 잃지 않게 백업 파일로 저장해 두세요 — 화면·테마 › 기록 백업·복원');
      }, 2600);
      return true;
    } catch (e) { return false; }
  }
  function bigFontOn() {
    var v = get('bigfont', null);
    return v === true || v === 1 || v === '1' || v === 'on';
  }
  function applyBigFont() {
    document.documentElement.dataset.bigfont = bigFontOn() ? 'on' : 'off';
  }
  function setBigFont(on) {
    set('bigfont', !!on);
    applyBigFont();
  }
  // =========================================================================
  // 20261226b · 화면 보기 옵션 — 큰 보드 모드(기본 켜짐) · 보드 줌 · 왼손잡이 모드 · 전체화면
  //  · 큰 보드: 게임 화면 폭을 넓혀(데스크톱) 카드·보드를 더 크게 보여줍니다. (모바일은 그대로)
  //  · 줌: 보드만 75~200%로 확대/축소 (html[data-zoom] + --board-zoom, 보드 밖으로 넘치면 안쪽 가로 스크롤)
  //  · 왼손잡이: 엄지 조작 바·보드 좌우 패널·설정 팝오버를 왼손 기준으로 뒤집습니다.
  // =========================================================================
  var ZOOM_LEVELS = [75, 100, 125, 150, 175, 200];
  function bigBoardOn() {
    var v = get('bigboard', null);
    if (v === false || v === 0 || v === '0' || v === 'off') return false;
    return true; // 기본값: 큰 보드 모드 ON
  }
  function setBigBoard(on) {
    set('bigboard', !!on);
    applyViewOptions();
    if (typeof window.MD_LAYOUT_REFRESH === 'function') { try { window.MD_LAYOUT_REFRESH(); } catch (e) { /* noop */ } }
  }
  function zoomPct() {
    var v = parseInt(get('zoom', 100), 10);
    if (ZOOM_LEVELS.indexOf(v) === -1) v = 100;
    return v;
  }
  function setZoomPct(v) {
    if (ZOOM_LEVELS.indexOf(v) === -1) v = 100;
    set('zoom', v);
    applyViewOptions();
    if (typeof window.MD_LAYOUT_REFRESH === 'function') { try { window.MD_LAYOUT_REFRESH(); } catch (e) { /* noop */ } }
    return v;
  }
  function zoomStep(dir) {
    var i = ZOOM_LEVELS.indexOf(zoomPct());
    var n = Math.max(0, Math.min(ZOOM_LEVELS.length - 1, i + (dir > 0 ? 1 : -1)));
    return setZoomPct(ZOOM_LEVELS[n]);
  }
  function zoomFactor() { return zoomPct() / 100; }
  function leftHandOn() {
    var v = get('lefthand', null);
    return v === true || v === 1 || v === '1' || v === 'on';
  }
  function setLeftHand(on) {
    set('lefthand', !!on);
    applyViewOptions();
  }
  function applyViewOptions() {
    var de = document.documentElement;
    de.dataset.bigboard = bigBoardOn() ? 'on' : 'off';
    de.dataset.lefthand = leftHandOn() ? 'on' : 'off';
    de.dataset.zoom = String(zoomPct());
    try { de.style.setProperty('--board-zoom', String(zoomPct() / 100)); } catch (e) { /* noop */ }
  }
  function fullscreenOn() {
    try { return !!(document.fullscreenElement || document.webkitFullscreenElement); } catch (e) { return false; }
  }
  function toggleFullscreen() {
    try {
      if (fullscreenOn()) {
        var ex = document.exitFullscreen || document.webkitExitFullscreen;
        if (ex) { var pr = ex.call(document); if (pr && pr.catch) pr.catch(function () { /* noop */ }); }
        return false;
      }
      var el = document.documentElement;
      var fn = el.requestFullscreen || el.webkitRequestFullscreen;
      if (fn) { var p = fn.call(el); if (p && p.catch) p.catch(function () { /* noop */ }); return true; }
    } catch (e2) { /* noop */ }
    return false;
  }
  function tableTheme() {
    var v = get('table-theme', 'green');
    return TABLE_THEMES.indexOf(v) !== -1 ? v : 'green';
  }
  function setTableTheme(v) {
    if (TABLE_THEMES.indexOf(v) === -1) v = 'green';
    set('table-theme', v);
    document.documentElement.dataset.tableTheme = v;
  }
  var AMBIENT_MODES = ['off', 'rain', 'noise'];
  var ambientMode = (function () {
    var v = get('ambient', 'off');
    return AMBIENT_MODES.indexOf(v) !== -1 ? v : 'off';
  })();
  var ambientNodes = null;
  var ambientStarting = false;
  function ambientModeName() { return ambientMode; }
  function ambientActive() { return !!ambientNodes; }
  function stopAmbient() {
    if (ambientNodes) {
      try { ambientNodes.src.stop(); } catch (e) { /* noop */ }
      try { if (ambientNodes.extra) ambientNodes.extra.stop(); } catch (e2) { /* noop */ }
      try { ambientNodes.gain.disconnect(); } catch (e3) { /* noop */ }
      ambientNodes = null;
    }
  }
  function buildAmbient(ctx, mode) {
    var len = Math.floor(ctx.sampleRate * 4);
    var buf = ctx.createBuffer(1, len, ctx.sampleRate);
    var d = buf.getChannelData(0);
    var i;
    if (mode === 'rain') {
      for (i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    } else {
      var last = 0;
      for (i = 0; i < len; i++) { var w = Math.random() * 2 - 1; last = (last + 0.02 * w) / 1.02; d[i] = last * 3.2; }
    }
    var src = ctx.createBufferSource();
    src.buffer = buf; src.loop = true;
    var gain = ctx.createGain();
    var t0 = ctx.currentTime;
    var target = mode === 'rain' ? 0.085 : 0.16;
    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.exponentialRampToValueAtTime(target, t0 + 1.4);
    var extra = null;
    if (mode === 'rain') {
      var hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 680;
      var lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 5200; lp.Q.value = 0.4;
      var pk = ctx.createBiquadFilter(); pk.type = 'peaking'; pk.frequency.value = 1500; pk.Q.value = 0.7; pk.gain.value = 5;
      src.connect(hp); hp.connect(lp); lp.connect(pk); pk.connect(gain);
      // 아주 느린 세기 변화(LFO)로 빗소리가 살아 있게
      extra = ctx.createOscillator(); extra.type = 'sine'; extra.frequency.value = 0.12;
      var lfoG = ctx.createGain(); lfoG.gain.value = 0.016;
      extra.connect(lfoG); lfoG.connect(gain.gain); extra.start(t0);
    } else {
      var lp2 = ctx.createBiquadFilter(); lp2.type = 'lowpass'; lp2.frequency.value = 430; lp2.Q.value = 0.4;
      src.connect(lp2); lp2.connect(gain);
    }
    gain.connect(ctx.destination);
    src.start(t0);
    return { src: src, gain: gain, extra: extra };
  }
  function startAmbient(mode) {
    stopAmbient();
    if (mode === 'off' || !soundUnlocked) return;
    var ctx = getSoundCtx();
    if (!ctx) return;
    // 사용자 상호작용 직후 건드리면 일부 브라우저는 잠깐 pending 상태 → 다음 틱에 재확인
    if (ctx.state === 'suspended') { try { ctx.resume(); } catch (e) { /* noop */ } }
    try { ambientNodes = buildAmbient(ctx, mode); } catch (e2) { ambientNodes = null; }
  }
  function setAmbient(mode) {
    if (AMBIENT_MODES.indexOf(mode) === -1) mode = 'off';
    ambientMode = mode;
    set('ambient', mode);
    if (mode === 'off') stopAmbient();
    else startAmbient(mode);
    ambientStarting = false;
  }
  // ---- 자동 도우미 설정 (프리셀·클론다이크) ----
  // 안전한 카드 자동 파운데이션 이동 / 자동 완성 자동 시작 — 둘 다 기본 ON.
  function autoFoundOn() {
    var v = get('autofound', null);
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setAutoFound(on) { set('autofound', !!on); }
  function autoCompleteOn() {
    var v = get('autocomplete', null);
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setAutoComplete(on) { set('autocomplete', !!on); }
  function syncSettingsUI() {
    try { applyChallengeUI(); } catch (eCh) { /* noop */ }
    var bf = document.getElementById('opt-bigfont');
    if (bf) { bf.setAttribute('aria-pressed', bigFontOn() ? 'true' : 'false'); bf.classList.toggle('on', bigFontOn()); }
    var af = document.getElementById('opt-autofound');
    if (af) { af.setAttribute('aria-pressed', autoFoundOn() ? 'true' : 'false'); af.classList.toggle('on', autoFoundOn()); }
    var ac = document.getElementById('opt-autocomplete');
    if (ac) { ac.setAttribute('aria-pressed', autoCompleteOn() ? 'true' : 'false'); ac.classList.toggle('on', autoCompleteOn()); }
    var fc = document.getElementById('opt-fourcolor');
    if (fc) { fc.setAttribute('aria-pressed', fourColorOn() ? 'true' : 'false'); fc.classList.toggle('on', fourColorOn()); }
    var th = document.getElementById('opt-thumbbar');
    if (th) { th.setAttribute('aria-pressed', thumbbarOn() ? 'true' : 'false'); th.classList.toggle('on', thumbbarOn()); }
    // 20261226b · 화면 보기 옵션 상태 동기화
    var bb = document.getElementById('opt-bigboard');
    if (bb) { bb.setAttribute('aria-pressed', bigBoardOn() ? 'true' : 'false'); bb.classList.toggle('on', bigBoardOn()); }
    var lh = document.getElementById('opt-lefthand');
    if (lh) { lh.setAttribute('aria-pressed', leftHandOn() ? 'true' : 'false'); lh.classList.toggle('on', leftHandOn()); }
    var zv = document.getElementById('zoomVal');
    if (zv) zv.textContent = zoomPct() + '%';
    var zo = document.getElementById('btn-zoom-out');
    if (zo) zo.disabled = ZOOM_LEVELS.indexOf(zoomPct()) <= 0;
    var zi = document.getElementById('btn-zoom-in');
    if (zi) zi.disabled = ZOOM_LEVELS.indexOf(zoomPct()) >= ZOOM_LEVELS.length - 1;
    var fsb = document.getElementById('btn-fs');
    if (fsb) { fsb.setAttribute('aria-pressed', fullscreenOn() ? 'true' : 'false'); var fsT = fsb.querySelector('.fs-txt'); if (fsT) fsT.textContent = fullscreenOn() ? '전체화면 종료' : '전체화면'; }
    Array.prototype.forEach.call(document.querySelectorAll('.theme-swatch:not(.back-swatch)'), function (b) {
      var id = b.getAttribute('data-table-theme');
      b.setAttribute('aria-checked', id === tableTheme() ? 'true' : 'false');
      syncUnlockSwatch(b, 'themes', id, THEME_UNLOCK[id]);
    });
    Array.prototype.forEach.call(document.querySelectorAll('.back-swatch'), function (b) {
      var id = b.getAttribute('data-cardback');
      b.setAttribute('aria-checked', id === cardBack() ? 'true' : 'false');
      syncUnlockSwatch(b, 'backs', id, BACK_UNLOCK[id]);
    });
    Array.prototype.forEach.call(document.querySelectorAll('.ambient-opt'), function (b) {
      b.setAttribute('aria-checked', b.getAttribute('data-ambient') === ambientMode ? 'true' : 'false');
    });
  }
  // 잠긴 테마 스워치에 해금 조건("누적 3승 시 해금 · 현재 1/3")을 작은 글로 보여 줍니다.
  function syncUnlockSwatch(btn, kind, id, def) {
    if (!btn) return;
    var open = unlockedFor(kind, id);
    var lock = btn.querySelector('.sw-lock');
    if (!def) { btn.classList.remove('locked'); btn.removeAttribute('data-locked'); if (lock) lock.hidden = true; return; }
    var pr = unlockProgress(def);
    btn.classList.toggle('locked', !open);
    if (open) btn.removeAttribute('data-locked'); else btn.setAttribute('data-locked', '1');
    if (!lock) {
      lock = document.createElement('span');
      lock.className = 'sw-lock';
      btn.appendChild(lock);
    }
    lock.hidden = open;
    if (!open) lock.textContent = '';
    if (!open) lock.innerHTML = icon('lock', 10) + ' ' + escHtml(pr.text.replace(' 시 해금', ''));
  }
  function initGameSettings() {
    var btn = document.getElementById('btn-settings');
    var pop = document.getElementById('settingsPop');
    function closePop() { if (pop) pop.hidden = true; if (btn) btn.setAttribute('aria-expanded', 'false'); }
    function placePop() {
      if (!btn || !pop || pop.hidden) return;
      var r = btn.getBoundingClientRect();
      var vw = window.innerWidth || document.documentElement.clientWidth;
      var vh = window.innerHeight || document.documentElement.clientHeight;
      var w = Math.min(340, vw - 16);
      // 20261226b · 왼손잡이 모드는 버튼 왼쪽 끝에 맞춰 엽니다.
      var left = leftHandOn() ? r.left : r.right - w;
      if (left < 8) left = 8;
      if (left + w > vw - 8) left = vw - 8 - w;
      pop.style.width = w + 'px';
      pop.style.left = Math.round(left) + 'px';
      pop.style.right = 'auto';
      var top = r.bottom + 6;
      pop.style.top = Math.round(top) + 'px';
      // 설정 버튼을 덮지 않도록 버튼 아래에서 여는 면만 쓰고, 남는 공간이 부족하면 안에서 스크롤합니다.
      pop.style.maxHeight = Math.max(140, Math.round(vh - 8 - top)) + 'px';
    }
    if (btn && pop) {
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        var open = pop.hidden;
        if (open) {
          // 20261226b · 설정 팝오버를 열면 '⋯ 더 보기' 패널은 닫아 서로 겹치지 않게 합니다.
          var tb = btn.closest ? btn.closest('.game-toolbar') : null;
          if (tb) tb.classList.remove('expanded');
          var mb = document.getElementById('btn-tb-more'); if (mb) mb.setAttribute('aria-expanded', 'false');
        }
        pop.hidden = !open;
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        placePop();
        syncSettingsUI();
      });
      window.addEventListener('scroll', placePop, { passive: true });
      window.addEventListener('resize', placePop);
      document.addEventListener('click', function (ev) {
        if (!pop.hidden && !pop.contains(ev.target) && ev.target !== btn && !btn.contains(ev.target)) closePop();
      });
      document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && !pop.hidden) closePop(); });
    }
    var optNh = document.getElementById('opt-nohint');
    if (optNh) optNh.addEventListener('click', function () {
      var next = !challengeNoHint();
      setChallengeNoHint(next);
      syncSettingsUI();
      toast(next ? '무힌트 챌린지 켜짐 — 힌트 없이 끝내면 ‘무힌트 클리어’ 배지에 도전합니다.' : '무힌트 챌린지 꺼짐 — 힌트를 다시 쓸 수 있습니다.');
    });
    var optTm = document.getElementById('opt-timer');
    if (optTm) optTm.addEventListener('click', function () {
      var next = !challengeTimerOn();
      setChallengeTimer(next);
      syncSettingsUI();
      toast(next ? '3분 타임어택 켜짐 — 지금부터 3:00 카운트다운이 시작됩니다. 새 게임을 시작하면 다시 3:00으로 돌아갑니다.' : '3분 타임어택 꺼짐 — 느긋한 기본 플레이로 돌아갑니다.');
    });
    var bf = document.getElementById('opt-bigfont');
    if (bf) bf.addEventListener('click', function () {
      var next = !bigFontOn();
      setBigFont(next);
      syncSettingsUI();
      if (typeof window.MD_LAYOUT_REFRESH === 'function') window.MD_LAYOUT_REFRESH();
      toast(next ? '큰 글씨 모드 켜짐 — 카드·숫자·패 글씨를 더 크고 굵게 보여 줍니다.' : '큰 글씨 모드 꺼짐.');
    });
    var af = document.getElementById('opt-autofound');
    if (af) af.addEventListener('click', function () {
      var next = !autoFoundOn();
      setAutoFound(next);
      syncSettingsUI();
      toast(next ? '🪄 안전한 카드 자동 올리기 켜짐 — A·2 등 안전한 카드는 파운데이션으로 자동으로 올라갑니다.' : '안전한 카드 자동 올리기 꺼짐.');
    });
    var ac = document.getElementById('opt-autocomplete');
    if (ac) ac.addEventListener('click', function () {
      var next = !autoCompleteOn();
      setAutoComplete(next);
      syncSettingsUI();
      toast(next ? '⚡ 자동 완성 자동 시작 켜짐 — 정리할 수 있게 되면 자동으로 완성합니다.' : '자동 완성 자동 시작 꺼짐.');
    });
    var fc = document.getElementById('opt-fourcolor');
    if (fc) fc.addEventListener('click', function () {
      var next = !fourColorOn();
      setFourColor(next);
      syncSettingsUI();
      toast(next ? '🎨 4색 카드 켜짐 — ♦ 다이아는 파랑, ♣ 클럽은 초록으로 표시합니다.' : '🎨 4색 카드 꺼짐 — 기본 빨강·검정 두 색으로 표시합니다.');
    });
    var th = document.getElementById('opt-thumbbar');
    if (th) th.addEventListener('click', function () {
      var next = !thumbbarOn();
      set('thumbbar', next ? '1' : '0');
      applyThumbBar();
      syncSettingsUI();
      toast(next ? '📱 엄지 조작 바 켜짐 — 화면 아래 버튼을 손가락으로 바로 누를 수 있습니다.' : '📱 엄지 조작 바 꺼짐.');
    });
    // 20261226b · 화면 보기 옵션: 큰 보드 모드 · 보드 줌 · 왼손잡이 모드 · 전체화면
    var bbo = document.getElementById('opt-bigboard');
    if (bbo) bbo.addEventListener('click', function () {
      var next = !bigBoardOn();
      setBigBoard(next);
      syncSettingsUI();
      toast(next ? '큰 보드 모드 켜짐 — 게임 화면 폭을 넓혀 보드를 더 크게 보여 줍니다.' : '큰 보드 모드 꺼짐 — 기본 폭으로 돌아갑니다.');
    });
    var lho = document.getElementById('opt-lefthand');
    if (lho) lho.addEventListener('click', function () {
      var next = !leftHandOn();
      setLeftHand(next);
      syncSettingsUI();
      placePop();
      toast(next ? '왼손잡이 모드 켜짐 — 아래 버튼과 보드 좌우를 왼손 기준으로 바꿉니다.' : '왼손잡이 모드 꺼짐.');
    });
    var fsb = document.getElementById('btn-fs');
    if (fsb) fsb.addEventListener('click', function () {
      toggleFullscreen();
      setTimeout(function () { syncSettingsUI(); }, 120);
    });
    var zOut = document.getElementById('btn-zoom-out');
    if (zOut) zOut.addEventListener('click', function () {
      var v = zoomStep(-1); syncSettingsUI(); placePop();
      toast('보드 축소 — ' + v + '%');
    });
    var zIn = document.getElementById('btn-zoom-in');
    if (zIn) zIn.addEventListener('click', function () {
      var v = zoomStep(1); syncSettingsUI(); placePop();
      toast('보드 확대 — ' + v + '%' + (v > 100 ? ' (보드가 넓어지면 좌우로 밀어 볼 수 있어요)' : ''));
    });
    try { document.addEventListener('fullscreenchange', function () { try { syncSettingsUI(); } catch (eFs) { /* noop */ } }); } catch (eFs0) { /* noop */ }
    Array.prototype.forEach.call(document.querySelectorAll('.theme-swatch:not(.back-swatch)'), function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-table-theme');
        if (!unlockedFor('themes', v)) {
          toast('잠긴 테마예요 — ' + unlockTextFor('themes', v));
          syncSettingsUI();
          return;
        }
        setTableTheme(v);
        syncSettingsUI();
        toast('테이블 테마: ' + (TABLE_THEME_LABEL[v] || v));
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.back-swatch'), function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-cardback');
        if (!unlockedFor('backs', v)) {
          toast('잠긴 카드 뒷면이에요 — ' + unlockTextFor('backs', v));
          syncSettingsUI();
          return;
        }
        setCardBack(v);
        syncSettingsUI();
        toast('카드 뒷면: ' + (CARD_BACK_LABEL[v] || v));
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.ambient-opt'), function (b) {
      b.addEventListener('click', function () {
        var m = b.getAttribute('data-ambient');
        setAmbient(m);
        syncSettingsUI();
        toast(m === 'off' ? '집중 사운드를 껐습니다.' : (m === 'rain' ? '🌧️ 빗소리 집중 사운드를 켰습니다.' : '🔥 화이트노이즈 집중 사운드를 켰습니다.'));
      });
    });
    syncSettingsUI();
  }

  // ---- 결과 오버레이 ----
  // opts: { icon, title, text, stats:[{label,value,cls}], buttons:[{label, cls, onClick}] }
  function showOverlay(el, opts) {
    if (!el) return;
    var html = '<div class="overlay-card" role="dialog" aria-modal="true" aria-label="' + (opts.title || '결과') + '">';
    var ovIcoName = EMOJI_ICON_MAP[opts.icon] || (ICON_PATHS[opts.icon] ? opts.icon : 'sparkle');
    html += '<div class="ov-ico" aria-hidden="true">' + icon(ovIcoName, 34) + '</div>';
    html += '<h3>' + (opts.title || '') + '</h3>';
    if (opts.text) html += '<p>' + opts.text + '</p>';
    if (opts.encourage) html += '<p class="ov-encourage">' + escHtml(opts.encourage) + '</p>';
    if (opts.best && opts.best.text) {
      var bestCrown = !!opts.best.crown;
      html += '<div class="ov-best' + (bestCrown ? ' crown' : '') + '" role="status">' + icon(bestCrown ? 'crown' : 'trophy', 16) + '<span><b>' + escHtml(opts.best.label || '새 최고 기록!') + '</b> ' + escHtml(opts.best.text) + '</span></div>';
    }
    if (opts.stats && opts.stats.length) {
      html += '<div class="overlay-stats">';
      opts.stats.forEach(function (st) {
        html += '<span class="stat-pill' + (st.cls ? ' ' + st.cls : '') + '">' + st.label + ' <b>' + st.value + '</b></span>';
      });
      html += '</div>';
    }
    html += '<div class="overlay-actions"></div></div>';
    el.innerHTML = html;
    el.hidden = false;
    var actions = el.querySelector('.overlay-actions');
    (opts.buttons || []).forEach(function (b) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn ' + (b.cls || '');
      btn.innerHTML = iconLabelHtml(b.label);
      btn.addEventListener('click', b.onClick);
      actions.appendChild(btn);
    });
  }
  function hideOverlay(el) {
    if (!el) return;
    el.hidden = true;
    el.innerHTML = '';
    // 게임 종료 후 결과 모달을 닫으면 보드 위에 종료 배너(새 게임 · 이 게임 한 번 더 · 취소)를 띄운다
    if (endPending && endedFlag) {
      endPending = false;
      renderEndBanner();
    }
  }

  // =========================================================================
  // 게임 종료 배너 + 상단 새 게임 버튼 강조 (공통 컴포넌트 · 20261224d)
  //  · 각 게임은 종료(승리·패배·게임오버) 직후 MD.markEnded({ daily, onNew, onReplay, onReview }) 를 호출
  //  · 결과 모달의 '취소'로 MD.hideOverlay() 가 불리면 보드 영역에 배너가 나타난다
  //  · 버튼 3종: [새 게임](새 무작위 판) · [이 게임 한 번 더](같은 시드·모드·초기 배치로 다시) · [취소](닫고 끝난 판 화면 유지)
  //  · 새 게임을 시작할 때 각 게임은 MD.clearEnded() 를 호출해 배너·강조를 해제한다
  // =========================================================================
  var endedFlag = false;
  var endPending = false;
  var endedOpts = null;
  var endBannerEl = null;

  function endBannerHost() {
    return document.querySelector('.board-wrap') || document.querySelector('.bp-layout') || document.querySelector('.sudoku-board-card') ||
      document.querySelector('.go-wrap') || document.querySelector('.ss-wrap') || document.body;
  }
  function ensureEndBanner() {
    var el = document.getElementById('endBanner');
    if (el) { endBannerEl = el; return el; }
    el = document.createElement('div');
    el.id = 'endBanner';
    el.className = 'end-banner';
    el.hidden = true;
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', '게임 종료 — 새 게임 · 이 게임 한 번 더 · 취소');
    el.innerHTML =
      '<div class="eb-card" role="dialog" aria-modal="true" aria-label="게임 종료">' +
        '<div class="eb-ico" aria-hidden="true">' + icon('flag', 30) + '</div>' +
        '<p class="eb-kicker">게임 종료</p>' +
        '<p class="eb-text">이 게임을 한 번 더 하거나 새 게임을 시작할까요?</p>' +
        '<div class="eb-actions">' +
          '<button type="button" class="btn primary eb-again" id="btn-end-new">' + icon('refresh', 15) + '<span>새 게임</span></button>' +
          '<button type="button" class="btn eb-normal" id="btn-end-replay">' + icon('undo', 15) + '<span>이 게임 한 번 더</span></button>' +
          '<button type="button" class="btn eb-review" id="btn-again-review" hidden>' + icon('search', 15) + '<span>한 판 되짚기</span></button>' +
          '<button type="button" class="btn ghost eb-cancel" id="btn-end-cancel">취소</button>' +
        '</div>' +
      '</div>';
    endBannerHost().appendChild(el);
    var newBtn = el.querySelector('#btn-end-new');
    var replay = el.querySelector('#btn-end-replay');
    var rev = el.querySelector('#btn-again-review');
    var cancel = el.querySelector('#btn-end-cancel');
    if (newBtn) newBtn.addEventListener('click', function () {
      var cb = endedOpts && endedOpts.onNew;
      hideEndBanner();
      if (cb) cb();
    });
    if (replay) replay.addEventListener('click', function () {
      var cb = endedOpts && endedOpts.onReplay;
      hideEndBanner();
      if (cb) cb();
    });
    if (rev) rev.addEventListener('click', function () {
      var cb = endedOpts && endedOpts.onReview;
      hideEndBanner();
      if (cb) cb();
    });
    if (cancel) cancel.addEventListener('click', function () { hideEndBanner(); });
    endBannerEl = el;
    return el;
  }
  function renderEndBanner() {
    if (!endedFlag) return;
    var el = ensureEndBanner();
    var opts = endedOpts || {};
    var rev = el.querySelector('#btn-again-review');
    if (rev) rev.hidden = !opts.onReview;
    el.hidden = false;
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
    el.dataset.daily = opts.daily ? '1' : '0';
    // 배너 카드가 화면 밖으로 밀려 있으면 화면 가운데로 보이게 보정
    setTimeout(function () {
      if (el.hidden) return;
      var card = el.querySelector('.eb-card');
      if (!card) return;
      var r = card.getBoundingClientRect();
      var vh = window.innerHeight || 800;
      if (r.top < 8 || r.bottom > vh - 8) {
        try { card.scrollIntoView({ block: 'center', behavior: 'auto' }); } catch (e) { /* noop */ }
      }
    }, 20);
  }
  function hideEndBanner() {
    var el = endBannerEl || document.getElementById('endBanner');
    if (el) { el.hidden = true; el.classList.remove('show'); }
  }
  function syncEndedUi() {
    var ids = ['btn-new', 'ms-face'];
    for (var i = 0; i < ids.length; i++) {
      var b = document.getElementById(ids[i]);
      if (!b) continue;
      b.classList.toggle('ended-pulse', !!endedFlag);
      b.setAttribute('data-ended', endedFlag ? '1' : '0');
    }
    document.body.classList.toggle('game-ended', !!endedFlag);
  }
  // 게임 종료(승리/패배) 직후 호출 — 모달을 닫으면 배너가 뜨고, 새 게임 버튼이 강조된다
  function markEnded(opts) {
    endedOpts = opts || {};
    endedFlag = true;
    challengeStop(true);
    syncEndedUi();
    var ov = document.getElementById('overlay');
    if (ov && !ov.hidden) { endPending = true; }
    else { endPending = false; renderEndBanner(); }
  }
  // 새 게임 시작 시 호출 — 배너·강조·대기 상태를 모두 해제 (+ 3분 타임어택이 켜져 있으면 3:00 다시 시작)
  function clearEnded() {
    endedFlag = false;
    endPending = false;
    endedOpts = null;
    hideEndBanner();
    syncEndedUi();
    if (challengeTimerOn()) challengeStart();
  }
  function isEnded() { return !!endedFlag; }
  // 복기 패널을 닫은 뒤 게임이 끝난 상태라면 종료 배너를 다시 보여 준다
  function showEndBanner() { if (endedFlag) { endPending = false; renderEndBanner(); } }
  // 게임 종료 결과 모달의 버튼 구성 — [새 게임] [이 게임 한 번 더] (+복기·공유) [취소]
  //  · o: { onNew, onReplay, extra:[{label, cls, onClick}] }
  //  · extra 에는 '한 판 되짚기'·'결과 공유' 같은 보조 버튼을 넣습니다.
  function endModalButtons(overlayEl, o) {
    o = o || {};
    var bs = [
      { label: '새 게임', cls: 'primary', onClick: function () { if (o.onNew) o.onNew(); } },
      { label: '이 게임 한 번 더', cls: '', onClick: function () { if (o.onReplay) o.onReplay(); } }
    ];
    (o.extra || []).forEach(function (b) { if (b) bs.push(b); });
    bs.push({ label: '취소', cls: 'ghost', onClick: function () { cancelEnd(overlayEl); } });
    return bs;
  }
  // 종료 모달 '취소' — 팝업·배너를 모두 닫고 끝난 판 화면을 그대로 유지합니다.
  function cancelEnd(overlayEl) {
    endPending = false;
    hideOverlay(overlayEl || document.getElementById('overlay'));
    hideEndBanner();
  }

  // =========================================================================
  // 🔍 한 판 되짚기 (복기) 패널 — 오목 · 마작 솔리테어 · 사천성 공통
  //  · opts: { total, start, unit, summary, points:[{step,label}], onStep(step)->note, onClose() }
  //  · 보드 아래에 붙는 인라인 패널: 이전/다음 · 처음/끝 · 슬라이더 · 주요 분기점 칩 · 한 줄 설명
  // =========================================================================
  var reviewPanelEl = null, reviewOpts = null, reviewStepNow = 0;
  function setReviewStep(step) {
    if (!reviewPanelEl || !reviewOpts) return;
    var total = reviewOpts.total || 0;
    step = Math.max(0, Math.min(total, step | 0));
    reviewStepNow = step;
    var pos = reviewPanelEl.querySelector('#reviewPos');
    if (pos) pos.textContent = step + ' / ' + total + (reviewOpts.unit || '수');
    var range = reviewPanelEl.querySelector('#reviewRange');
    if (range) range.value = String(step);
    var note = '';
    try { note = reviewOpts.onStep(step) || ''; } catch (e) { note = ''; }
    var noteEl = reviewPanelEl.querySelector('#reviewNote');
    if (noteEl) noteEl.textContent = note;
    Array.prototype.forEach.call(reviewPanelEl.querySelectorAll('.rp-chip'), function (b) {
      b.classList.toggle('on', +b.dataset.step === step);
    });
    reviewPanelEl.dataset.step = String(step);
  }
  function closeReview() {
    if (!reviewPanelEl) return;
    var o = reviewOpts;
    reviewPanelEl.hidden = true;
    reviewPanelEl.dataset.step = '';
    reviewPanelEl = null; reviewOpts = null;
    if (o && o.onClose) { try { o.onClose(); } catch (e) { /* noop */ } }
  }
  function isReviewOpen() { return !!reviewPanelEl; }
  function openReview(opts) {
    closeReview();
    opts = opts || {};
    var host = document.querySelector('.board-wrap') || document.querySelector('.sudoku-board-card') || document.body;
    var el = document.getElementById('reviewPanel');
    if (!el) {
      el = document.createElement('div');
      el.id = 'reviewPanel';
      el.className = 'review-panel';
      el.setAttribute('role', 'region');
      el.setAttribute('aria-label', '한 판 되짚기');
      el.innerHTML =
        '<div class="rp-head"><span class="rp-title">' + icon('search', 16) + ' 한 판 되짚기</span><button type="button" class="btn small ghost rp-close" id="reviewClose" aria-label="복기 닫기">' + icon('close', 12) + ' 닫기</button></div>' +
        '<p class="rp-summary" id="reviewSummary"></p>' +
        '<div class="rp-controls">' +
          '<button type="button" class="btn small rp-btn" id="reviewFirst" aria-label="처음으로">' + icon('first', 14) + '</button>' +
          '<button type="button" class="btn small rp-btn" id="reviewPrev">' + icon('prev', 14) + ' 이전</button>' +
          '<span class="rp-pos" id="reviewPos">0 / 0</span>' +
          '<button type="button" class="btn small rp-btn" id="reviewNext">다음 ' + icon('next', 14) + '</button>' +
          '<button type="button" class="btn small rp-btn" id="reviewLast" aria-label="끝으로">' + icon('last', 14) + '</button>' +
        '</div>' +
        '<input type="range" class="rp-range" id="reviewRange" min="0" max="1" step="1" value="0" aria-label="수순 이동">' +
        '<div class="rp-points" id="reviewPoints"></div>' +
        '<p class="rp-note" id="reviewNote"></p>';
      if (host && host.parentNode) host.parentNode.insertBefore(el, host.nextSibling);
      else document.body.appendChild(el);
      el.querySelector('#reviewClose').addEventListener('click', closeReview);
      el.querySelector('#reviewFirst').addEventListener('click', function () { setReviewStep(0); });
      el.querySelector('#reviewPrev').addEventListener('click', function () { setReviewStep(reviewStepNow - 1); });
      el.querySelector('#reviewNext').addEventListener('click', function () { setReviewStep(reviewStepNow + 1); });
      el.querySelector('#reviewLast').addEventListener('click', function () { setReviewStep(reviewOpts ? (reviewOpts.total || 0) : 0); });
      el.querySelector('#reviewRange').addEventListener('input', function () { setReviewStep(+this.value); });
    }
    reviewOpts = opts;
    reviewPanelEl = el;
    el.hidden = false;
    var sum = el.querySelector('#reviewSummary');
    if (sum) sum.textContent = opts.summary || '';
    var range = el.querySelector('#reviewRange');
    if (range) { range.min = '0'; range.max = String(opts.total || 0); }
    var pts = el.querySelector('#reviewPoints');
    if (pts) {
      pts.innerHTML = '';
      (opts.points || []).forEach(function (pt) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'btn small rp-chip';
        b.dataset.step = String(pt.step);
        b.textContent = pt.label + ' · ' + pt.step + (opts.unit || '수') + '째';
        b.addEventListener('click', function () { setReviewStep(pt.step); });
        pts.appendChild(b);
      });
    }
    setReviewStep(opts.start == null ? (opts.total || 0) : opts.start);
    try { el.scrollIntoView({ block: 'nearest' }); } catch (e2) { /* noop */ }
  }

  // ---- 카드 DOM ----
  // 앞면 카드: 윗줄 인덱스(.c-tl.card-head — 숫자와 무늬를 가로로 나란히 K♠ · 10♦)
  //            + 가운데 큰 무늬/코트 엠블럼 + 오른쪽 아래 뒤집힌 인덱스(.c-br)
  // 겹쳐 쌓인 카드도 윗줄 인덱스 띠(--hd)가 다음 카드에 가리지 않도록 게임판이 겹침 간격을 잡습니다.
  var SUIT_CLASS = ['suit-s', 'suit-h', 'suit-d', 'suit-c'];
  function createCardEl(card, faceUp) {
    var el = document.createElement('div');
    el.className = 'playing-card' + (faceUp ? ' ' + SUIT_CLASS[card.s] + (isRed(card.s) ? ' red' : '') : ' back');
    if (faceUp) {
      var r = card.r;
      el.classList.add(r === 1 ? 'rank-ace' : (r >= 11 ? 'rank-court' : 'rank-pip'));
      var corner = '<span class="c-corner %CLS%"><b>' + RANK[r] + '</b><i>' + suitSVG(card.s) + '</i></span>';
      el.innerHTML = corner.replace('%CLS%', 'c-tl card-head') + cardArtSVG(r, card.s) + corner.replace('%CLS%', 'c-br');
    }
    el.dataset.card = card.r + '-' + card.s;
    el.dataset.uid = card.id || (card.r + '-' + card.s);
    return el;
  }

  function suitSymbol(s) { return '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="' + SUIT_PATHS[SUITS[s].k] + '"/></svg>'; }

  // ---- 카드 윗줄 인덱스 띠 높이(px) ----
  // CSS 의 --hd(calc(var(--cw) * 0.44 / 큰 글씨 0.48))와 같은 값입니다.
  // 게임들이 겹침 간격을 이 높이보다 크게 잡아, 쌓인 카드의 숫자·무늬가 절대 가려지지 않게 합니다.
  // 20261223i · 모바일 가로 몰입 뷰에서는 CSS 와 같이 --hd 를 19px(큰 글씨 20px) 상한으로 고정합니다.
  function cardHeadFactor() { return bigFontOn() ? 0.48 : 0.44; }
  function landscapeHeadH() { return bigFontOn() ? 20 : 19; }
  function cardHeadH(cw) {
    if (landscapeCompactOn()) return landscapeHeadH();
    return Math.round(cw * cardHeadFactor());
  }

  // ---- 보드 폭 계산 ----
  // 부모 .game-board 의 바깥(.board-scroll) 폭을 기준으로 카드 한 장의 폭(cw)을 구합니다.
  // (보드는 내용에 맞춰 줄어들기 때문에 보드 자체가 아니라 스크롤 컨테이너의 폭을 잰다)
  function calcCardWidth(board, cols, gap, min, max) {
    var host = (board && board.parentElement) ? board.parentElement : board;
    var bw = host ? host.clientWidth : 0;
    if (!bw) bw = 360;
    var land = landscapeCompactOn();
    var vh = window.innerHeight || 0;
    // 모바일(<=720px)은 게임판 좌우 패딩을 3px로 최소화해 카드 폭·터치 영역을 최대로 확보
    // 가로 몰입 뷰는 화면 높이가 짧으므로 위·아래 여백을 줄여 세로 공간을 최대한 씁니다.
    var pad = land ? 4 : (bw <= 720 ? 3 : 14);
    var avail = bw - pad * 2;
    // 어떤 화면 폭에서도 열이 잘리거나 가로 스크롤이 생기지 않도록 가용 폭 안에 맞춘다.
    var fit = Math.floor((avail - gap * (cols - 1)) / cols);
    // 20261226b · 큰 보드 모드(기본 켜짐): 데스크톱에서 카드 상한을 20% 키워 보드를 더 크게 보여 줍니다.
    if (!land && bigBoardOn()) max = Math.round(max * (bigFontOn() ? 1.06 : 1.12));
    var cw = Math.max(12, Math.min(max, fit));
    // 가로 몰입 뷰: 화면 폭이 넓어도 카드를 억지로 늘리지 않고 뷰포트 높이 기준으로 상한을 둡니다.
    // 상단 셀 1줄 + 아래 열 카드 12장이 모두 인덱스 높이(--hd) 이상의 간격으로 들어가야
    // 쌓인 카드의 숫자·무늬가 다음 카드에 가리지 않습니다.
    if (land && vh > 0) {
      var headFactor = cardHeadFactor();
      var topGap = Math.round(gap * 1.6);
      var availH = vh - pad * 2 - topGap;
      var cap = Math.floor(availH / (2 * 1.4 + 11 * headFactor));
      // 카드 테두리 1px만큼 인덱스 띠가 아래로 내려가므로 +1px을 더해 실제 가림 0을 보장합니다.
      while (cap > 12 && (2 * Math.round(cap * 1.4) + 11 * (Math.ceil(cap * headFactor) + 1)) > availH) cap--;
      cw = Math.min(cw, Math.max(12, cap));
    }
    return { cw: cw, ch: Math.round(cw * 1.4), pad: pad, bw: bw, land: land };
  }

  // ---- 모바일 가로 사이드 배치 카드 크기 (20261223i: 양옆 여백 없이 화면 폭 꽉 채우기) ----
  // 프리셀·클론다이크·스파이더는 가로 몰입 뷰에서 상단 1줄(빈칸·덱·파운데이션·완성 슬롯)을 좌우 사이드 패널로 빼고
  // 카드 줄(타블로)이 화면 세로 전체(vh - pad*2)를 씁니다. 그 레이아웃에 맞는 카드 폭을 계산합니다.
  //  · 가로: pad*2 + 사이드 패널 + 카드 열이 화면 폭(vw) 전체 안에 들어오는 최대 크기 (우측 미니 칩 자리 예약 없음)
  //  · 세로: 12장이 쌓인 열에서도 상한 --hd(19px) 띠가 다음 카드에 가리지 않는 최대 크기 + 사이드 패널 높이
  //  · 비율: ch = round(cw × 1.2) — 가로 몰입 뷰 전용 컴팩트 카드 (세로·데스크톱은 기존 1.4 유지)
  //  · 카드가 max 상한에 닿아 가로 여유가 남으면 gap 을 maxGap 까지 늘려 양쪽 끝을 꽉 채웁니다.
  //  opts = { cols, gap, pad, min, max, maxGap, absoluteMax, extraW(cw, ch, gap) → 타블로 바깥(사이드 패널 + 사이 간격) 폭, panelH(cw, ch, gap) → 사이드 패널 높이 }
  var LAND_CH_RATIO = 1.2;
  function landscapeCardH(cw) { return Math.round(cw * LAND_CH_RATIO); }
  function calcLandscapeCardWidth(vw, vh, opts) {
    var pad = opts.pad || 6, gap = opts.gap || 4, cw = opts.max;
    var limitW = opts.limitW || vw;
    var availH = vh - pad * 2;
    function fanFor(w) { return cardHeadH(w) + Math.max(2, Math.round(w * 0.05)); }
    function totalW(w, g) {
      var ch = landscapeCardH(w);
      var ex = opts.extraW ? opts.extraW(w, ch, g) : 0;
      return pad * 2 + ex + w * opts.cols + g * (opts.cols - 1);
    }
    function tooTall(w, g) {
      var ch = landscapeCardH(w);
      if (ch + 11 * fanFor(w) > availH) return true;
      if (opts.panelH && opts.panelH(w, ch, g) > availH) return true;
      return false;
    }
    while (cw > opts.min && (totalW(cw, gap) > limitW || tooTall(cw, gap))) cw--;
    if (opts.maxGap) {
      while (gap < opts.maxGap && totalW(cw, gap + 1) <= limitW && !tooTall(cw, gap + 1)) gap++;
      // 간격 상한에서도 가로 여유가 남으면(넓은 가로 화면) 카드 폭을 키워 화면 폭을 꽉 채웁니다.
      var absMax = opts.absoluteMax || opts.max;
      while (cw < absMax && totalW(cw + 1, gap) <= limitW && !tooTall(cw + 1, gap)) cw++;
    }
    return { cw: cw, ch: landscapeCardH(cw), pad: pad, gap: gap };
  }

  // ---- 원탭(1-Tap) 이동 설정 ----
  // 2026-12-23부터 모바일·데스크톱 모두 기본 ON. 카드를 한 번 누르면 알맞은 곳으로 즉시 이동합니다.
  // 사용자가 '원탭 이동' 단추로 바꾼 값은 localStorage['md:onepoint'] 에 저장된다.
  function isMobileLike() {
    try {
      if (window.matchMedia) {
        if (window.matchMedia('(max-width: 720px)').matches) return true;
        if (window.matchMedia('(pointer: coarse)').matches) return true;
      }
    } catch (e) { /* noop */ }
    return (window.innerWidth || 1024) <= 720;
  }
  function oneTapOn() {
    var v = get('onepoint', null);
    if (v === true || v === 1 || v === '1' || v === 'on') return true;
    if (v === false || v === 0 || v === '0' || v === 'off') return false;
    return true; // 기본값: 데스크톱·모바일 모두 원탭 이동 ON
  }
  function bindOneTapToggle(btn, onChange) {
    if (!btn) return;
    function sync() {
      var on = oneTapOn();
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.classList.toggle('on', on);
    }
    btn.addEventListener('click', function () {
      var next = !oneTapOn();
      set('onepoint', next ? '1' : '0');
      sync();
      if (onChange) onChange(next);
      toast(next ? '원탭 이동 켜짐 — 카드를 한 번만 탭하면 알맞은 곳으로 자동 이동합니다.' : '원탭 이동 꺼짐 — 카드를 탭해 선택한 뒤 대상을 탭하세요.');
    });
    sync();
  }

  // =========================================================================
  // 효과음 (Web Audio API 합성 · 외부 오디오 파일 없음)
  // =========================================================================
  var soundCtx = null;
  var soundNoise = null;
  var soundUnlocked = false;
  function unlockSound() {
    var was = soundUnlocked;
    soundUnlocked = true;
    if (!was && ambientMode !== 'off' && !ambientNodes) startAmbient(ambientMode);
  }
  try {
    document.addEventListener('pointerdown', unlockSound, { capture: true, passive: true });
    document.addEventListener('keydown', unlockSound, { capture: true });
    document.addEventListener('touchstart', unlockSound, { capture: true, passive: true });
  } catch (e) { /* noop */ }

  function soundEnabled() {
    var v = get('sound', null);
    if (v === null) return true; // 기본: 켜짐
    return !(v === false || v === 0 || v === '0' || v === 'off');
  }
  function setSoundEnabled(on) { set('sound', !!on); }
  function getSoundCtx() {
    var C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    if (!soundCtx) {
      try { soundCtx = new C(); } catch (e) { return null; }
    }
    if (soundCtx.state === 'suspended') { try { soundCtx.resume(); } catch (e) { /* noop */ } }
    return soundCtx;
  }
  function getNoise(ctx) {
    if (soundNoise && soundNoise.sampleRate === ctx.sampleRate) return soundNoise;
    var len = Math.floor(ctx.sampleRate * 0.5);
    var buf = ctx.createBuffer(1, len, ctx.sampleRate);
    var d = buf.getChannelData(0);
    for (var i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    soundNoise = buf;
    return buf;
  }
  function envGain(ctx, t0, vol, attack, decay) {
    var g = ctx.createGain();
    var a = Math.max(0.003, attack || 0.005);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0003, vol), t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + a + Math.max(0.02, decay));
    g.connect(ctx.destination);
    return g;
  }
  function tone(ctx, o) {
    var osc = ctx.createOscillator();
    var a = Math.max(0.003, o.attack || 0.005);
    osc.type = o.type || 'triangle';
    osc.frequency.setValueAtTime(o.f, o.t0);
    if (o.to) osc.frequency.exponentialRampToValueAtTime(o.to, o.t0 + a + o.dur);
    osc.connect(envGain(ctx, o.t0, o.vol || 0.08, o.attack, o.dur));
    osc.start(o.t0);
    osc.stop(o.t0 + a + o.dur + 0.06);
  }
  function noiseHit(ctx, o) {
    var src = ctx.createBufferSource();
    src.buffer = getNoise(ctx);
    src.loop = true;
    var flt = ctx.createBiquadFilter();
    var a = Math.max(0.003, o.attack || 0.004);
    flt.type = o.type || 'bandpass';
    flt.frequency.setValueAtTime(o.f, o.t0);
    if (o.to) flt.frequency.exponentialRampToValueAtTime(o.to, o.t0 + a + o.dur);
    flt.Q.value = o.q || 0.9;
    src.connect(flt);
    flt.connect(envGain(ctx, o.t0, o.vol || 0.1, o.attack, o.dur));
    src.start(o.t0);
    src.stop(o.t0 + a + o.dur + 0.08);
  }
  // 둥글고 따뜻한 나무·마림바 '톡톡' 톤 (2026-12-24b)
  //  · 날카로운 고주파·노이즈 버스트 대신 부드러운 sine 기본음 + 소량의 배음(sine/triangle) + 짧은 어택과 자연 감쇠.
  function woodTone(ctx, o) {
    var f = o.f, t0 = o.t0, vol = o.vol == null ? 0.07 : o.vol, dur = o.dur || 0.14;
    var a = Math.max(0.004, o.attack == null ? 0.008 : o.attack);
    var cut = o.cut || 2200;
    function partial(mult, type, v, d, detune) {
      var osc = ctx.createOscillator();
      osc.type = type;
      osc.frequency.setValueAtTime(f * mult * (detune || 1), t0);
      var g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(Math.max(0.0004, v), t0 + a);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + a + Math.max(0.02, d));
      var lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.setValueAtTime(cut, t0);
      lp.Q.value = 0.35;
      osc.connect(g); g.connect(lp); lp.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + a + d + 0.06);
    }
    partial(1, 'sine', vol, dur, 1);                                        // 부드러운 기본음
    partial(2, 'triangle', vol * (o.h2 == null ? 0.11 : o.h2), dur * 0.5, 1.002); // 소량의 2배 triangle 배음
    if (o.h4) partial(4, 'sine', vol * o.h4, dur * 0.24, 1.004);           // 은은한 마림바 4배음
    if (o.body !== false) partial(0.5, 'sine', vol * 0.22, dur * 0.85, 1); // 따뜻한 몸통 공명
  }
  function playSound(name) {
    logSound({ name: name });
    if (!soundEnabled() || !soundUnlocked) return;
    var ctx = getSoundCtx();
    if (!ctx) return;
    try {
      var t = ctx.currentTime + 0.005;
      if (name === 'select') {
        // 카드 집기 — 가볍고 둥근 '톡'
        woodTone(ctx, { f: 587.33, vol: 0.048, dur: 0.08, t0: t, h2: 0.08, body: false });
      } else if (name === 'place' || name === 'move') {
        // 카드 놓기/이동 — 나무판 위 '톡톡' 두 번의 둥근 울림
        woodTone(ctx, { f: 392, vol: 0.082, dur: 0.17, t0: t, h2: 0.11, h4: 0.035 });
        woodTone(ctx, { f: 523.25, vol: 0.05, dur: 0.13, t0: t + 0.028, h2: 0.07, body: false });
      } else if (name === 'flip' || name === 'draw') {
        // 카드 뒤집기/뽑기 — 부드러운 '톡' 하나
        woodTone(ctx, { f: 493.88, vol: 0.06, dur: 0.12, t0: t, h2: 0.1, body: false });
      } else if (name === 'deal') {
        // 게임 시작 — 왼쪽에서 오른쪽으로 톡톡톡톡
        var seq = [392, 440, 493.88, 587.33];
        for (var i = 0; i < seq.length; i++) woodTone(ctx, { f: seq[i], vol: 0.05, dur: 0.12, t0: t + i * 0.048, h2: 0.09, body: false });
      } else if (name === 'dealcard') {
        // 스파이더 카드 한 장 날아 안착 — 둥근 나무 '톡' (카드마다 미세하게 다른 높이)
        var jf = 440 * (1 + (Math.random() - 0.5) * 0.05);
        woodTone(ctx, { f: jf, vol: 0.05, dur: 0.13, t0: t, h2: 0.1, body: true });
      } else if (name === 'tile') {
        // 마작패 집기 — 단단하지만 둥근 나무·상아 '톡'
        woodTone(ctx, { f: 349.23, vol: 0.078, dur: 0.11, t0: t, h2: 0.13, h4: 0.03, body: true });
      } else if (name === 'match') {
        // 짝 맞춰 사라질 때 — 맑고 둥근 '톡톡' 두 음
        woodTone(ctx, { f: 659.25, vol: 0.064, dur: 0.17, t0: t, h2: 0.09 });
        woodTone(ctx, { f: 987.77, vol: 0.034, dur: 0.16, t0: t + 0.04, h2: 0.05, body: false });
      } else if (name === 'stone') {
        // 바둑알 놓는 소리 — 나무 판 위 돌의 찰진 '톡' (노이즈 없이 둥글게)
        woodTone(ctx, { f: 261.63, vol: 0.085, dur: 0.13, t0: t, attack: 0.005, h2: 0.16, h4: 0.05, body: true, cut: 1800 });
        woodTone(ctx, { f: 523.25, vol: 0.032, dur: 0.07, t0: t + 0.004, h2: 0.04, body: false });
      } else if (name === 'undo') {
        // 되돌리기 — 한 음 내려가는 부드러운 '톡톡'
        woodTone(ctx, { f: 440, vol: 0.058, dur: 0.12, t0: t, h2: 0.09, body: false });
        woodTone(ctx, { f: 329.63, vol: 0.046, dur: 0.13, t0: t + 0.055, h2: 0.07, body: false });
      } else if (name === 'invalid') {
        // 잘못된 조작 — 낮고 둥근 짧은 '툭' (날카로운 square 제거)
        woodTone(ctx, { f: 174.61, vol: 0.055, dur: 0.12, t0: t, h2: 0.05, body: false, cut: 900 });
      } else if (name === 'complete') {
        // 세트 완성 — 따뜻한 마림바 아르페지오
        [523.25, 659.25, 783.99, 1046.5].forEach(function (f, i) {
          woodTone(ctx, { f: f, vol: 0.064, dur: 0.22, t0: t + i * 0.072, h2: 0.09 });
        });
      } else if (name === 'clear') {
        // 블록 퍼즐 1줄 완성 — 맑은 마림바 ‘톡톡’ 화음
        woodTone(ctx, { f: 659.25, vol: 0.066, dur: 0.16, t0: t, h2: 0.09, h4: 0.03 });
        woodTone(ctx, { f: 783.99, vol: 0.052, dur: 0.18, t0: t + 0.05, h2: 0.08 });
        woodTone(ctx, { f: 987.77, vol: 0.04, dur: 0.2, t0: t + 0.1, h2: 0.06, body: false });
      } else if (name === 'combo') {
        // 블록 퍼즐 2줄 이상 콤보 클리어 — 더 풍성한 ‘톡톡’ 마림바 화음
        [523.25, 659.25, 783.99, 1046.5, 1318.51].forEach(function (f, i) {
          woodTone(ctx, { f: f, vol: 0.062, dur: 0.24, t0: t + i * 0.058, h2: 0.09, h4: 0.03, body: i % 2 === 0 });
          woodTone(ctx, { f: f / 2, vol: 0.03, dur: 0.26, t0: t + i * 0.058, h2: 0.04, body: false });
        });
      } else if (name === 'fanfare') {
        // 승리 팡파레 (2026-12-24e) — 경쾌한 트럼펫풍 상행 4음 + 밝은 마림바 아르페지오 화음
        var fanNotes = [523.25, 659.25, 783.99, 1046.5];
        fanNotes.forEach(function (f, i) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.05, dur: 0.2, t0: t + i * 0.09, attack: 0.012 });
          woodTone(ctx, { f: f, vol: 0.05, dur: 0.2, t0: t + i * 0.09, h2: 0.1, h4: 0.03, body: i === 0 });
        });
        [1046.5, 1318.51, 1567.98].forEach(function (f, i) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.04, dur: 0.42, t0: t + 0.42 + i * 0.02, attack: 0.012 });
          woodTone(ctx, { f: f, vol: 0.045, dur: 0.44, t0: t + 0.42 + i * 0.02, h2: 0.08, body: false });
        });
      } else if (name === 'overtake') {
        // 20261225h · 직전 기록 추월 — 밝은 종소리 같은 상승 3음(딩-딩-딩) + 반짝임
        [783.99, 1046.5, 1318.51].forEach(function (f, i) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.056, dur: 0.26, t0: t + i * 0.075, attack: 0.008 });
          woodTone(ctx, { f: f, vol: 0.05, dur: 0.24, t0: t + i * 0.075, h2: 0.1, h4: 0.03, body: i === 0 });
        });
        tone(ctx, { type: 'sine', f: 2093, vol: 0.02, dur: 0.36, t0: t + 0.22, attack: 0.01 });
      } else if (name === 'tierup') {
        // 20261225h · 티어 승급 팡파레 — 웅장한 저음 화음 + 상행 트럼펫 4음 + 반짝이는 아르페지오
        [261.63, 329.63, 392].forEach(function (f) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.04, dur: 0.5, t0: t, attack: 0.02 });
        });
        [523.25, 659.25, 783.99, 1046.5, 1318.51].forEach(function (f, i) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.052, dur: 0.24, t0: t + i * 0.095, attack: 0.012 });
          woodTone(ctx, { f: f, vol: 0.05, dur: 0.24, t0: t + i * 0.095, h2: 0.1, h4: 0.03, body: i === 0 });
        });
        [1046.5, 1318.51, 1567.98, 2093].forEach(function (f, i) {
          tone(ctx, { type: 'triangle', f: f, vol: 0.04, dur: 0.5, t0: t + 0.56 + i * 0.03, attack: 0.012 });
          woodTone(ctx, { f: f, vol: 0.045, dur: 0.5, t0: t + 0.56 + i * 0.03, h2: 0.08, body: false });
        });
      } else if (name === 'win') {
        // 승리 — 포근한 마림바 화음 (고주파 노이즈 없음)
        var notes = [523.25, 659.25, 783.99, 1046.5, 1318.51, 1567.98];
        notes.forEach(function (f, i) {
          woodTone(ctx, { f: f, vol: 0.072, dur: 0.32, t0: t + i * 0.085, h2: 0.09, body: i % 2 === 0 });
          woodTone(ctx, { f: f / 2, vol: 0.038, dur: 0.34, t0: t + i * 0.085, h2: 0.04, body: false });
        });
        woodTone(ctx, { f: 2093, vol: 0.022, dur: 0.4, t0: t + 0.26, h2: 0.02, body: false, cut: 3200 });
      }
    } catch (e) { /* 오디오 실패는 조용히 무시 */ }
  }
  function bindSoundToggle(btn) {
    if (!btn) return;
    function sync() {
      var on = soundEnabled();
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.innerHTML = icon(on ? 'soundOn' : 'soundOff', 16);
      btn.setAttribute('aria-label', on ? '효과음 끄기' : '효과음 켜기');
      btn.title = on ? '효과음 끄기' : '효과음 켜기';
      btn.classList.toggle('muted', !on);
    }
    btn.addEventListener('click', function () {
      var next = !soundEnabled();
      setSoundEnabled(next);
      sync();
      if (next) playSound('select');
      toast(next ? '효과음을 켰습니다.' : '효과음을 껐습니다.');
    });
    sync();
  }

  // =========================================================================
  // 드래그 고스트 — 60fps 추적 · scale(1.03) · 깊은 그림자
  // =========================================================================
  function applyGhost(g) {
    g.style.transform = 'translate3d(' + (g._x - g._ox).toFixed(2) + 'px,' + (g._y - g._oy).toFixed(2) + 'px,0) scale(1.03)';
  }
  function showGhost(cards, faceUps, x, y, offsets, cw, ch, grabX, grabY) {
    var ghost = document.createElement('div');
    ghost.className = 'drag-ghost lifted';
    var chh = ch || Math.round(cw * 1.4);
    ghost.style.width = cw + 'px';
    ghost.style.setProperty('--cw', cw + 'px');
    ghost.style.setProperty('--ch', chh + 'px');
    for (var i = 0; i < cards.length; i++) {
      var c = createCardEl(cards[i], faceUps[i]);
      c.style.top = (offsets ? offsets[i] : i * 22) + 'px';
      c.style.position = 'absolute';
      c.style.left = '0';
      if (i === 0) c.classList.add('ghost-lead');
      ghost.appendChild(c);
    }
    document.body.appendChild(ghost);
    ghost._ox = (grabX == null) ? cw * 0.5 : grabX;
    ghost._oy = (grabY == null) ? Math.min(cw * 0.7, chh * 0.5) : grabY;
    ghost._x = x; ghost._y = y;
    ghost._tx = x; ghost._ty = y;
    ghost._raf = 0;
    applyGhost(ghost);
    return ghost;
  }
  function moveGhost(ghost, x, y) {
    if (!ghost) return;
    ghost._tx = x; ghost._ty = y;
    if (ghost._raf) return;
    function step() {
      ghost._raf = 0;
      var dx = ghost._tx - ghost._x, dy = ghost._ty - ghost._y;
      if (Math.abs(dx) < 0.12 && Math.abs(dy) < 0.12) {
        ghost._x = ghost._tx; ghost._y = ghost._ty;
        applyGhost(ghost);
        return;
      }
      ghost._x += dx * 0.55;
      ghost._y += dy * 0.55;
      applyGhost(ghost);
      ghost._raf = requestAnimationFrame(step);
    }
    ghost._raf = requestAnimationFrame(step);
  }
  function removeGhost(ghost) {
    if (!ghost) return;
    if (ghost._raf) { cancelAnimationFrame(ghost._raf); ghost._raf = 0; }
    if (ghost.parentNode) ghost.parentNode.removeChild(ghost);
  }

  // ---- 드롭 대상 스냅 하이라이트 ----
  // selector 영역 중 현재 src 에 합법적인 곳에 .drop-ok, 포인터에 가장 가까운 곳에 .drop-hover
  function prepareDropZones(root, selector, parseFn, isValidFn) {
    var zones = [];
    if (!root) return zones;
    var els = root.querySelectorAll(selector);
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var dst = parseFn(el);
      if (!dst) continue;
      if (isValidFn && !isValidFn(dst)) continue;
      var r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      zones.push({ el: el, dst: dst, rect: r, left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: r.width, h: r.height });
      el.classList.add('drop-ok');
    }
    return zones;
  }
  function hoverDropZone(zones, x, y, limit) {
    if (!zones || !zones.length) return null;
    var best = null, bestD0 = 1e9;
    var lim = limit || 40;
    for (var i = 0; i < zones.length; i++) {
      var z = zones[i];
      var padX = Math.max(10, z.w * 0.45);
      var padY = Math.min(26, Math.max(12, z.h * 0.28));
      var dx0 = Math.max(z.left - x, 0, x - z.right);
      var dy0 = Math.max(z.top - y, 0, y - z.bottom);
      var dx1 = Math.max(z.left - padX - x, 0, x - (z.right + padX));
      var dy1 = Math.max(z.top - padY - y, 0, y - (z.bottom + padY));
      var over = Math.sqrt(dx1 * dx1 + dy1 * dy1);
      if (over > lim) continue;
      // 실제 영역과의 거리를 우선하되, 여유 히트박스 거리도 약하게 반영
      var d0 = Math.sqrt(dx0 * dx0 + dy0 * dy0 * 0.55) + over * 0.2;
      if (d0 < bestD0) { bestD0 = d0; best = z; }
    }
    return best;
  }
  function clearDropZones(zones) {
    if (!zones) return;
    for (var i = 0; i < zones.length; i++) zones[i].el.classList.remove('drop-ok', 'drop-hover');
  }
  function setDropHover(prevEl, nextEl) {
    if (prevEl === nextEl) return nextEl;
    if (prevEl) prevEl.classList.remove('drop-hover');
    if (nextEl) nextEl.classList.add('drop-hover');
    return nextEl;
  }

  function closestEl(x, y, selector) {
    var el = document.elementFromPoint(x, y);
    if (!el || !el.closest) return null;
    return el.closest(selector);
  }

  // =========================================================================
  // FLIP — 카드가 궤적을 따라 부드럽게 날아 안착하는 이동 애니메이션 (2026-12-24d · 20261225c 완화)
  //  · 개별 비행 720ms · cubic-bezier(0.3, 0.55, 0.22, 1) 완만한 가속 + 긴 감속 — 눈으로 궤적을 따라가기 편한 '사라락'
  //  · 연속 자동 이동(안전 카드 자동 파운데이션·자동 완성)은 320ms 간격으로 다음 카드가 뒤따라 출발
  //  · 뒷면 → 앞면 공개는 2단계 3D rotateY(±90°) + 뒷면 커버(.card-flip-cover) 로 진짜 뒤집히는 연출(360ms)
  //  · opts.stagger(ms) 를 주면 여러 장이 한 번에 움직일 때도 순차적으로 출발합니다.
  // =========================================================================
  function prefersReducedMotion() {
    try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }
    catch (e) { return false; }
  }
  // 렌더링 직전에 현재 카드 위치를 기록 (uid 별로 DOM 순서대로 쌓아 둡니다 — 같은 uid 가 중복돼도 안전하게 짝지음)
  function captureRects(root) {
    var map = {};
    if (!root) return map;
    var els = root.querySelectorAll('.playing-card[data-uid]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var r = el.getBoundingClientRect();
      var entry = { x: r.left, y: r.top, back: el.classList.contains('back') };
      var key = el.dataset.uid;
      if (!map[key]) map[key] = [entry]; else map[key].push(entry);
    }
    return map;
  }
  // 렌더링 직후에 이전 위치 → 새 위치로 부드럽게 이동
  var FLIP_MS = 720;
  var FLIP_EASE = 'cubic-bezier(0.3, 0.55, 0.22, 1)';
  var AUTO_STEP_MS = 320;
  var FLIP_REVEAL_MS = 360; // 뒷면 → 앞면 2단계 뒤집기 길이(CSS .card-reveal 과 같은 값)
  // 뒷면 → 앞면으로 공개된 카드에 진짜 뒤집기 연출을 붙입니다(앞 절반: 뒷면 커버가 rotateY 0→90°, 뒤 절반: 앞면이 -90°→0°).
  // 카드 DOM(뒷면 무늬)은 .card-flip-cover 가 대신 그려 주고, CSS 애니메이션이 끝나면 조용히 제거합니다.
  function attachRevealFlip(el) {
    if (!el || el.querySelector('.card-flip-cover')) return;
    el.classList.add('card-reveal');
    var cov = document.createElement('span');
    cov.className = 'card-flip-cover';
    cov.setAttribute('aria-hidden', 'true');
    el.appendChild(cov);
    (function (node) {
      setTimeout(function () {
        node.classList.remove('card-reveal');
        var c = node.querySelector('.card-flip-cover');
        if (c && c.parentNode) c.parentNode.removeChild(c);
      }, FLIP_REVEAL_MS + 30);
    })(el);
  }
  // ---- 목적지 더미 '쌓임' 언더레이 (20261225g) ----
  //  · 카드가 홈칸(파운데이션)이나 버린 더미로 날아가는(FLIP .flipping) 동안, 그 자리에 있던
  //    직전 맨 위 카드를 목적지에 깔아 둡니다. → 날아가는 동안에도 목적지가 텅 비어 보이지 않고
  //    "기존 더미 위에 새 카드가 얹히는" 느낌이 납니다.
  //  · 비행이 끝나면(FLIP_MS + 220ms) 조용히 제거합니다. 비행 중이 아니면 아무것도 만들지 않습니다.
  //  · 데이터 속성(data-uid·data-z)은 붙이지 않아 FLIP 짝짓기·조작 선택자에 끼어들지 않습니다.
  function pileUnderlay(pile, prev, top, beforeEl) {
    if (!pile || !prev || !top || prefersReducedMotion()) return null;
    if (!top.classList.contains('flipping')) return null;
    if (pile.querySelector('.playing-card.found-under')) return null;
    var under = createCardEl({ r: prev.r, s: prev.s }, true);
    under.classList.add('found-under');
    under.setAttribute('aria-hidden', 'true');
    under.removeAttribute('data-uid');
    under.removeAttribute('data-z');
    under.removeAttribute('data-i');
    under.removeAttribute('data-c');
    under.style.pointerEvents = 'none';
    if (beforeEl && beforeEl.parentNode === pile) pile.insertBefore(under, beforeEl);
    else pile.insertBefore(under, pile.firstChild);
    setTimeout(function () { if (under && under.parentNode) under.parentNode.removeChild(under); }, FLIP_MS + 220);
    return under;
  }
  function playFlip(root, prev, opts) {
    if (!root || !prev || prefersReducedMotion()) return 0;
    opts = opts || {};
    var dur = opts.duration || FLIP_MS;
    var easing = opts.easing || FLIP_EASE;
    var stagger = Math.max(0, opts.stagger || 0);
    var els = root.querySelectorAll('.playing-card[data-uid]');
    var moves = [];
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var q = prev[el.dataset.uid];
      if (!q || !q.length) continue;
      var p = q.shift();
      // 뒤집혀서 앞면이 된 카드: 2단계 3D 뒤집기(뒷면 → 앞면)
      if (p.back && !el.classList.contains('back')) attachRevealFlip(el);
      var r = el.getBoundingClientRect();
      var dx = p.x - r.left, dy = p.y - r.top;
      if (Math.abs(dx) < 1.2 && Math.abs(dy) < 1.2) continue;
      moves.push({ el: el, dx: dx, dy: dy });
    }
    if (!moves.length) return 0;
    for (var m = 0; m < moves.length; m++) {
      var node = moves[m].el;
      node._flipZ = node.style.zIndex;
      node.classList.add('flipping');
      node.dataset.flipDur = String(dur);
      if (stagger) node.dataset.flipDelay = String(m * stagger);
      node.style.transition = 'none';
      node.style.transform = 'translate3d(' + moves[m].dx.toFixed(2) + 'px,' + moves[m].dy.toFixed(2) + 'px,0)';
      // 이동 중인 카드는 최상단으로 — 다른 카드 위를 미끄러지듯 지나갑니다.
      node.style.zIndex = String(120 + m);
    }
    void root.offsetWidth; // 강제 리플로우
    requestAnimationFrame(function () {
      for (var m2 = 0; m2 < moves.length; m2++) {
        var node2 = moves[m2].el;
        if (!node2.parentNode) continue;
        var delay2 = stagger ? m2 * stagger : 0;
        node2.style.transition = 'transform ' + dur + 'ms ' + easing + (delay2 ? ' ' + delay2 + 'ms' : '');
        node2.style.transform = 'translate3d(0,0,0)';
      }
    });
    var total = dur + (moves.length - 1) * stagger + 90;
    setTimeout(function () {
      for (var m3 = 0; m3 < moves.length; m3++) {
        var node3 = moves[m3].el;
        node3.classList.remove('flipping');
        node3.style.transition = '';
        node3.style.transform = '';
        node3.style.zIndex = node3._flipZ || '';
        delete node3.dataset.flipDur;
        delete node3.dataset.flipDelay;
      }
    }, total);
    return moves.length;
  }

  // =========================================================================
  // 승리 세리머니 — 콘페티 + 카드 폭포 (canvas, 100% 자체 코드)
  // =========================================================================
  var fxState = null;
  var FX_COLORS = ['#f94144', '#f3722c', '#f8961e', '#f9c74f', '#90be6d', '#43aa8b', '#4cc9f0', '#4361ee', '#c084fc', '#f472b6', '#fde047', '#34d399'];

  function finishFx() {
    if (!fxState) return;
    cancelAnimationFrame(fxState.raf);
    if (fxState.canvas && fxState.canvas.parentNode) fxState.canvas.parentNode.removeChild(fxState.canvas);
    document.body.classList.remove('fx-on');
    fxState = null;
  }
  function stopCelebrate() { finishFx(); }
  function fxActive() { return !!fxState; }

  function startFx(opts) {
    opts = opts || {};
    var reduced = prefersReducedMotion();
    if (reduced) {
      if (opts.onDone) { var cbR = opts.onDone; opts.onDone = null; cbR(); }
      return false;
    }
    finishFx();

    var canvas = document.createElement('canvas');
    canvas.className = 'fx-canvas';
    canvas.setAttribute('aria-hidden', 'true');
    document.body.appendChild(canvas);
    document.body.classList.add('fx-on');
    var ctx = canvas.getContext('2d');
    if (!ctx) { finishFx(); if (opts.onDone) opts.onDone(); return false; }

    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var W = Math.max(320, window.innerWidth || 1024);
    var H = Math.max(320, window.innerHeight || 768);
    canvas.width = Math.floor(W * dpr);
    canvas.height = Math.floor(H * dpr);
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    var cascade = opts.cascade !== false;
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var winDur = opts.duration != null ? opts.duration : (cascade ? 1950 : 1250);
    var endAt = t0 + winDur;
    var onDone = opts.onDone || null;
    var pieces = [];
    var cards = [];

    function addPiece(x, y, vx, vy, extra) {
      var p = {
        x: x, y: y, vx: vx, vy: vy,
        w: 5 + Math.random() * 6, h: 8 + Math.random() * 8,
        rot: Math.random() * Math.PI * 2, vr: (Math.random() - 0.5) * 0.35,
        color: FX_COLORS[Math.floor(Math.random() * FX_COLORS.length)],
        shape: Math.random() < 0.28 ? 'circle' : (Math.random() < 0.38 ? 'ribbon' : 'rect'),
        life: 0, ttl: 1.6 + Math.random() * 1.1,
        sway: 0.6 + Math.random() * 1.4, ph: Math.random() * Math.PI * 2
      };
      if (extra) for (var k in extra) p[k] = extra[k];
      pieces.push(p);
    }
    function cannon(ox, oy, ang, n, power) {
      for (var i = 0; i < n; i++) {
        var a = ang + (Math.random() - 0.5) * 0.55;
        var sp = power * (0.55 + Math.random() * 0.65);
        addPiece(ox, oy, Math.cos(a) * sp, Math.sin(a) * sp);
      }
    }
    var count = opts.count || 170;
    if (opts.burst) {
      // 한가운데서 사방으로 터지는 작은 축하
      cannon(W * 0.5, H * 0.42, -Math.PI / 2, Math.round(count * 0.5), 520);
      cannon(W * 0.5, H * 0.42, Math.PI / 2, Math.round(count * 0.5), 420);
    } else {
      cannon(W * 0.06, H * 0.78, -Math.PI / 3.1, Math.round(count * 0.34), 760);
      cannon(W * 0.94, H * 0.78, -Math.PI + Math.PI / 3.1, Math.round(count * 0.34), 760);
      for (var ri = 0; ri < Math.round(count * 0.4); ri++) {
        addPiece(Math.random() * W, -20 - Math.random() * H * 0.25,
          (Math.random() - 0.5) * 90, 120 + Math.random() * 160, { ttl: 1.9 + Math.random() * 0.9 });
      }
    }

    // ---- 카드 폭포 ----
    var cardW = 46, cardH = 64;
    var firstCard = document.querySelector('#board .playing-card');
    if (firstCard) {
      var cr = firstCard.getBoundingClientRect();
      if (cr.width > 20) { cardW = Math.max(30, Math.min(64, cr.width * 0.92)); cardH = cardW * 1.4; }
    } else if (W < 500) { cardW = 34; cardH = 48; }

    var sources = opts.sources;
    if (!sources) {
      sources = [];
      if (cascade) {
        var srcEls = document.querySelectorAll('#board .foundation-pile, #board .sp-sets .set-slot.filled');
        for (var si = 0; si < srcEls.length; si++) {
          var rr = srcEls[si].getBoundingClientRect();
          if (rr.width > 0 && rr.height > 0) sources.push({ x: rr.left + rr.width / 2, y: rr.top + rr.height / 2 });
        }
        if (!sources.length) sources.push({ x: W / 2, y: H * 0.3 });
      }
    }
    var deck = makeDeck(1);
    var spawnEvery = cascade ? 26 : 1e9;
    var nextSpawn = t0 + 120;
    var spawnIdx = 0;
    var cardSeq = 0;
    var totalCascade = cascade ? 52 : 0;
    var floorY = H - 10;

    function spawnCard() {
      var src = sources[spawnIdx % sources.length];
      spawnIdx++;
      var card = deck[cardSeq % deck.length];
      cardSeq++;
      var dir = (spawnIdx % 2 === 0) ? 1 : -1;
      cards.push({
        x: src.x + (Math.random() - 0.5) * 10,
        y: src.y + (Math.random() - 0.5) * 8,
        vx: dir * (60 + Math.random() * 170),
        vy: -(360 + Math.random() * 260),
        rot: (Math.random() - 0.5) * 0.8,
        vr: dir * (2.2 + Math.random() * 3.2),
        card: card, bounced: 0, rest: false
      });
    }
    function rrPath(c, x, y, w, h, r) {
      c.beginPath();
      c.moveTo(x + r, y);
      c.arcTo(x + w, y, x + w, y + h, r);
      c.arcTo(x + w, y + h, x, y + h, r);
      c.arcTo(x, y + h, x, y, r);
      c.arcTo(x, y, x + w, y, r);
      c.closePath();
    }
    function drawCard(cd, alpha) {
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(cd.x, cd.y);
      ctx.rotate(cd.rot);
      ctx.shadowColor = 'rgba(0,0,0,0.28)';
      ctx.shadowBlur = 8;
      ctx.shadowOffsetY = 3;
      ctx.fillStyle = '#fffdf7';
      rrPath(ctx, -cardW / 2, -cardH / 2, cardW, cardH, cardW * 0.1);
      ctx.fill();
      ctx.shadowColor = 'transparent';
      ctx.strokeStyle = 'rgba(15,23,42,0.25)';
      ctx.lineWidth = 1;
      rrPath(ctx, -cardW / 2, -cardH / 2, cardW, cardH, cardW * 0.1);
      ctx.stroke();
      var red = cd.card.s === 1 || cd.card.s === 2;
      // 4색 카드 옵션이 켜져 있으면 카드 폭포의 ♦·♣도 파랑·초록으로 그립니다.
      ctx.fillStyle = fourColorOn()
        ? (cd.card.s === 2 ? '#1d4ed8' : cd.card.s === 3 ? '#15803d' : red ? '#c81e3a' : '#172033')
        : (red ? '#c81e3a' : '#172033');
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = '800 ' + Math.round(cardW * 0.42) + 'px system-ui, -apple-system, sans-serif';
      ctx.fillText(RANK[cd.card.r], 0, -cardH * 0.16);
      ctx.font = Math.round(cardW * 0.5) + 'px system-ui, -apple-system, sans-serif';
      ctx.fillText(['♠', '♥', '♦', '♣'][cd.card.s], 0, cardH * 0.22);
      ctx.restore();
    }

    fxState = { canvas: canvas, raf: 0 };
    var lastT = t0;
    function frame(t) {
      if (!fxState) return;
      var dt = Math.min(0.05, Math.max(0, (t - lastT) / 1000));
      lastT = t;
      ctx.clearRect(0, 0, W, H);

      // 카드 생성 (홈 셀에서 차례로 튀어 오름)
      while (cascade && t >= nextSpawn && cardSeq < totalCascade) {
        spawnCard();
        nextSpawn += spawnEvery;
      }

      // 카드 물리 + 그리기
      var remain = endAt - t;
      var cardAlpha = remain < 420 ? Math.max(0, remain / 420) : 1;
      for (var ci = 0; ci < cards.length; ci++) {
        var cd = cards[ci];
        if (!cd.rest) {
          cd.vy += 1500 * dt;
          cd.x += cd.vx * dt;
          cd.y += cd.vy * dt;
          cd.rot += cd.vr * dt;
          if (cd.x < cardW * 0.5) { cd.x = cardW * 0.5; cd.vx = Math.abs(cd.vx) * 0.75; }
          if (cd.x > W - cardW * 0.5) { cd.x = W - cardW * 0.5; cd.vx = -Math.abs(cd.vx) * 0.75; }
          if (cd.y > floorY - cardH / 2 && cd.vy > 0) {
            cd.y = floorY - cardH / 2;
            cd.vy = -cd.vy * 0.56;
            cd.vx *= 0.9;
            cd.vr = -cd.vr * 0.6;
            cd.bounced++;
            if (Math.abs(cd.vy) < 70 || cd.bounced > 6) { cd.rest = true; cd.vx = 0; cd.vy = 0; }
          }
        } else {
          cd.vr *= 0.9;
          cd.rot += cd.vr * dt;
        }
        drawCard(cd, cardAlpha);
      }
      ctx.globalAlpha = 1;

      // 색종이 꽃가루
      for (var pi = pieces.length - 1; pi >= 0; pi--) {
        var p = pieces[pi];
        p.life += dt;
        if (p.life > p.ttl) { pieces.splice(pi, 1); continue; }
        p.vy += 520 * dt;
        p.vx *= (1 - 0.9 * dt);
        p.vy *= (1 - 0.25 * dt);
        p.x += p.vx * dt + Math.sin(p.life * 5 * p.sway + p.ph) * 18 * dt;
        p.y += p.vy * dt;
        p.rot += p.vr * (1 + Math.abs(p.vx) * 0.002);
        var fade = (p.ttl - p.life) < 0.35 ? Math.max(0, (p.ttl - p.life) / 0.35) : 1;
        ctx.save();
        ctx.globalAlpha = fade;
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.fillStyle = p.color;
        if (p.shape === 'circle') {
          ctx.beginPath();
          ctx.arc(0, 0, p.w * 0.55, 0, Math.PI * 2);
          ctx.fill();
        } else if (p.shape === 'ribbon') {
          ctx.fillRect(-p.w * 0.35, -p.h * 0.9, p.w * 0.7, p.h * 1.8);
        } else {
          var sq = Math.abs(Math.cos(p.rot * 1.7));
          ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h * (0.25 + 0.75 * sq));
        }
        ctx.restore();
      }

      // 결과 모달 콜백 (카드 폭포가 펼쳐진 뒤)
      if (onDone && t >= endAt) {
        var cb = onDone;
        onDone = null;
        try { cb(); } catch (e) { /* noop */ }
      }
      // 폭포 시간이 끝나면 카드 정리(서서히 사라진 뒤)
      if (t >= endAt) cards.length = 0;
      // 다 정리되면 캔버스 제거
      if (t > endAt + 800 && !cards.length && !pieces.length) {
        finishFx();
        return;
      }
      if (t > endAt + (winDur > 0 ? 700 : 2200)) { finishFx(); return; }
      fxState.raf = requestAnimationFrame(frame);
    }
    if (opts.winSound !== false) playSound(opts.cascade ? 'fanfare' : 'win');
    fxState.raf = requestAnimationFrame(frame);
    return true;
  }

  // 카드 게임 승리: 콘페티 + 카드 폭포 → onDone (결과 모달)
  function celebrate(opts) {
    opts = opts || {};
    var o = {};
    for (var k in opts) o[k] = opts[k];
    if (o.cascade == null) o.cascade = true;
    if (o.duration == null) o.duration = o.cascade ? 1950 : 1250;
    return startFx(o);
  }
  // 작은 축하(세트 완성 등): 짧은 콘페티만
  function confetti(opts) {
    opts = opts || {};
    var o = {
      cascade: false, count: opts.count || 70, duration: 0,
      winSound: false, burst: true, onDone: null
    };
    return startFx(o);
  }

  // =========================================================================
  // Hey, My Brain! 1단계 — 4색 카드 · 모바일 엄지 조작 바 · 오터치 방지(RESTART 확인)
  //   · 로그인 없는 기록 백업 코드 · 오늘의 도전 결과 공유 · 지난 도전 달력
  //   모두 브라우저 안에서만 동작합니다(서버 전송 0건).
  // =========================================================================

  // ---- 4색 카드 (♠검 ♥빨 ♦파 ♣초) ----
  function fourColorOn() {
    var v = get('fourcolor', null);
    return v === true || v === 1 || v === '1' || v === 'on' || v === 'true';
  }
  function applyFourColor() {
    document.documentElement.dataset.fourcolor = fourColorOn() ? 'on' : 'off';
  }
  function setFourColor(on) {
    set('fourcolor', !!on);
    applyFourColor();
  }

  // ---- 모바일 엄지 조작 바 (모바일 <=720px 하단 고정 · 되돌리기 · 힌트 · 새 게임) ----
  //  · 기존 상단 툴바 버튼(#btn-undo · #btn-hint · #btn-new · #ms-face · #btn-flag)을 그대로 눌러 줍니다.
  //  · ⚙️ 화면·테마의 '📱 엄지 조작 바' 토글로 끄고 켤 수 있습니다(기본 ON · 저장 md:thumbbar).
  function thumbbarOn() {
    var v = get('thumbbar', null);
    return !(v === false || v === 0 || v === '0' || v === 'off' || v === 'false');
  }
  function applyThumbBar() {
    document.documentElement.dataset.thumbbar = thumbbarOn() ? 'on' : 'off';
    var b = document.getElementById('opt-thumbbar');
    if (b) { b.setAttribute('aria-pressed', thumbbarOn() ? 'true' : 'false'); b.classList.toggle('on', thumbbarOn()); }
    // 엄지 바 높이만큼 판 높이를 다시 계산합니다(게임 스크립트가 리사이즈 훅을 정의한 뒤부터).
    if (typeof window.MD_LAYOUT_REFRESH === 'function') { try { window.MD_LAYOUT_REFRESH(); } catch (eTb) { /* noop */ } }
  }
  var THUMB_UNDO_LABEL = { gomoku: '무르기' };
  function buildThumbBar() {
    if (!document.body || document.body.dataset.tab !== 'play') return;
    if (document.getElementById('thumbBar')) return;
    var page = document.body.dataset.page;
    var defs = [];
    function add(id, ico, label, targetId) {
      var t = document.getElementById(targetId);
      if (!t) return;
      defs.push({ id: id, ico: ico, label: label, target: t });
    }
    add('tb-undo', 'undo', THUMB_UNDO_LABEL[page] || '되돌리기', 'btn-undo');
    add('tb-hint', 'bulb', '힌트', 'btn-hint');
    add('tb-flag', 'flag', '깃발', 'btn-flag');
    add('tb-new', page === 'minesweeper' ? 'faceHappy' : 'refresh', page === 'sudoku' ? '새 퍼즐' : '새 게임', page === 'minesweeper' ? 'ms-face' : 'btn-new');
    if (!defs.length) return;
    var bar = document.createElement('nav');
    bar.id = 'thumbBar';
    bar.className = 'thumb-bar';
    bar.setAttribute('aria-label', '엄지 조작 바');
    defs.forEach(function (d) {
      var b = document.createElement('button');
      b.type = 'button';
      b.id = d.id;
      b.className = 'tb-thumb-btn' + (d.id === 'tb-new' ? ' tb-thumb-new' : '');
      b.dataset.target = d.target.id;
      b.innerHTML = '<span class="tt-ico" aria-hidden="true">' + icon(d.ico, 17) + '</span><span class="tt-label">' + d.label + '</span>';
      b.addEventListener('click', function () { d.target.click(); });
      bar.appendChild(b);
    });
    document.body.appendChild(bar);
    function syncOne(d) {
      var b = document.getElementById(d.id);
      if (!b) return;
      b.disabled = !!d.target.disabled;
      var pressed = d.target.getAttribute('aria-pressed');
      if (pressed != null) { b.setAttribute('aria-pressed', pressed); b.classList.toggle('on', pressed === 'true'); }
    }
    defs.forEach(function (d) {
      syncOne(d);
      try {
        new MutationObserver(function () { syncOne(d); }).observe(d.target, { attributes: true, attributeFilter: ['disabled', 'aria-pressed'] });
      } catch (e) { /* noop */ }
    });
  }

  // ---- 20261225b · 모바일 툴바 정리: 통계·보조 조작을 게임판 아래로 분산 ----
  //  · 모바일(≤720px)에서 상단 툴바가 좌아 ⋯ 버튼이 전구·힌트 버튼 위로 겹치고 시간 알약이 잘리던 문제를 막습니다.
  //  · 이동(수) 숫자 알약은 맨 아래 상태 줄(.status-line) 오른쪽(#statusStats)으로,
  //    지뢰찾기 난이도 메뉴·깃발 버튼은 게임판 바로 아래(#belowBar)로 옮깁니다.
  //  · 넓은 화면(>720px)으로 돌아오면 원래 자리(.tb-stats / 툴바)로 되돌립니다. 같은 DOM 노드를 옮겨 붙이므로 ID·기능은 그대로입니다.
  var MOBILE_STATUS_STATS = {
    freecell: ['stat-moves'], klondike: ['stat-moves'], spider: ['stat-moves'],
    gomoku: ['stat-moves'], kakuro: ['stat-filled', 'stat-mistakes'],
    pyramid: ['stat-left', 'stat-moves'], nonogram: ['stat-time'], memory: ['stat-pairs', 'stat-moves', 'stat-combo']
  };
  var MOBILE_BELOW_BAR = {
    minesweeper: ['btn-flag', '.game-toolbar .seg[aria-label="난이도"]']
  };
  var mobileMoveBook = [];   // { el, parent, next }
  function mobileToolbarWanted() {
    try { return !!(window.matchMedia && window.matchMedia('(max-width: 720px)').matches); } catch (e) { return false; }
  }
  function restoreMobileMoved() {
    for (var i = mobileMoveBook.length - 1; i >= 0; i--) {
      var m = mobileMoveBook[i];
      if (!m.parent) continue;
      try {
        if (m.next && m.next.parentNode === m.parent) m.parent.insertBefore(m.el, m.next); else m.parent.appendChild(m.el);
      } catch (eR) { /* noop */ }
      m.el.classList.remove('in-status', 'in-below');
    }
    mobileMoveBook = [];
    var bar = document.getElementById('belowBar');
    if (bar) bar.hidden = true;
  }
  function applyMobileToolbarLayout() {
    if (!document.body || document.body.dataset.tab !== 'play') return false;
    var page = document.body.dataset.page;
    if (!mobileToolbarWanted()) { if (mobileMoveBook.length) restoreMobileMoved(); return false; }
    if (mobileMoveBook.length) return true;
    var statsHost = document.getElementById('statusStats');
    var barHost = document.getElementById('belowBar');
    function moveTo(el, host, cls) {
      if (!el || !host || host.contains(el)) return;
      mobileMoveBook.push({ el: el, parent: el.parentNode, next: el.nextSibling });
      el.classList.add(cls);
      host.appendChild(el);
    }
    var ids = MOBILE_STATUS_STATS[page] || [];
    for (var i = 0; i < ids.length; i++) {
      var b = document.getElementById(ids[i]);
      var pill = b && b.closest ? b.closest('.stat-pill') : null;
      moveTo(pill, statsHost, 'in-status');
    }
    var sels = MOBILE_BELOW_BAR[page] || [];
    for (var k = 0; k < sels.length; k++) {
      var s = sels[k];
      var el = (s.indexOf(' ') < 0 && s.indexOf('.') < 0 && s.indexOf('[') < 0) ? document.getElementById(s) : document.querySelector(s);
      moveTo(el, barHost, 'in-below');
    }
    if (barHost && barHost.children.length) barHost.hidden = false;
    return true;
  }
  try {
    var mqMobile720 = window.matchMedia ? window.matchMedia('(max-width: 720px)') : null;
    if (mqMobile720) {
      var mqMobile720Handler = function () { applyMobileToolbarLayout(); };
      if (mqMobile720.addEventListener) mqMobile720.addEventListener('change', mqMobile720Handler);
      else if (mqMobile720.addListener) mqMobile720.addListener(mqMobile720Handler);
    }
  } catch (eMq720) { /* noop */ }

  // ---- 모바일 가로 몰입 뷰: 우상단(스도쿠는 우하단) 아주 작은 반투명 미니 칩 ----
  //  · 가로(landscape · height ≤ 540px)에서만 CSS로 보입니다. 세로로 돌리면 자동으로 숨습니다.
  var landChipsBox = null;
  function ensureLandscapeChips() {
    if (!document.body || document.body.dataset.tab !== 'play') return null;
    var old = document.getElementById('landChips');
    if (old) { landChipsBox = old; return old; }
    if (landChipsBox) return landChipsBox;
    var defs = [];
    var u = document.getElementById('btn-undo');
    if (u) defs.push({ id: 'lc-undo', ico: 'undo', label: '되돌리기', target: u });
    var n = document.getElementById('btn-new') || document.getElementById('ms-face');
    if (n) defs.push({ id: 'lc-new', ico: 'refresh', label: '새 게임', target: n });
    if (!defs.length) return null;
    var box = document.createElement('div');
    box.id = 'landChips';
    box.className = 'land-chips';
    box.setAttribute('aria-label', '가로 화면 빠른 조작');
    defs.forEach(function (d) {
      var b = document.createElement('button');
      b.type = 'button'; b.id = d.id; b.className = 'land-chip';
      b.setAttribute('aria-label', d.label); b.title = d.label;
      b.innerHTML = '<span class="lc-ico" aria-hidden="true">' + icon(d.ico, 13) + '</span><span class="lc-txt">' + d.label + '</span>';
      b.addEventListener('click', function () { d.target.click(); });
      box.appendChild(b);
      try {
        new MutationObserver(function () { b.disabled = !!d.target.disabled; }).observe(d.target, { attributes: true, attributeFilter: ['disabled'] });
      } catch (e) { /* noop */ }
      b.disabled = !!d.target.disabled;
    });
    landChipsBox = box;
    document.body.appendChild(box);
    return box;
  }
  function buildLandscapeChips() { ensureLandscapeChips(); }
  // 20261223i · 카드 게임(프리셀·클론다이크·스파이더)은 가로 몰입 뷰에서 미니 칩을 사이드 패널의 남는 구석으로 옮겨 붙입니다.
  //  host 를 주지 않으면 body(숨김 상태)로 돌려놓습니다. 같은 요소를 옮겨 붙이므로 클릭 핸들러·disabled 동기화는 그대로 살아 있습니다.
  function mountLandscapeChips(host) {
    var box = ensureLandscapeChips();
    if (!box) return null;
    var target = host || document.body;
    if (box.parentNode !== target) target.appendChild(box);
    box.classList.toggle('in-panel', target !== document.body);
    return box;
  }

  // ---- 오터치 방지: 진행 중인 판(3회 이상)에서 새 게임·오늘의 도전으로 넘어갈 때 1회 확인 ----
  //  · 각 게임은 init에서 MD.setRestartGuard(function () { return 진행 횟수; }) 를 등록한다.
  var restartGuardFn = null;
  var guardBypass = false;
  var restartDlg = null;
  function setRestartGuard(fn) { restartGuardFn = fn; }
  function ensureRestartDlg() {
    if (restartDlg) return restartDlg;
    var el = document.createElement('div');
    el.id = 'restartConfirm';
    el.className = 'confirm-dialog';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'restartConfirmTitle');
    el.innerHTML =
      '<div class="confirm-card">' +
        '<div class="confirm-ico" aria-hidden="true">' + icon('warn', 26) + '</div>' +
        '<h3 id="restartConfirmTitle"></h3>' +
        '<p id="restartConfirmText"></p>' +
        '<div class="confirm-actions">' +
          '<button type="button" class="btn primary" id="restartConfirmNo">계속하기</button>' +
          '<button type="button" class="btn danger" id="restartConfirmYes">새로 시작</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(el);
    el.addEventListener('click', function (e) { if (e.target === el) closeRestartDlg(); });
    el.querySelector('#restartConfirmNo').addEventListener('click', function () { closeRestartDlg(); });
    el.querySelector('#restartConfirmYes').addEventListener('click', function () {
      var t = restartDlg && restartDlg._target;
      closeRestartDlg();
      if (t) { guardBypass = true; try { t.click(); } finally { guardBypass = false; } }
    });
    restartDlg = el;
    return el;
  }
  function closeRestartDlg() { if (restartDlg) { restartDlg.hidden = true; restartDlg._target = null; } }
  function showRestartDlg(target, moves) {
    var el = ensureRestartDlg();
    var isDaily = target.id === 'btn-daily';
    var title = el.querySelector('#restartConfirmTitle');
    var text = el.querySelector('#restartConfirmText');
    if (title) title.textContent = isDaily ? '오늘의 도전을 새로 시작할까요?' : '새 게임을 시작할까요?';
    if (text) text.textContent = '지금 진행 중인 판(' + moves + '회 진행)이 사라져요. 계속하려면 ‘계속하기’를 눌러 주세요.';
    el._target = target;
    el.hidden = false;
    var no = el.querySelector('#restartConfirmNo');
    if (no) { try { no.focus(); } catch (e2) { /* noop */ } }
  }
  try {
    document.addEventListener('click', function (e) {
      if (guardBypass || !restartGuardFn) return;
      var t = e.target && e.target.closest ? e.target.closest('#btn-new, #btn-daily, #ms-face') : null;
      if (!t) return;
      var moves = 0;
      try { moves = restartGuardFn(t) || 0; } catch (err) { moves = 0; }
      if (moves < 3) return;
      e.preventDefault();
      e.stopPropagation();
      e.stopImmediatePropagation();
      showRestartDlg(t, moves);
    }, true);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && restartDlg && !restartDlg.hidden) { e.preventDefault(); closeRestartDlg(); }
    }, true);
  } catch (eGuard) { /* noop */ }

  // ---- 카드 보드 고정 높이 · 열 간격 자동 축소 ----
  //  · 전체 판(#board) 높이를 화면에 맞춘 고정값으로 잡아, 카드가 쌓여도 판이 아래로 커지지 않습니다.
  //  · 각 열은 고정된 판의 타블로 경계에 닿으면 그 열의 카드 겹침 간격만 좁혀 마지막 카드까지 판 안에 넣습니다.
  function cardFanFloor(cw) { return Math.max(3, Math.round(cw * 8 / 100)); }
  var cardBoardCache = { h: 0, w: 0, vh: 0, thumb: null, land: null };
  function cardBoardHeight(board) {
    var vh = window.innerHeight || 800;
    var w = window.innerWidth || 1024;
    var mobile = w <= 720;
    var thumb = thumbbarOn();
    var land = landscapeCompactOn();
    var expanded = false;
    try { expanded = !!document.querySelector('.game-toolbar.expanded'); } catch (e) { /* noop */ }
    var rect = board.getBoundingClientRect();
    // 가로 몰입 뷰에서는 판이 뷰포트 전체(고정 .board-wrap)를 채우므로 상단 오프셋이 없습니다.
    var docTop = land ? 0 : (rect.top + (window.scrollY || window.pageYOffset || 0));
    // 툴바를 펼쳐 게임판이 잠시 내려가더라도 판 높이는 변하지 않습니다.
    // 20261226b(2) · 펼침으로 docTop 이 바뀐 것을 캐시 무효화로 오인하지 않도록 무효화 검사보다 먼저 돌려줍니다.
    if (expanded && cardBoardCache.h) return cardBoardCache.h;
    // 20261226b · 큰 보드 모드로 게임판이 위로 올라가면(docTop 변화) 캐시를 갱신해 남는 판 높이를 다시 계산합니다.
    if (cardBoardCache.w !== w || cardBoardCache.vh !== vh || cardBoardCache.thumb !== thumb || cardBoardCache.land !== land
        || Math.abs((cardBoardCache.top || 0) - docTop) > 1 || cardBoardCache.big !== bigBoardOn()) {
      cardBoardCache.w = w; cardBoardCache.vh = vh; cardBoardCache.thumb = thumb; cardBoardCache.land = land; cardBoardCache.top = docTop; cardBoardCache.big = bigBoardOn(); cardBoardCache.h = 0;
    }
    // 모바일 가로 몰입 뷰에서는 주변 UI가 숨겨져 있으니 여백 없이 화면을 꽉 채웁니다.
    // 모바일은 하단 엄지 조작 바(켜져 있을 때)에 가리지 않도록 그 높이만큼 덜어 냅니다.
    // 20261226b · 큰 보드 모드에서는 아래 여백을 줄여 판 높이를 조금 더 확보합니다.
    var reserve = land ? 0 : (mobile ? (thumb ? 96 : 20) : (bigBoardOn() ? 16 : 36));
    var h = Math.round(vh - docTop - reserve);
    h = Math.max(240, Math.min(1400, h));
    if (!expanded) cardBoardCache.h = h;
    return h;
  }

  // ---- 텍스트 복사 도우미 ----
  function fallbackCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.focus(); ta.select();
      var ok = document.execCommand('copy'); document.body.removeChild(ta);
      return !!ok;
    } catch (e) { return false; }
  }
  function copyText(text) {
    return new Promise(function (resolve) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { resolve(true); }).catch(function () { resolve(fallbackCopy(text)); });
      } else resolve(fallbackCopy(text));
    });
  }

  // ---- 공통 모달 ----
  function closeModal(el) {
    if (!el) return;
    el.hidden = true;
    document.body.classList.remove('md-modal-open');
  }
  function openModal(el) {
    if (!el) return;
    el.hidden = false;
    document.body.classList.add('md-modal-open');
  }
  function wireModal(el, closeIds) {
    el.addEventListener('click', function (e) { if (e.target === el) closeModal(el); });
    (closeIds || []).forEach(function (id) {
      var b = el.querySelector('#' + id);
      if (b) b.addEventListener('click', function () { closeModal(el); });
    });
  }
  try {
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      ['backupModal', 'dailyCalModal', 'badgeModal', 'challengeModal'].forEach(function (id) {
        var el = document.getElementById(id);
        if (el && !el.hidden) closeModal(el);
      });
    });
  } catch (eEsc) { /* noop */ }

  // ---- 로그인 없는 기록 백업 코드 ----
  //  · md:stats(승수·연승·최고 기록·오늘의 도전 완료)와 게임 설정을 짧은 코드로 내보내고,
  //    다른 기기에서 붙여넣어 '합치기' 또는 '덮어쓰기'로 복원합니다. 서버 전송·로그인 없음.
  //  · 형식: MD1.<base64url(JSON)>.<FNV-1a 체크섬(base36)>
  var BACKUP_SETTING_KEYS = ['bigfont', 'table-theme', 'cardback', 'fourcolor', 'thumbbar', 'sound', 'autofound', 'autocomplete', 'onepoint', 'ambient', 'memory:diff', 'kakuro:diff'];
  var backupPending = null;
  function readRawSetting(k) { try { return window.localStorage.getItem('md:' + k); } catch (e) { return null; } }
  function writeRawSetting(k, v) { try { if (v == null) window.localStorage.removeItem('md:' + k); else window.localStorage.setItem('md:' + k, v); } catch (e) { /* noop */ } }
  function fnv1a(str) {
    var h = 2166136261 >>> 0;
    for (var i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
    return h >>> 0;
  }
  function b64urlEncode(str) {
    return btoa(unescape(encodeURIComponent(str))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function b64urlDecode(s) {
    s = s.replace(/-/g, '+').replace(/_/g, '/');
    while (s.length % 4) s += '=';
    return decodeURIComponent(escape(atob(s)));
  }
  function backupChecksum(payload) { return fnv1a(payload).toString(36); }
  function numOr0(v) { return (typeof v === 'number' && isFinite(v) && v >= 0) ? v : 0; }
  function timeOrNull(v) { return (typeof v === 'number' && isFinite(v) && v >= 0) ? v : null; }
  // 백업으로 받은(또는 현재) 기록을 안전한 형태로 정리한다. 알 수 없는 키는 버린다.
  function sanitizeStats(src) {
    if (!src || typeof src !== 'object' || Array.isArray(src)) return null;
    var s = blankStats();
    GAME_IDS.forEach(function (g) {
      var sg = (src[g] && typeof src[g] === 'object') ? src[g] : {};
      var dg = s[g];
      dg.wins = numOr0(sg.wins);
      if ('losses' in dg) dg.losses = numOr0(sg.losses);
      if ('streak' in dg) dg.streak = numOr0(sg.streak);
      if ('bestStreak' in dg) dg.bestStreak = numOr0(sg.bestStreak);
      if ('lastWinDate' in dg) dg.lastWinDate = (typeof sg.lastWinDate === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(sg.lastWinDate)) ? sg.lastWinDate : '';
      if (dg.bestTime && typeof dg.bestTime === 'object') {
        if (sg.bestTime && typeof sg.bestTime === 'object') {
          for (var bk in sg.bestTime) {
            var bv = timeOrNull(sg.bestTime[bk]);
            if (bv != null && /^[a-z0-9_-]{1,16}$/i.test(bk)) dg.bestTime[bk] = bv;
          }
        }
      } else {
        dg.bestTime = timeOrNull(sg.bestTime);
      }
    });
    function readModeMap(mm) {
      var out = {};
      if (!mm || typeof mm !== 'object') return out;
      for (var g2 in mm) {
        if (GAME_IDS.indexOf(g2) === -1) continue;
        if (!mm[g2] || typeof mm[g2] !== 'object') continue;
        out[g2] = {};
        for (var mk in mm[g2]) {
          var e = mm[g2][mk];
          if (!e || typeof e !== 'object' || !/^[a-z0-9_-]{1,16}$/i.test(mk)) continue;
          out[g2][mk] = { wins: numOr0(e.wins), losses: numOr0(e.losses), bestTime: timeOrNull(e.bestTime) };
        }
        if (!Object.keys(out[g2]).length) delete out[g2];
      }
      return out;
    }
    // byDay는 byDay[날짜][게임][모드] 로 한 겹 더 깊습니다.
    function readByDayMap(mm) {
      var out = {};
      if (!mm || typeof mm !== 'object') return out;
      for (var dk in mm) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(dk)) continue;
        var dg = mm[dk];
        if (!dg || typeof dg !== 'object') continue;
        out[dk] = {};
        for (var g2 in dg) {
          if (GAME_IDS.indexOf(g2) === -1 || !dg[g2] || typeof dg[g2] !== 'object') continue;
          out[dk][g2] = {};
          for (var mk in dg[g2]) {
            var e = dg[g2][mk];
            if (!e || typeof e !== 'object' || !/^[a-z0-9_-]{1,16}$/i.test(mk)) continue;
            out[dk][g2][mk] = { wins: numOr0(e.wins), losses: numOr0(e.losses), bestTime: timeOrNull(e.bestTime) };
          }
          if (!Object.keys(out[dk][g2]).length) delete out[dk][g2];
        }
        if (!Object.keys(out[dk]).length) delete out[dk];
      }
      return out;
    }
    s.byMode = readModeMap(src.byMode);
    var byDay = readByDayMap(src.byDay);
    var dkeys = Object.keys(byDay).sort();
    while (dkeys.length > DAY_KEEP) delete byDay[dkeys.shift()];
    s.byDay = byDay;
    var daily = {};
    if (src.daily && typeof src.daily === 'object') {
      for (var dk in src.daily) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(dk)) continue;
        var dd = src.daily[dk];
        if (!dd || typeof dd !== 'object') continue;
        daily[dk] = {};
        for (var gk in dd) if (GAME_IDS.indexOf(gk) !== -1 && dd[gk] === 'win') daily[dk][gk] = 'win';
        if (!Object.keys(daily[dk]).length) delete daily[dk];
      }
    }
    s.daily = daily;
    try { migrateModes(s); } catch (eMig) { /* noop */ }
    return s;
  }
  // ---- 🖼️ 노노그램 완성 그림 도감 저장소 (20261225h) ----
  //  · md:nonogram:gallery = { 'easy:0': { at:'YYYY-MM-DD', time:초, moves } … } 도안 키는 난이도:도안번호
  var GALLERY_KEY = 'nonogram:gallery';
  var GALLERY_TOTAL = 106; // 20261226d · 보통 10×10 90종(무늬 14~90 추가) 포함 총 106종
  function getGalleryMap() {
    var m = get(GALLERY_KEY, null);
    return (m && typeof m === 'object' && !Array.isArray(m)) ? m : {};
  }
  function galleryCount() { return Object.keys(getGalleryMap()).length; }
  function sanitizeGallery(src) {
    var out = {};
    if (!src || typeof src !== 'object' || Array.isArray(src)) return out;
    Object.keys(src).forEach(function (k) {
      if (!/^(easy|medium|hard):\d{1,2}$/.test(k)) return;
      var e = src[k];
      if (!e || typeof e !== 'object') return;
      out[k] = {
        at: (typeof e.at === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(e.at)) ? e.at : '',
        time: timeOrNull(e.time),
        moves: (typeof e.moves === 'number' && isFinite(e.moves) && e.moves >= 0) ? Math.round(e.moves) : null
      };
    });
    return out;
  }
  function mergeGallery(a, b) {
    var out = sanitizeGallery(a), inc = sanitizeGallery(b);
    for (var k in inc) {
      if (!out[k]) { out[k] = inc[k]; continue; }
      if (!out[k].at || (inc[k].at && inc[k].at < out[k].at)) out[k].at = inc[k].at || out[k].at;
      if (inc[k].time != null && (out[k].time == null || inc[k].time < out[k].time)) out[k].time = inc[k].time;
      if (inc[k].moves != null && (out[k].moves == null || inc[k].moves < out[k].moves)) out[k].moves = inc[k].moves;
    }
    return out;
  }
  // 도안 하나 완성 → 도감에 등록(처음 달성일은 유지하고 최고 기록만 갱신)
  function recordGalleryEntry(key, entry) {
    if (typeof TUT !== 'undefined' && TUT.active) return null;
    key = String(key == null ? '' : key);
    if (!/^(easy|medium|hard):\d{1,2}$/.test(key)) return null;
    entry = entry || {};
    var m = getGalleryMap();
    var prev = m[key] || null;
    var at = (typeof entry.at === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(entry.at)) ? entry.at : dateKey();
    var t = timeOrNull(entry.time);
    var mv = (typeof entry.moves === 'number' && isFinite(entry.moves) && entry.moves >= 0) ? Math.round(entry.moves) : null;
    m[key] = {
      at: (prev && prev.at && prev.at <= at) ? prev.at : at,
      time: (t != null && (prev == null || prev.time == null || t < prev.time)) ? t : (prev ? timeOrNull(prev.time) : null),
      moves: (mv != null && (prev == null || prev.moves == null || mv < prev.moves)) ? mv : (prev && typeof prev.moves === 'number' ? prev.moves : null)
    };
    set(GALLERY_KEY, m);
    try { window.dispatchEvent(new CustomEvent('md:gallery-changed', { detail: { key: key, entry: m[key] } })); } catch (e) { /* noop */ }
    return m[key];
  }
  function collectBackup() {
    var cfg = {};
    BACKUP_SETTING_KEYS.forEach(function (k) {
      var v = readRawSetting(k);
      if (v != null) cfg[k] = v;
    });
    var u = getUnlocked();
    return {
      v: 1, t: dateKey(), s: sanitizeStats(getStats()), c: cfg, k: sanitizeStreak(getStreakData()), b: sanitizeBadges(getBadgeMap()),
      // 20261225h · 두뇌 점수·티어 · 해금 테마/카드 뒷면 · 노노그램 그림 도감
      x: getBrain().xp, u: { themes: u.themes.slice(), backs: u.backs.slice() }, g: sanitizeGallery(getGalleryMap())
    };
  }
  function sanitizeBackupSnapshot(raw) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
    if (raw.v !== 1 || !raw.s || typeof raw.s !== 'object') return null;
    var stats = sanitizeStats(raw.s);
    if (!stats) return null;
    var cfg = {};
    if (raw.c && typeof raw.c === 'object') {
      BACKUP_SETTING_KEYS.forEach(function (k) {
        if (Object.prototype.hasOwnProperty.call(raw.c, k) && typeof raw.c[k] === 'string') cfg[k] = raw.c[k];
      });
    }
    return {
      v: 1, t: raw.t, s: stats, c: cfg, k: sanitizeStreak(raw.k), b: sanitizeBadges(raw.b),
      x: numOr0(raw.x), u: sanitizeUnlocks(raw.u), g: sanitizeGallery(raw.g)
    };
  }
  function buildBackupCode() {
    var payload = b64urlEncode(JSON.stringify(collectBackup()));
    return 'MD1.' + payload + '.' + backupChecksum(payload);
  }
  function parseBackupCode(code) {
    var raw = String(code == null ? '' : code).replace(/\s+/g, '');
    if (!raw) return { ok: false, error: '복원할 백업 코드를 붙여넣어 주세요.' };
    var m = /^MD1\.([A-Za-z0-9_-]+)\.([0-9a-z]{4,8})$/.exec(raw);
    if (!m) return { ok: false, error: '백업 코드 형식이 올바르지 않아요. ‘MD1.’로 시작하는 코드를 그대로 붙여넣어 주세요.' };
    if (backupChecksum(m[1]) !== m[2]) return { ok: false, error: '코드가 손상되었거나 일부가 빠졌어요. 체크섬이 맞지 않습니다. 코드를 다시 복사해 주세요.' };
    var snap = null;
    try { snap = JSON.parse(b64urlDecode(m[1])); } catch (e) { return { ok: false, error: '코드를 해독할 수 없어요. 코드를 다시 복사해 주세요.' }; }
    if (!snap || snap.v !== 1 || !snap.s || typeof snap.s !== 'object') return { ok: false, error: '이 버전에서는 읽을 수 없는 백업 코드예요.' };
    var clean = sanitizeBackupSnapshot(snap);
    if (!clean) return { ok: false, error: '백업 안에 기록이 없어요.' };
    return { ok: true, snap: clean };
  }
  // ---- 💾 백업 파일(.json) 저장·불러오기 (20261225h) ----
  //  · { app:'hey-my-brain', kind:'backup', v:1, exportedAt, data: collectBackup() } 형태의 JSON 파일
  function backupFileName() { return 'hey-my-brain-backup-' + dateKey().replace(/-/g, '') + '.json'; }
  function buildBackupFileJson() {
    return JSON.stringify({ app: 'hey-my-brain', kind: 'backup', v: 1, exportedAt: new Date().toISOString(), data: collectBackup() }, null, 2);
  }
  function downloadBackupFile() {
    try {
      var blob = new Blob([buildBackupFileJson()], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url; a.download = backupFileName(); a.style.display = 'none';
      document.body.appendChild(a); a.click();
      setTimeout(function () { try { URL.revokeObjectURL(url); } catch (e) { /* noop */ } if (a.parentNode) a.parentNode.removeChild(a); }, 900);
      return { ok: true, name: backupFileName() };
    } catch (e) { return { ok: false, error: '백업 파일을 저장하지 못했어요. 백업 코드를 복사해 주세요.' }; }
  }
  function parseBackupFileText(txt) {
    var raw = String(txt == null ? '' : txt).replace(/^\uFEFF/, '');
    if (!raw.trim()) return { ok: false, error: '백업 파일이 비어 있어요.' };
    var obj = null;
    try { obj = JSON.parse(raw); } catch (e) { return { ok: false, error: '백업 파일을 읽을 수 없어요 — 사이트에서 저장한 JSON 백업 파일(.json)인지 확인해 주세요.' }; }
    if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return { ok: false, error: '백업 파일 형식이 올바르지 않아요.' };
    var data = (obj.data && typeof obj.data === 'object') ? obj.data : obj;
    var clean = sanitizeBackupSnapshot(data);
    if (!clean) return { ok: false, error: '이 백업 파일에는 복원할 기록이 없어요. 이 사이트에서 저장한 백업 파일(.json)인지 확인해 주세요.' };
    return { ok: true, snap: clean, exportedAt: (typeof obj.exportedAt === 'string' ? obj.exportedAt : '') };
  }
  function summarizeBackupExtras(snap) {
    var bi = brainInfo(numOr0(snap && snap.x));
    var u = sanitizeUnlocks(snap && snap.u);
    var g = sanitizeGallery(snap && snap.g);
    return '두뇌 점수 ' + commaNum(bi.xp) + '점(' + bi.name + ') · 해금 테마 ' + u.themes.length + '/' + TABLE_THEMES.length + ' · 카드 뒷면 ' + u.backs.length + '/' + CARD_BACKS.length + ' · 그림 도감 ' + Object.keys(g).length + '/' + GALLERY_TOTAL;
  }
  function mergeStats(a, b) {
    var out = sanitizeStats(a) || blankStats();
    var inc = sanitizeStats(b) || blankStats();
    GAME_IDS.forEach(function (g) {
      var o = out[g], i = inc[g];
      o.wins = Math.max(o.wins || 0, i.wins || 0);
      if ('losses' in o) o.losses = Math.max(o.losses || 0, i.losses || 0);
      if ('streak' in o) o.streak = Math.max(o.streak || 0, i.streak || 0);
      if ('bestStreak' in o) o.bestStreak = Math.max(o.bestStreak || 0, i.bestStreak || 0);
      if ('lastWinDate' in o) o.lastWinDate = (o.lastWinDate || '') >= (i.lastWinDate || '') ? (o.lastWinDate || '') : (i.lastWinDate || '');
      if (o.bestTime && typeof o.bestTime === 'object') {
        for (var bk in i.bestTime) {
          var v = i.bestTime[bk];
          if (v != null && (o.bestTime[bk] == null || v < o.bestTime[bk])) o.bestTime[bk] = v;
        }
      } else if (i.bestTime != null && (o.bestTime == null || i.bestTime < o.bestTime)) {
        o.bestTime = i.bestTime;
      }
    });
    function mergeMap(am, bm) {
      for (var g in bm) {
        if (!am[g]) am[g] = {};
        for (var mk in bm[g]) {
          var e = am[g][mk] || (am[g][mk] = blankModeEntry());
          var f = bm[g][mk];
          e.wins = Math.max(e.wins || 0, f.wins || 0);
          e.losses = Math.max(e.losses || 0, f.losses || 0);
          if (f.bestTime != null && (e.bestTime == null || f.bestTime < e.bestTime)) e.bestTime = f.bestTime;
        }
      }
      return am;
    }
    out.byMode = mergeMap(out.byMode, inc.byMode);
    for (var dk in inc.byDay) {
      if (!out.byDay[dk]) out.byDay[dk] = {};
      for (var g3 in inc.byDay[dk]) {
        if (!out.byDay[dk][g3]) out.byDay[dk][g3] = {};
        for (var mk2 in inc.byDay[dk][g3]) {
          var e2 = out.byDay[dk][g3][mk2] || (out.byDay[dk][g3][mk2] = blankModeEntry());
          var f2 = inc.byDay[dk][g3][mk2];
          e2.wins = Math.max(e2.wins || 0, f2.wins || 0);
          e2.losses = Math.max(e2.losses || 0, f2.losses || 0);
          if (f2.bestTime != null && (e2.bestTime == null || f2.bestTime < e2.bestTime)) e2.bestTime = f2.bestTime;
        }
      }
    }
    pruneByDay(out);
    for (var dk in inc.daily) {
      if (!out.daily[dk]) out.daily[dk] = {};
      for (var g2 in inc.daily[dk]) out.daily[dk][g2] = 'win';
    }
    return out;
  }
  function summarizeStats(s) {
    var totalWins = 0, games = [];
    GAME_IDS.forEach(function (g) {
      var w = s[g] ? (s[g].wins || 0) : 0;
      totalWins += w;
      if (w > 0) games.push(GAME_NAMES[g] + ' ' + w + '승');
    });
    var dailyDays = 0;
    if (s.daily) {
      for (var dk in s.daily) if (s.daily[dk] && Object.keys(s.daily[dk]).length) dailyDays++;
    }
    return { totalWins: totalWins, dailyDays: dailyDays, games: games };
  }
  function ensureBackupModal() {
    var el = document.getElementById('backupModal');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'backupModal';
    el.className = 'md-modal';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'backupTitle');
    el.innerHTML =
      '<div class="md-modal-card backup-card">' +
        '<button type="button" class="md-modal-close" id="backupClose" aria-label="닫기">' + icon('close', 14) + '</button>' +
        '<h3 id="backupTitle">' + icon('save', 18) + ' 기록 백업·복원</h3>' +
        '<p class="md-modal-desc">기록은 지금처럼 이 브라우저에만 저장됩니다. 백업 코드와 백업 파일(.json)은 서버로 전송되지 않으며, 다른 기기·브라우저에 붙여넣어 옮길 수 있어요. 두뇌 점수·티어, 해금한 테마, 노노그램 그림 도감, 배지·전적이 모두 담깁니다.</p>' +
        '<div class="backup-sec">' +
          '<label class="backup-label" for="backupOut">① 내 기록을 백업 코드로 내보내기</label>' +
          '<textarea id="backupOut" class="backup-text" readonly rows="3" aria-label="내 백업 코드"></textarea>' +
          '<button type="button" class="btn primary small" id="backupCopy">' + icon('copy', 14) + ' 백업 코드 복사</button>' +
        '</div>' +
        '<div class="backup-sec">' +
          '<label class="backup-label" for="backupIn">② 다른 기기의 백업 코드로 복원하기</label>' +
          '<textarea id="backupIn" class="backup-text" rows="3" placeholder="다른 기기에서 복사한 MD1.… 코드를 붙여넣으세요" aria-label="복원할 백업 코드"></textarea>' +
          '<button type="button" class="btn small" id="backupCheck">' + icon('search', 14) + ' 코드 확인</button>' +
          '<div id="backupPreview" class="backup-preview" role="status" hidden></div>' +
          '<div class="backup-restore-actions" id="backupRestoreActions" hidden>' +
            '<button type="button" class="btn primary small" id="backupMerge">현재 기록과 합치기</button>' +
            '<button type="button" class="btn danger small" id="backupOverwrite">덮어쓰기</button>' +
          '</div>' +
        '</div>' +
        '<div class="backup-sec">' +
          '<span class="backup-label">③ 백업 파일(.json)로 저장 · 불러오기</span>' +
          '<div class="backup-file-actions">' +
            '<button type="button" class="btn primary small" id="backupFileSave">' + icon('download', 14) + ' 백업 파일로 저장 (.json)</button>' +
            '<button type="button" class="btn small" id="backupFileLoad">' + icon('upload', 14) + ' 백업 파일 불러오기</button>' +
            '<input type="file" id="backupFileInput" class="sr-only" accept=".json,application/json" aria-label="백업 파일 선택">' +
          '</div>' +
          '<div id="backupFileNote" class="backup-note">저장한 .json 파일을 ‘백업 파일 불러오기’로 올리면 이 기기로 되돌리거나 다른 기기로 옮길 수 있어요.</div>' +
        '</div>' +
      '</div>';
    document.body.appendChild(el);
    wireModal(el, ['backupClose']);
    var out = el.querySelector('#backupOut');
    out.value = buildBackupCode();
    el.querySelector('#backupCopy').addEventListener('click', function () {
      copyText(out.value).then(function (ok) {
        toast(ok ? '📋 백업 코드를 복사했습니다 — 다른 기기의 ‘백업 코드로 복원하기’에 붙여넣어 주세요.' : '복사하지 못했어요. 코드를 길게 눌러 직접 복사해 주세요.');
      });
    });
    var inp = el.querySelector('#backupIn');
    var prev = el.querySelector('#backupPreview');
    var acts = el.querySelector('#backupRestoreActions');
    var note = el.querySelector('#backupFileNote');
    var fInput = el.querySelector('#backupFileInput');
    function resetPreview() { backupPending = null; prev.hidden = true; prev.textContent = ''; prev.classList.remove('error', 'ok'); acts.hidden = true; }
    inp.addEventListener('input', resetPreview);
    function paintError(msg) {
      backupPending = null; prev.hidden = false; prev.classList.remove('ok'); prev.classList.add('error');
      prev.textContent = '⚠️ ' + msg; acts.hidden = true;
    }
    function paintPreview(r, prefix) {
      backupPending = r.snap;
      var sum = summarizeStats(r.snap.s);
      var cur = summarizeStats(getStats());
      var lines = [];
      lines.push((prefix || '백업 코드 확인 완료') + ' — 총 ' + sum.totalWins + '승' + (sum.games.length ? ' (' + sum.games.join(' · ') + ')' : '') + ' · 오늘의 도전 완료 ' + sum.dailyDays + '일 · 연속 ' + streakCountFrom(r.snap.k, dateKey()) + '일 · 배지 ' + earnedIn(r.snap.b) + '종 · 설정 ' + Object.keys(r.snap.c).length + '개');
      lines.push(summarizeBackupExtras(r.snap));
      lines.push('이 기기 현재 기록: 총 ' + cur.totalWins + '승 · 오늘의 도전 완료 ' + cur.dailyDays + '일. ‘합치기’는 겹치는 기록에서 더 많은 승수·더 빠른 최고 기록·더 많은 도전 완료 날짜·더 높은 두뇌 점수를 남깁니다.');
      prev.hidden = false; prev.classList.remove('error'); prev.classList.add('ok');
      prev.textContent = lines.join('\n');
      acts.hidden = false;
    }
    el.querySelector('#backupCheck').addEventListener('click', function () {
      var r = parseBackupCode(inp.value);
      if (!r.ok) { paintError(r.error); return; }
      paintPreview(r, '백업 코드 확인 완료');
    });
    // 💾 백업 파일(.json)로 저장
    el.querySelector('#backupFileSave').addEventListener('click', function () {
      var res = downloadBackupFile();
      if (res.ok) {
        note.textContent = '💾 ' + res.name + ' 파일을 저장했습니다 — 다른 기기에서는 ‘백업 파일 불러오기’로 올려 주세요.';
        toast('💾 백업 파일을 저장했습니다 — ' + res.name);
      } else { note.textContent = res.error; toast(res.error); }
    });
    // 📂 백업 파일 불러오기
    el.querySelector('#backupFileLoad').addEventListener('click', function () { try { fInput.value = ''; fInput.click(); } catch (e) { /* noop */ } });
    fInput.addEventListener('change', function () {
      var file = fInput.files && fInput.files[0];
      if (!file) return;
      var name = file.name || 'backup.json';
      function handle(txt) {
        var r = parseBackupFileText(txt);
        if (!r.ok) { note.textContent = name + ' — ' + r.error; paintError(r.error); return; }
        note.textContent = '📂 ' + name + ' 파일을 불러왔습니다 — 아래에서 ‘합치기’ 또는 ‘덮어쓰기’를 골라 주세요.';
        paintPreview(r, '백업 파일 확인 완료 (' + name + ')');
      }
      try {
        if (file.text) { file.text().then(handle).catch(function () { paintError('백업 파일을 읽지 못했어요.'); }); }
        else { var fr = new FileReader(); fr.onload = function () { handle(String(fr.result || '')); }; fr.onerror = function () { paintError('백업 파일을 읽지 못했어요.'); }; fr.readAsText(file); }
      } catch (eRd) { paintError('백업 파일을 읽지 못했어요.'); }
    });
    function applyRestore(mode) {
      if (!backupPending) return;
      var snap = backupPending;
      var next = mode === 'merge' ? mergeStats(getStats(), snap.s) : sanitizeStats(snap.s);
      if (!next) return;
      saveStats(next);
      // 연속 달성(스트릭) · 배지도 함께 복원
      var nextStreak = mode === 'merge' ? mergeStreak(getStreakData(), snap.k) : sanitizeStreak(snap.k);
      var nextBadges = mode === 'merge' ? mergeBadges(getBadgeMap(), snap.b) : sanitizeBadges(snap.b);
      set(STREAK_KEY, nextStreak);
      set(BADGES_KEY, nextBadges);
      // 20261225h · 두뇌 점수 · 해금 테마/카드 뒷면 · 노노그램 그림 도감도 함께 복원
      var curXp = getBrain().xp, snapXp = numOr0(snap.x);
      set(BRAIN_KEY, { xp: mode === 'merge' ? Math.max(curXp, snapXp) : snapXp, updated: Date.now() });
      var curU = getUnlocked(), snapU = sanitizeUnlocks(snap.u);
      var nextU = { themes: [], backs: [] };
      if (mode === 'merge') {
        curU.themes.forEach(function (t) { nextU.themes.push(t); });
        curU.backs.forEach(function (b) { nextU.backs.push(b); });
      }
      snapU.themes.forEach(function (t) { if (nextU.themes.indexOf(t) === -1) nextU.themes.push(t); });
      snapU.backs.forEach(function (b) { if (nextU.backs.indexOf(b) === -1) nextU.backs.push(b); });
      set(UNLOCK_KEY, sanitizeUnlocks(nextU));
      set(GALLERY_KEY, mode === 'merge' ? mergeGallery(getGalleryMap(), snap.g) : sanitizeGallery(snap.g));
      try { window.dispatchEvent(new CustomEvent('md:streak-changed')); } catch (eSt) { /* noop */ }
      try { window.dispatchEvent(new CustomEvent('md:badges-changed')); } catch (eBg) { /* noop */ }
      try { window.dispatchEvent(new CustomEvent('md:brain-changed')); } catch (eBr) { /* noop */ }
      try { window.dispatchEvent(new CustomEvent('md:unlocks-changed')); } catch (eUn) { /* noop */ }
      try { window.dispatchEvent(new CustomEvent('md:gallery-changed')); } catch (eGa) { /* noop */ }
      BACKUP_SETTING_KEYS.forEach(function (k) {
        if (Object.prototype.hasOwnProperty.call(snap.c, k)) writeRawSetting(k, snap.c[k]);
      });
      try {
        applyBigFont();
        document.documentElement.dataset.tableTheme = tableTheme();
        applyCardBack();
        applyFourColor();
        applyThumbBar();
        ambientMode = ambientModeNameFromStore();
        if (ambientMode === 'off') stopAmbient();
        syncSettingsUI();
        var sb = document.getElementById('btn-sound');
        if (sb) { var on = soundEnabled(); sb.setAttribute('aria-pressed', on ? 'true' : 'false'); sb.innerHTML = icon(on ? 'soundOn' : 'soundOff', 16); sb.classList.toggle('muted', !on); }
      } catch (eApply) { /* noop */ }
      notifyStatsChanged();
      resetPreview();
      out.value = buildBackupCode();
      toast(mode === 'merge' ? '✅ 기록을 합쳐 복원했습니다.' : '✅ 기록을 덮어쓰기로 복원했습니다.');
      try { window.dispatchEvent(new CustomEvent('md:stats-restored')); } catch (eEv) { /* noop */ }
    }
    el.querySelector('#backupMerge').addEventListener('click', function () { applyRestore('merge'); });
    el.querySelector('#backupOverwrite').addEventListener('click', function () { applyRestore('overwrite'); });
    return el;
  }
  function ambientModeNameFromStore() {
    var v = get('ambient', 'off');
    return AMBIENT_MODES.indexOf(v) !== -1 ? v : 'off';
  }
  function earnedIn(map) {
    var m = map || {}, n = 0;
    BADGES.forEach(function (b) { if (m[b.id]) n++; });
    return n;
  }
  function openBackupModal() {
    var el = ensureBackupModal();
    var out = el.querySelector('#backupOut');
    if (out) out.value = buildBackupCode();
    var inp = el.querySelector('#backupIn');
    var prev = el.querySelector('#backupPreview');
    var acts = el.querySelector('#backupRestoreActions');
    var note = el.querySelector('#backupFileNote');
    var fInput = el.querySelector('#backupFileInput');
    if (inp) inp.value = '';
    if (fInput) fInput.value = '';
    if (prev) { prev.hidden = true; prev.textContent = ''; prev.classList.remove('error', 'ok'); }
    if (acts) acts.hidden = true;
    if (note) note.textContent = '저장한 .json 파일을 ‘백업 파일 불러오기’로 올리면 이 기기로 되돌리거나 다른 기기로 옮길 수 있어요.';
    backupPending = null;
    openModal(el);
    var copyBtn = el.querySelector('#backupCopy');
    if (copyBtn) { try { copyBtn.focus(); } catch (e) { /* noop */ } }
  }

  // ---- 오늘의 도전 결과 공유 · 지난 도전 달력 ----
  var DAILY_GAMES = [
    { id: 'freecell', name: '프리셀', file: 'freecell.html' },
    { id: 'klondike', name: '클론다이크', file: 'klondike.html' },
    { id: 'spider', name: '스파이더', file: 'spider.html' },
    { id: 'sudoku', name: '스도쿠', file: 'sudoku.html' },
    { id: 'minesweeper', name: '지뢰찾기', file: 'minesweeper.html' },
    { id: 'mahjong', name: '마작 솔리테어', file: 'mahjong.html' },
    { id: 'shisensho', name: '사천성', file: 'shisensho.html' },
    { id: 'gomoku', name: '오목', file: 'gomoku.html' },
    { id: 'kakuro', name: '크로스 섬', file: 'kakuro.html' },
    { id: 'pyramid', name: '피라미드 솔리테어', file: 'pyramid.html' },
    { id: 'nonogram', name: '노노그램', file: 'nonogram.html' },
    { id: 'memory', name: '기억력 짝 맞추기', file: 'memory.html' }
  ];
  function dailyGameInfo(id) {
    for (var i = 0; i < DAILY_GAMES.length; i++) if (DAILY_GAMES[i].id === id) return DAILY_GAMES[i];
    return null;
  }
  // ?daily=YYYY-MM-DD 로 과거(또는 오늘)의 도전 판을 열 수 있게 합니다.
  function dailyFromQuery() {
    var m = /[?&]daily=(\d{4}-\d{2}-\d{2})\b/.exec(window.location.search || '');
    if (!m) return null;
    var dk = m[1];
    var d = new Date(dk + 'T12:00:00');
    if (isNaN(d.getTime()) || dateKey(d) !== dk) return null;
    if (dk > dateKey()) return null;
    return dk;
  }
  function dailyTag(dk) {
    return (dk && dk !== dateKey()) ? (dateLabel(dk) + ' 도전') : '오늘의 도전';
  }
  function dailyUrl(game, dk) {
    var info = dailyGameInfo(game);
    var page = (document.body && document.body.dataset && document.body.dataset.page) || 'index';
    var file = info ? info.file : (page === 'home' ? 'index.html' : page + '.html');
    var base = String(window.location.href || '').split('#')[0].split('?')[0];
    base = base.replace(/[^/]*$/, '');
    return base + file + '?daily=' + encodeURIComponent(dk || dateKey());
  }
  // 예: Hey, My Brain! 오늘의 도전 #341885 · 프리셀 클리어!\n⏱ 02:14 · 이동 84\nhttps://…/freecell.html?daily=2026-12-23
  function dailyShareText(o) {
    o = o || {};
    var dk = o.dateKey || dateKey();
    var name = o.gameName || (GAME_NAMES[o.game] || '');
    var head = 'Hey, My Brain! ' + dailyTag(dk) + (o.seed ? ' #' + o.seed : '') + ' · ' + name + ' 클리어!';
    var parts = [];
    if (o.time != null) parts.push('⏱ ' + fmtTime(o.time));
    if (o.moves != null) parts.push((o.movesLabel || '이동') + ' ' + o.moves);
    if (o.extra) parts.push(o.extra);
    return head + (parts.length ? '\n' + parts.join(' · ') : '') + '\n' + dailyUrl(o.game, dk);
  }
  function shareDaily(o) {
    var text = dailyShareText(o);
    function done(ok) {
      toast(ok ? '📋 결과를 복사했습니다 — 카톡·메시지에 붙여넣어 보내 보세요.' : '결과를 복사하지 못했어요. 아래 결과를 길게 눌러 복사해 주세요.\n' + text);
    }
    if (isMobileLike() && typeof navigator.share === 'function') {
      try {
        navigator.share({ title: 'Hey, My Brain! 오늘의 도전 결과', text: text }).catch(function (err) {
          if (err && err.name === 'AbortError') return;
          copyText(text).then(done);
        });
        return text;
      } catch (e) { /* 아래 복사로 이어짐 */ }
    }
    copyText(text).then(done);
    return text;
  }

  var calGame = 'freecell';
  var calYear = 0, calMonth = 0;
  function calCleared(dk, gid) {
    var s = getStats();
    return !!(s.daily && s.daily[dk] && s.daily[dk][gid] === 'win');
  }
  function calStreak(gid) {
    var s = getStats();
    var d = new Date();
    var key = dateKey(d);
    if (!(s.daily && s.daily[key] && s.daily[key][gid] === 'win')) d.setDate(d.getDate() - 1);
    var n = 0;
    for (var i = 0; i < 400; i++) {
      var k = dateKey(d);
      if (s.daily && s.daily[k] && s.daily[k][gid] === 'win') { n++; d.setDate(d.getDate() - 1); } else break;
    }
    return n;
  }
  function ensureCalModal() {
    var el = document.getElementById('dailyCalModal');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'dailyCalModal';
    el.className = 'md-modal';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'calTitle');
    el.innerHTML =
      '<div class="md-modal-card cal-card">' +
        '<button type="button" class="md-modal-close" id="calClose" aria-label="닫기">✕</button>' +
        '<h3 id="calTitle">' + icon('calendarCheck', 18) + ' 지난 도전</h3>' +
        '<p class="md-modal-desc">날짜를 누르면 그날의 오늘의 도전 판이 바로 열립니다. 이미 클리어한 날짜에는 ✓가 표시돼요. 로그인 없이 이 기기 기록만으로 동작합니다.</p>' +
        '<div class="cal-games" id="calGames" role="group" aria-label="게임 선택"></div>' +
        '<div class="cal-nav">' +
          '<button type="button" class="btn small ghost" id="calPrev" aria-label="이전 달">' + icon('prev', 14) + '</button>' +
          '<b id="calMonthLabel"></b>' +
          '<button type="button" class="btn small ghost" id="calNext" aria-label="다음 달">' + icon('next', 14) + '</button>' +
        '</div>' +
        '<div class="cal-week" aria-hidden="true"><span>일</span><span>월</span><span>화</span><span>수</span><span>목</span><span>금</span><span>토</span></div>' +
        '<div class="cal-grid" id="calGrid"></div>' +
        '<p class="cal-sum" id="calSum"></p>' +
      '</div>';
    document.body.appendChild(el);
    wireModal(el, ['calClose']);
    el.querySelector('#calPrev').addEventListener('click', function () {
      calMonth--; if (calMonth < 0) { calMonth = 11; calYear--; }
      renderCal();
    });
    el.querySelector('#calNext').addEventListener('click', function () {
      calMonth++; if (calMonth > 11) { calMonth = 0; calYear++; }
      renderCal();
    });
    return el;
  }
  function renderCal() {
    var el = ensureCalModal();
    var gamesEl = el.querySelector('#calGames');
    if (gamesEl) {
      gamesEl.innerHTML = '';
      DAILY_GAMES.forEach(function (g) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'toggle-btn cal-game-chip';
        b.setAttribute('data-cal-game', g.id);
        b.setAttribute('aria-pressed', g.id === calGame ? 'true' : 'false');
        b.textContent = g.name;
        b.addEventListener('click', function () { selectCalGame(g.id); });
        gamesEl.appendChild(b);
      });
    }
    var now = new Date();
    var todayK = dateKey(now);
    var first = new Date(calYear, calMonth, 1);
    var days = new Date(calYear, calMonth + 1, 0).getDate();
    var startDow = first.getDay();
    var monthDkPrefix = calYear + '-' + pad2(calMonth + 1);
    var isThisMonth = (calYear === now.getFullYear() && calMonth === now.getMonth());
    var labelEl = el.querySelector('#calMonthLabel');
    if (labelEl) labelEl.textContent = calYear + '년 ' + (calMonth + 1) + '월';
    var nextBtn = el.querySelector('#calNext');
    if (nextBtn) nextBtn.disabled = isThisMonth;
    var grid = el.querySelector('#calGrid');
    grid.innerHTML = '';
    for (var i = 0; i < startDow; i++) {
      var pad = document.createElement('span');
      pad.className = 'cal-cell cal-pad';
      pad.setAttribute('aria-hidden', 'true');
      grid.appendChild(pad);
    }
    var clearedCount = 0;
    for (var d = 1; d <= days; d++) {
      var dk = monthDkPrefix + '-' + pad2(d);
      var done = calCleared(dk, calGame);
      if (done) clearedCount++;
      var future = dk > todayK;
      var b2 = document.createElement('button');
      b2.type = 'button';
      b2.className = 'cal-cell' + (done ? ' done' : '') + (dk === todayK ? ' today' : '') + (future ? ' future' : '');
      b2.setAttribute('data-cal-date', dk);
      b2.disabled = future;
      b2.setAttribute('aria-label', (calMonth + 1) + '월 ' + d + '일 ' + (done ? '클리어' : (dk === todayK ? '오늘' : (future ? '아직 열리지 않음' : '도전 가능'))));
      b2.innerHTML = '<span class="cal-day">' + d + '</span>' + (done ? '<span class="cal-check" aria-hidden="true">' + icon('check', 12) + '</span>' : (dk === todayK ? '<span class="cal-today" aria-hidden="true">오늘</span>' : ''));
      if (!future) {
        (function (dateKeyVal) {
          b2.addEventListener('click', function () { goCalDate(dateKeyVal); });
        })(dk);
      }
      grid.appendChild(b2);
    }
    var sumEl = el.querySelector('#calSum');
    if (sumEl) {
      var streak = calStreak(calGame);
      var info = dailyGameInfo(calGame);
      sumEl.textContent = '이번 달 ' + (info ? info.name : '') + ' 클리어 ' + clearedCount + '일' + (streak > 0 ? ' · 연속 ' + streak + '일 🔥' : '') + ' — 클리어한 날짜도 다시 눌러 도전할 수 있어요.';
    }
  }
  function selectCalGame(gid) {
    if (!dailyGameInfo(gid)) return;
    calGame = gid;
    try { window.localStorage.setItem('md:calgame', gid); } catch (e) { /* noop */ }
    renderCal();
  }
  function goCalDate(dk) {
    // 오늘 날짜이고 지금 보고 있는 게임이면 페이지 이동 없이 오늘의 도전을 새로 엽니다.
    var page = document.body && document.body.dataset ? document.body.dataset.page : '';
    if (dk === dateKey() && page === calGame) {
      closeModal(document.getElementById('dailyCalModal'));
      var url = String(window.location.href || '').split('#')[0].split('?')[0];
      window.location.href = url;
      return;
    }
    var info = dailyGameInfo(calGame);
    if (!info) return;
    var base = String(window.location.href || '').split('#')[0].split('?')[0].replace(/[^/]*$/, '');
    window.location.href = base + info.file + '?daily=' + encodeURIComponent(dk);
  }
  function openDailyCal(gameId) {
    var el = ensureCalModal();
    var page = (document.body && document.body.dataset && document.body.dataset.page) || 'home';
    var want = gameId || (dailyGameInfo(page) ? page : null);
    if (!want) {
      var saved = null;
      try { saved = window.localStorage.getItem('md:calgame'); } catch (e) { /* noop */ }
      want = dailyGameInfo(saved) ? saved : 'freecell';
    }
    calGame = want;
    var now = new Date();
    calYear = now.getFullYear(); calMonth = now.getMonth();
    renderCal();
    openModal(el);
  }

  // =========================================================================
  // 공유 링크(?seed=&mode=&gen=1) · 막힌 장면 저장 · 하던 게임 이어하기 (2026-12-24 개편)
  // =========================================================================
  var GEN_VERSION = 1;
  var SCENES_KEY = 'scenes';
  var PROGRESS_KEY = 'progress';
  var shareInfoProvider = null;
  var sceneProvider = null;
  var _qpCache = null;
  function queryParams() {
    if (_qpCache) return _qpCache;
    var out = {};
    var q = window.location.search || '';
    if (q.charAt(0) === '?') q = q.slice(1);
    if (q) {
      q.split('&').forEach(function (kv) {
        if (!kv) return;
        var i = kv.indexOf('=');
        var k = i < 0 ? kv : kv.slice(0, i);
        var v = i < 0 ? '' : kv.slice(i + 1);
        try { out[decodeURIComponent(k)] = decodeURIComponent(v.replace(/\+/g, ' ')); } catch (e) { out[k] = v; }
      });
    }
    _qpCache = out;
    return out;
  }
  function qStr(name) {
    var p = queryParams();
    return Object.prototype.hasOwnProperty.call(p, name) ? p[name] : null;
  }
  function qInt(name, min, max) {
    var v = parseInt(qStr(name), 10);
    if (!isFinite(v)) return null;
    if (min != null && v < min) return null;
    if (max != null && v > max) return null;
    return v;
  }
  function pageBaseUrl() { return String(window.location.href || '').split('#')[0].split('?')[0]; }
  function pageDirUrl() { return pageBaseUrl().replace(/[^/]*$/, ''); }
  function currentPageFile() {
    var base = pageBaseUrl();
    var last = base.substring(base.lastIndexOf('/') + 1);
    return last || 'index.html';
  }
  var GAME_FILES = {
    freecell: 'freecell.html', klondike: 'klondike.html', spider: 'spider.html', sudoku: 'sudoku.html',
    minesweeper: 'minesweeper.html', mahjong: 'mahjong.html', shisensho: 'shisensho.html', gomoku: 'gomoku.html',
    kakuro: 'kakuro.html',
    pyramid: 'pyramid.html', nonogram: 'nonogram.html', memory: 'memory.html',
    daily: 'daily-puzzle.html', guides: 'guides.html'
  };
  function gamePageFile(game) { return GAME_FILES[game] || (game ? game + '.html' : currentPageFile()); }
  function buildQuery(o) {
    var parts = [];
    for (var k in o) {
      if (!Object.prototype.hasOwnProperty.call(o, k)) continue;
      var v = o[k];
      if (v === undefined || v === null || v === '') continue;
      parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(String(v)));
    }
    return parts.join('&');
  }
  // 같은 문제 링크: ?seed=<ID>&mode=<난이도·모드>&gen=1 (+ rules · daily · 게임별 파라미터)
  function buildGameUrl(game, o) {
    o = o || {};
    var file = o.file || gamePageFile(game);
    var params = {};
    if (o.daily && o.dateKey) params.daily = o.dateKey;
    if (o.seed != null && o.seed !== '') params.seed = o.seed;
    if (o.mode != null && o.mode !== '') params.mode = o.mode;
    if (o.rules) params.rules = o.rules;
    if (o.extra) { for (var k in o.extra) if (Object.prototype.hasOwnProperty.call(o.extra, k) && o.extra[k] != null && o.extra[k] !== '') params[k] = o.extra[k]; }
    params.gen = o.gen != null ? o.gen : GEN_VERSION;
    return pageDirUrl() + file + '?' + buildQuery(params);
  }
  function shareTextFor(o) {
    o = o || {};
    var name = o.gameName || GAME_NAMES[o.game] || '';
    var head = 'Hey, My Brain! ' + name + (o.seed != null && o.seed !== '' ? ' #' + o.seed : '') + (o.modeLabel ? ' · ' + o.modeLabel : '') + ' — 같은 판에 도전해 보세요!';
    var url = o.url || buildGameUrl(o.game, o);
    return head + '\n' + url;
  }
  function shareGameLink(o) {
    var text = o && o.text ? o.text : shareTextFor(o || {});
    copyText(text).then(function (ok) {
      toast(ok ? '🔗 이 판 링크를 복사했습니다 — 친구에게 붙여넣어 보내 보세요.' : '링크를 복사하지 못했어요.\n' + text);
    });
    return text;
  }
  // ---- 20261226b · 판 번호 공유 · 카카오톡 공유 ----
  //  · 외부 SDK 없이 Web Share API(navigator.share)를 먼저 쓰고, 없으면 클립보드 복사로 대신합니다.
  //  · 모바일에서는 공유 시트에 카카오톡·문자 등이 함께 뜨고, PC에서는 링크를 복사해 붙여넣습니다.
  function seedShareText(o) {
    o = o || {};
    var name = o.gameName || GAME_NAMES[o.game] || '';
    var numTxt = (o.daily && o.dateKey) ? dailyTag(o.dateKey) : (o.seed != null && o.seed !== '' ? '판 번호 #' + o.seed : '');
    // 오늘의 도전은 판 번호 자리에 이미 '오늘의 도전'/'N월 N일 도전'이 들어가므로 모드 이름을 겹쳐 쓰지 않습니다.
    var ml = (o.modeLabel && o.modeLabel !== numTxt && !(o.daily && /도전$/.test(o.modeLabel))) ? ' · ' + o.modeLabel : '';
    var url = o.url || buildGameUrl(o.game, o);
    return 'Hey, My Brain! ' + name + (numTxt ? ' ' + numTxt : '') + ml + ' — 같은 판에 도전해 보세요!\n' + url;
  }
  function webShareAvailable() {
    try { return typeof navigator !== 'undefined' && typeof navigator.share === 'function'; } catch (e) { return false; }
  }
  function shareWithApp(text, o) {
    return new Promise(function (resolve) {
      if (webShareAvailable()) {
        try {
          var p = navigator.share({ title: (o && o.title) || 'Hey, My Brain!', text: text });
          if (p && p.then) {
            p.then(function () { resolve('shared'); }).catch(function (err) {
              if (err && err.name === 'AbortError') { resolve('cancelled'); return; }
              copyText(text).then(function (ok) { resolve(ok ? 'copied' : 'failed'); });
            });
          } else resolve('shared');
          return;
        } catch (e) { /* 복사로 대신 */ }
      }
      copyText(text).then(function (ok) { resolve(ok ? 'copied' : 'failed'); });
    });
  }
  function shareToKakao(o, opts) {
    o = o || {};
    var text = opts && opts.text ? opts.text : seedShareText(o);
    return shareWithApp(text, { title: 'Hey, My Brain!' }).then(function (how) {
      if (how === 'shared') toast('공유 창에서 카카오톡을 골라 보내 보세요.');
      else if (how === 'copied') toast('💬 클립보드에 복사했어요 — 카카오톡 대화방에 붙여넣어 보내세요.');
      else if (how === 'failed') toast('공유하지 못했어요.\n' + text);
      return how;
    });
  }
  function shareSeedNumber(o) {
    o = o || {};
    var text = seedShareText(o);
    return copyText(text).then(function (ok) {
      toast(ok ? '🔢 판 번호와 링크를 복사했습니다 — 친구에게 붙여넣어 보내 보세요.' : '복사하지 못했어요.\n' + text);
      return ok ? 'copied' : 'failed';
    });
  }
  function setShareInfo(fn) { shareInfoProvider = fn; }
  function setSceneProvider(fn) { sceneProvider = fn; }
  // 공유 파라미터 해석: { seed, mode, rules, gen, daily, has } — seed가 있으면 같은 판으로 시작
  function shareQuery() {
    var p = queryParams();
    var seed = qInt('seed', 1, 2147483647);
    var has = seed != null;
    return { seed: seed, mode: p.mode || null, rules: p.rules || null, gen: p.gen || null, daily: p.daily || null, first: qInt('first', 0, 100000), has: has };
  }

  // ---- 막힌 장면 저장 · 하던 게임 이어하기 ----
  function getScenes() { var a = readJSON(SCENES_KEY, []); return Array.isArray(a) ? a : []; }
  function saveScene(game, info) {
    info = info || {};
    var list = getScenes();
    var id = 's' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36);
    var item = { id: id, game: game, title: info.title || (GAME_NAMES[game] || game), note: info.note || '', at: Date.now(), state: info.state != null ? info.state : null, file: info.file || gamePageFile(game) };
    list.unshift(item);
    if (list.length > 12) list = list.slice(0, 12);
    writeJSON(SCENES_KEY, list);
    return item;
  }
  function removeScene(id) { writeJSON(SCENES_KEY, getScenes().filter(function (s) { return s.id !== id; })); }
  function getScene(id) { var l = getScenes(); for (var i = 0; i < l.length; i++) if (l[i].id === id) return l[i]; return null; }
  function sceneUrl(id, file) { return pageDirUrl() + (file || 'index.html') + '?scene=' + encodeURIComponent(id); }
  function takeSceneFromQuery(game) {
    var id = qStr('scene');
    if (!id) return null;
    var sc = getScene(id);
    if (!sc) return null;
    if (game && sc.game !== game) return null;
    return sc;
  }
  function getProgressMap() { var m = readJSON(PROGRESS_KEY, {}); return (m && typeof m === 'object' && !Array.isArray(m)) ? m : {}; }
  function saveProgressNow(game, info) {
    var map = getProgressMap();
    info = info || {};
    map[game] = { game: game, title: info.title || (GAME_NAMES[game] || game), note: info.note || '', at: Date.now(), state: info.state != null ? info.state : null, file: info.file || gamePageFile(game), url: info.url || null };
    writeJSON(PROGRESS_KEY, map);
    try { window.dispatchEvent(new CustomEvent('md:progress-changed')); } catch (e) { /* noop */ }
  }
  var _progTimers = {}, _progPending = {};
  // 게임 상태가 바뀔 때마다 호출: buildInfo() 가 null 을 돌려주면 진행 저장을 지운다.
  function touchProgress(game, buildInfo) {
    _progPending[game] = buildInfo;
    if (_progTimers[game]) return;
    _progTimers[game] = setTimeout(function () { _progTimers[game] = null; flushProgress(game); }, 160);
  }
  function flushProgress(game) {
    var fn = _progPending[game];
    if (!fn) return;
    _progPending[game] = null;
    var info = null;
    try { info = fn(); } catch (e) { info = null; }
    if (!info) { clearProgress(game); return; }
    saveProgressNow(game, info);
  }
  function clearProgress(game) {
    _progPending[game] = null;
    var map = getProgressMap();
    if (map[game]) {
      delete map[game];
      writeJSON(PROGRESS_KEY, map);
      try { window.dispatchEvent(new CustomEvent('md:progress-changed')); } catch (e) { /* noop */ }
    }
  }
  function saveSceneNow() {
    if (typeof sceneProvider !== 'function') return null;
    var info = null;
    try { info = sceneProvider(); } catch (e) { info = null; }
    if (!info || !info.game) { toast('지금 저장할 장면이 없어요.'); return null; }
    var item = saveScene(info.game, info);
    toast('📌 이 장면을 저장했습니다 — 홈의 ‘막힌 장면 다시 풀기’에서 다시 도전할 수 있어요.');
    try { window.dispatchEvent(new CustomEvent('md:scenes-changed')); } catch (e2) { /* noop */ }
    return item;
  }
  window.addEventListener('pagehide', function () { for (var g in _progPending) if (Object.prototype.hasOwnProperty.call(_progPending, g) && _progPending[g]) flushProgress(g); });
  document.addEventListener('visibilitychange', function () { if (document.hidden) { for (var g in _progPending) if (Object.prototype.hasOwnProperty.call(_progPending, g) && _progPending[g]) flushProgress(g); } });

  // =========================================================================
  // 도파민 업그레이드 (2026-12-24e) — 콤보 음정 상승 · 플로팅 점수 · 스트릭 · 배지 · 챌린지
  // =========================================================================

  // ---- 콤보 사운드(음정 상승) · 플로팅 점수 배지 · 미세 진동 ----
  //  · 연속 콤보/연속 제거/연속 올림 시 도→레→미→솔→라… 한 단계씩 올라가는 마림바 음
  //  · 보드 위에 떠올랐다 사라지는 '+300 · 3콤보!' 배지 · 짧은 미세 진동(10~20ms)
  var COMBO_SCALE = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66, 1318.51, 1567.98, 1760.0]; // 도 레 미 솔 라 도 레 미 솔 라
  var COMBO_SCALE_NAMES = ['도', '레', '미', '솔', '라', '높은 도', '높은 레', '높은 미', '높은 솔', '높은 라'];
  var soundLog = [];
  function logSound(entry) {
    entry.t = Date.now();
    soundLog.push(entry);
    if (soundLog.length > 60) soundLog.shift();
  }
  function getSoundLog() { return soundLog.slice(); }
  function comboNote(chain) {
    var i = Math.max(0, Math.min(COMBO_SCALE.length - 1, ((chain | 0) || 1) - 1));
    return { index: i, freq: COMBO_SCALE[i], name: COMBO_SCALE_NAMES[i] };
  }
  function playComboSound(chain) {
    var note = comboNote(chain);
    logSound({ name: 'combo', chain: chain, freq: note.freq, note: note.name });
    if (!soundEnabled() || !soundUnlocked) return;
    var ctx = getSoundCtx();
    if (!ctx) return;
    try {
      var t = ctx.currentTime + 0.005;
      woodTone(ctx, { f: note.freq, vol: 0.078, dur: 0.22, t0: t, h2: 0.1, h4: 0.045 });
      woodTone(ctx, { f: note.freq * 2, vol: 0.03, dur: 0.16, t0: t + 0.02, h2: 0.05, body: false });
      woodTone(ctx, { f: note.freq / 2, vol: 0.036, dur: 0.24, t0: t, h2: 0.04, body: false });
      // 바로 아래 음을 아주 짧게 겹쳐 '한 단계 올라가는' 느낌을 살립니다.
      if (note.index > 0) woodTone(ctx, { f: COMBO_SCALE[note.index - 1], vol: 0.03, dur: 0.09, t0: t + 0.03, h2: 0.04, body: false });
    } catch (e) { /* 오디오 실패는 조용히 무시 */ }
  }
  function vibrate(ms) {
    if (!soundEnabled()) return false; // 설정에서 소리를 끄면 진동도 함께 조용히
    var n = (ms == null) ? 12 : ms;
    try { if (navigator.vibrate) { navigator.vibrate(n); return true; } } catch (e) { /* noop */ }
    return false;
  }
  var floatLayer = null;
  function floatLayerEl() {
    if (floatLayer && floatLayer.parentNode) return floatLayer;
    floatLayer = document.createElement('div');
    floatLayer.className = 'md-float-layer';
    floatLayer.setAttribute('aria-hidden', 'true');
    document.body.appendChild(floatLayer);
    return floatLayer;
  }
  // 보드 위 좌표(뷰포트 기준 x·y)에 떠올랐다 사라지는 플로팅 배지
  function floatBadge(text, x, y, opts) {
    opts = opts || {};
    var txt = String(text == null ? '' : text);
    if (!txt) return null;
    var layer = floatLayerEl();
    var el = document.createElement('div');
    el.className = 'md-float' + (opts.chain && opts.chain >= 2 ? ' combo' : '') + (opts.overtake ? ' overtake' : '') + (opts.icon ? ' has-ico' : '');
    el.dataset.chain = String(opts.chain || 1);
    if (opts.icon) el.innerHTML = '<span class="mf-ico" aria-hidden="true">' + icon(opts.icon, 14) + '</span>' + escHtml(txt);
    else el.textContent = txt;
    var vw = window.innerWidth || 1024, vh = window.innerHeight || 768;
    var px = (typeof x === 'number') ? x : vw / 2;
    var py = (typeof y === 'number') ? y : vh / 2;
    px = Math.max(70, Math.min(vw - 70, px));
    py = Math.max(80, Math.min(vh - 90, py));
    el.style.left = Math.round(px) + 'px';
    el.style.top = Math.round(py) + 'px';
    if (prefersReducedMotion()) el.classList.add('no-motion');
    layer.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, opts.ttl || 1200);
    return el;
  }
  // 콤보 연출: chain>=2 이면 음정 상승 사운드 + 진동 + 플로팅 배지.
  //  opts: { chain, points, text, x, y, always, ttl } · always=true 면 chain 1도 배지 표시
  function comboFx(opts) {
    opts = opts || {};
    var chain = Math.max(1, opts.chain | 0 || 1);
    var show = chain >= 2 || !!opts.always;
    var txt = opts.text;
    if (!txt) {
      if (opts.points != null) txt = '+' + commaNum(opts.points) + (chain >= 2 ? ' · ' + chain + '콤보!' : '점');
      else txt = chain + '콤보!';
    }
    if (chain >= 2) {
      playComboSound(chain);
      vibrate(chain >= 3 ? 20 : 12);
    }
    var el = show ? floatBadge(txt, opts.x, opts.y, { chain: chain, ttl: opts.ttl }) : null;
    if (chain >= 3) awardBadge('combo3');
    return { chain: chain, text: txt, el: el };
  }
  // 연속 동작 간격 판정(마작·사천성 연속 제거, 카드 연속 올림 등): windowMs 안에 이어지면 chain+1
  var chainState = {};
  function nextChain(key, windowMs) {
    var now = Date.now();
    var s = chainState[key] || (chainState[key] = { t: 0, n: 0 });
    if (now - s.t <= (windowMs || 2400)) s.n += 1; else s.n = 1;
    s.t = now;
    return s.n;
  }
  function resetChain(key) { if (chainState[key]) { chainState[key].t = 0; chainState[key].n = 0; } }
  function centerOfEl(el) {
    if (!el || !el.getBoundingClientRect) return null;
    var r = el.getBoundingClientRect();
    if (r.width <= 0 && r.height <= 0) return null;
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  }
  function centerOfSelector(sel) {
    var list = document.querySelectorAll(sel);
    if (!list || !list.length) return null;
    for (var i = list.length - 1; i >= 0; i--) { var c = centerOfEl(list[i]); if (c) return c; }
    return null;
  }
  // 카드 게임(프리셀·클론다이크) 연속 올림: 파운데이션에 카드가 연달아 올라가면 2콤보·3콤보…
  function autoFoundComboFx(suit) {
    var chain = nextChain('autofound', 1400);
    if (chain < 2) return chain;
    var c = centerOfSelector('#topRow .foundation-pile');
    if (suit != null) {
      var piles = document.querySelectorAll('#topRow .foundation-pile');
      if (piles && piles[suit]) { var cc = centerOfEl(piles[suit]); if (cc) c = cc; }
    }
    comboFx({ chain: chain, x: c && c.x, y: c && c.y, text: chain + '콤보!' });
    return chain;
  }

  // ---- 최고 기록 갱신 안내 문구 ----
  function fmtDelta(delta) {
    delta = Math.max(0, Math.round(delta));
    if (delta < 60) return delta + '초';
    var m = Math.floor(delta / 60), s = delta % 60;
    return m + '분' + (s ? ' ' + s + '초' : '');
  }
  // 20261225h · 직전 최고 기록을 넘어섰을 때의 전용 문구
  //  “내 최고 기록보다 N초 빨라졌어요! 🔥” · “신기록 갱신! (+N점)” · 이동 수가 줄면 “이동 수 N수 줄었어요! 🔥”
  function overtakeInfo(info) {
    if (!info) return null;
    var parts = [], floatParts = [], kinds = [];
    if (info.newTime && info.timeDelta > 0) {
      var tTxt = '내 최고 기록보다 ' + fmtDelta(info.timeDelta) + ' 빨라졌어요! 🔥';
      parts.push(tTxt); floatParts.push(tTxt); kinds.push('time');
    }
    if (info.newScore && info.scoreDelta > 0) {
      parts.push('(+' + commaNum(info.scoreDelta) + '점)');
      floatParts.push('신기록 갱신! (+' + commaNum(info.scoreDelta) + '점)');
      kinds.push('score');
    }
    if (info.newMoves && info.movesDelta > 0) {
      var mTxt = '이동 수 ' + info.movesDelta + '수 줄었어요! 🔥';
      parts.push(mTxt); floatParts.push(mTxt); kinds.push('moves');
    }
    if (!parts.length) return null;
    return { kinds: kinds, text: parts.join(' · '), float: floatParts.join(' · ') };
  }
  var OVERTAKE_BOARD_SEL = '#board, .game-board, .sudoku-grid, #sudokuGrid, .sudoku-board-card, .ms-board, #msBoard, .mj-board, #mjBoard, .ss-board, #ssBoard, .go-board, #goBoard, .kk-grid, #kkGrid, .ng-board-card, #ngCard, .mem-board, #memBoard';
  // 직전 기록 추월 연출: 전용 크라운 플로팅 배지 + 보드 테두리 반짝임 + 특별 사운드
  function overtakeFx(info, game) {
    var ov = info && (info.overtake || overtakeInfo(info));
    if (!ov || !ov.text) return null;
    if (typeof TUT !== 'undefined' && TUT.active) return null;
    playSound('overtake');
    vibrate(30);
    var c = centerOfSelector(OVERTAKE_BOARD_SEL) || { x: (window.innerWidth || 1024) / 2, y: (window.innerHeight || 768) / 3 };
    var el = floatBadge(ov.float || ov.text, c.x, c.y, { icon: 'crown', ttl: 1900, overtake: true });
    try {
      var boards = document.querySelectorAll(OVERTAKE_BOARD_SEL);
      for (var i = 0; i < boards.length; i++) {
        var b = boards[i];
        if (!b || !b.getBoundingClientRect) continue;
        var r = b.getBoundingClientRect();
        if (r.width < 80 || r.height < 80) continue;
        b.classList.remove('overtake-shine');
        void b.offsetWidth;
        b.classList.add('overtake-shine');
        (function (bb) { clearTimeout(bb._ovT); bb._ovT = setTimeout(function () { bb.classList.remove('overtake-shine'); }, 1900); })(b);
        break;
      }
    } catch (eSh) { /* noop */ }
    try { window.dispatchEvent(new CustomEvent('md:overtake', { detail: { text: ov.text, kinds: ov.kinds, game: game || null } })); } catch (eEv) { /* noop */ }
    return el;
  }
  // recordWin() 이 돌려준 info → 결과 모달의 '새 최고 기록!' 배너 { label, text }
  function bestSummary(info) {
    if (!info) return null;
    var ov = info.overtake || overtakeInfo(info);
    if (ov && ov.text) return { label: '신기록 갱신!', text: ov.text, crown: true, overtake: true };
    var parts = [];
    if (info.newTime && info.firstTime && !(info.timeDelta > 0)) parts.push('최단 시간 첫 기록');
    if (info.newScore && info.firstScore && !(info.scoreDelta > 0)) parts.push('점수 첫 기록');
    if (info.newMoves && info.firstMoves && !(info.movesDelta > 0)) parts.push('이동 수 첫 기록');
    if (!parts.length) return null;
    return { label: '새 최고 기록!', text: parts.join(' · ') };
  }

  // ---- 연속 달성(스트릭) ----
  //  · md:streak = { days: { 'YYYY-MM-DD': 'daily' | '3min' | 'both' }, best: N }
  //  · 오늘의 도전 클리어(recordWin opts.daily) · 오늘의 3분 한 수 완료(daily3)가 하루를 채웁니다.
  var STREAK_KEY = 'streak';
  var BADGES_KEY = 'badges';
  var STREAK_KEEP = 120;
  function getStreakData() {
    var m = get(STREAK_KEY, null);
    if (!m || typeof m !== 'object' || Array.isArray(m)) m = {};
    if (!m.days || typeof m.days !== 'object' || Array.isArray(m.days)) m.days = {};
    if (typeof m.best !== 'number') m.best = 0;
    return m;
  }
  function streakHas(m, dk) { return !!(m.days && m.days[dk]); }
  function streakCountFrom(m, todayK) {
    todayK = todayK || dateKey();
    var d = new Date(todayK + 'T12:00:00');
    if (!streakHas(m, dateKey(d))) d.setDate(d.getDate() - 1);
    var n = 0;
    for (var i = 0; i < 400; i++) {
      var k = dateKey(d);
      if (streakHas(m, k)) { n++; d.setDate(d.getDate() - 1); } else break;
    }
    return n;
  }
  function currentStreak() { return streakCountFrom(getStreakData(), dateKey()); }
  function bestStreak() { var m = getStreakData(); return Math.max(m.best || 0, streakCountFrom(m, dateKey())); }
  function streakDoneToday() { var m = getStreakData(); return streakHas(m, dateKey()); }
  // kind: 'daily'(오늘의 도전) · '3min'(오늘의 3분 한 수) — 그날 처음 채워지면 스트릭·배지 갱신
  function markStreak(kind, dk) {
    if (typeof TUT !== 'undefined' && TUT.active) return { count: 0, best: 0, isNewBest: false, date: dk || dateKey() }; // 배우기 중에는 연속 달성을 건드리지 않습니다(격리)
    if (dk == null) dk = dateKey();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(dk)) dk = dateKey();
    var m = getStreakData();
    var prev = m.days[dk] || '';
    var nextVal = (prev && prev !== kind) ? 'both' : (kind === '3min' ? '3min' : 'daily');
    m.days[dk] = nextVal;
    var keys = Object.keys(m.days).sort();
    while (keys.length > STREAK_KEEP) delete m.days[keys.shift()];
    var cur = streakCountFrom(m, dateKey());
    var isNewBest = cur > (m.best || 0);
    if (isNewBest) m.best = cur;
    set(STREAK_KEY, m);
    try { window.dispatchEvent(new CustomEvent('md:streak-changed', { detail: { count: cur, kind: kind, date: dk } })); } catch (e) { /* noop */ }
    if (cur >= 3) awardBadge('streak3');
    if (cur >= 7) awardBadge('streak7');
    try { checkUnlocks({}); } catch (eUnl) { /* noop */ }
    return { count: cur, best: m.best, isNewBest: isNewBest, date: dk };
  }
  function sanitizeStreak(src) {
    var out = { days: {}, best: 0 };
    if (!src || typeof src !== 'object') return out;
    var days = (src.days && typeof src.days === 'object' && !Array.isArray(src.days)) ? src.days : {};
    var keys = Object.keys(days).filter(function (k) { return /^\d{4}-\d{2}-\d{2}$/.test(k) && (days[k] === 'daily' || days[k] === '3min' || days[k] === 'both'); }).sort();
    while (keys.length > STREAK_KEEP) keys.shift();
    keys.forEach(function (k) { out.days[k] = days[k]; });
    out.best = numOr0(src.best);
    return out;
  }
  function mergeStreak(a, b) {
    var out = sanitizeStreak(a), inc = sanitizeStreak(b);
    for (var k in inc.days) {
      if (!out.days[k]) out.days[k] = inc.days[k];
      else if (out.days[k] !== inc.days[k]) out.days[k] = 'both';
    }
    var keys = Object.keys(out.days).sort();
    while (keys.length > STREAK_KEEP) delete out.days[keys.shift()];
    out.best = Math.max(out.best, inc.best, streakCountFrom(out, dateKey()));
    return out;
  }

  // ---- 달성 배지 12종 (9종 공통 + 게임별) ----
  var BADGES = [
    { id: 'first-win', name: '첫 승리', desc: '아무 게임이나 처음으로 한 판을 클리어', icon: 'trophy' },
    { id: 'no-hint', name: '무힌트 클리어', desc: '힌트를 한 번도 쓰지 않고 한 판을 클리어', icon: 'sparkle' },
    { id: 'combo3', name: '3콤보 달성', desc: '연속 콤보·연속 제거·연속 올림 3단계 달성', icon: 'bolt' },
    { id: 'kakuro-clear', name: '크로스 섬 달인', desc: '크로스 섬 퍼즐을 실수 없이 한 판 클리어', icon: 'kakuro' },
    { id: 'gomoku3', name: '오목 3승', desc: '오목 AI 대전에서 3승 달성', icon: 'gomoku' },
    { id: 'daily-first', name: '오늘의 도전 클리어', desc: '오늘의 도전 판을 처음으로 클리어', icon: 'calendarCheck' },
    { id: 'daily3', name: '3분 한 수 완료', desc: '오늘의 3분 한 수 문제를 풀기', icon: 'target' },
    { id: 'streak3', name: '3일 연속', desc: '오늘의 도전·3분 한 수를 3일 연속 클리어', icon: 'flame' },
    { id: 'streak7', name: '7일 연속', desc: '오늘의 도전·3분 한 수를 7일 연속 클리어', icon: 'flame' },
    { id: 'speedster', name: '번개 승리', desc: '카드 게임을 3분 이내에 클리어', icon: 'bolt' },
    { id: 'explorer', name: '5종 클리어', desc: '서로 다른 5가지 게임을 한 번씩 클리어', icon: 'gamepad' },
    { id: 'veteran', name: '10승 달성', desc: '모든 게임을 합쳐 10승 달성', icon: 'chart' }
  ];
  var BADGE_BY_ID = {};
  BADGES.forEach(function (b) { BADGE_BY_ID[b.id] = b; });
  function badgeDef(id) { return BADGE_BY_ID[id] || null; }
  function getBadgeMap() { var m = get(BADGES_KEY, {}); return (m && typeof m === 'object' && !Array.isArray(m)) ? m : {}; }
  function hasBadge(id) { return !!getBadgeMap()[id]; }
  function earnedBadgeCount() {
    var m = getBadgeMap(), n = 0;
    BADGES.forEach(function (b) { if (m[b.id]) n++; });
    return n;
  }
  function sanitizeBadges(src) {
    var out = {};
    if (!src || typeof src !== 'object' || Array.isArray(src)) return out;
    Object.keys(src).forEach(function (k) { if (BADGE_BY_ID[k]) out[k] = numOr0(src[k]) || Date.now(); });
    return out;
  }
  function mergeBadges(a, b) {
    var out = sanitizeBadges(a), inc = sanitizeBadges(b);
    for (var k in inc) if (!out[k]) out[k] = inc[k];
    return out;
  }
  var badgeToastQueue = [], badgeToastBusy = false;
  function showBadgeToast(def) {
    badgeToastQueue.push(def);
    if (badgeToastBusy) return;
    drainBadgeToasts();
  }
  // 20261225h · 해금 안내("새 테마 해금! … 바로 적용해 보세요!")도 같은 토스트 줄에 차례로 보여 줍니다.
  function queueUnlockToast(c) {
    badgeToastQueue.push({ _unlock: true, id: c.id, name: c.name, icon: c.icon || 'palette', label: c.kind === 'backs' ? '새 카드 뒷면 해금!' : '새 테마 해금!' });
    if (badgeToastBusy) return;
    drainBadgeToasts();
  }
  function drainBadgeToasts() {
    badgeToastBusy = true;
    (function next() {
      var d = badgeToastQueue.shift();
      if (!d) { badgeToastBusy = false; return; }
      var el = document.getElementById('badgeToast');
      if (!el) {
        el = document.createElement('div');
        el.id = 'badgeToast';
        el.className = 'badge-toast';
        el.setAttribute('role', 'status');
        el.setAttribute('aria-live', 'polite');
        document.body.appendChild(el);
      }
      if (d._unlock) {
        el.classList.add('unlock');
        el.innerHTML = '<span class="bt-ico" aria-hidden="true">' + icon(d.icon || 'palette', 22) + '</span>' +
          '<span class="bt-text"><b>' + escHtml(d.label || '새 테마 해금!') + '</b><span>' + escHtml(d.name) + ' — 바로 적용해 보세요!</span></span>';
        el.dataset.badge = 'unlock:' + d.id;
        el.dataset.unlock = d.id;
      } else {
        el.classList.remove('unlock');
        el.innerHTML = '<span class="bt-ico" aria-hidden="true">' + icon(d.icon || 'trophy', 22) + '</span>' +
          '<span class="bt-text"><b>배지 획득!</b><span>' + escHtml(d.name) + '</span></span>';
        el.dataset.badge = d.id;
        delete el.dataset.unlock;
      }
      el.classList.remove('show');
      void el.offsetWidth;
      el.classList.add('show');
      var dur = d._unlock ? 2800 : 2400;
      el.dataset.hideAt = String(Date.now() + dur);
      clearTimeout(el._t);
      el._afterHide = next;
      el._t = setTimeout(function () { el.classList.remove('show'); el._afterHide = null; setTimeout(next, 280); }, dur);
    })();
  }
  // opts.silent=true 면 토스트 없이 기록만(복원 등)
  function awardBadge(id, opts) {
    if (typeof TUT !== 'undefined' && TUT.active) return false; // 배우기 중에는 배지를 주지 않습니다(격리)
    var def = badgeDef(id);
    if (!def) return false;
    var owned = getBadgeMap();
    if (owned[id]) return false;
    owned[id] = Date.now();
    set(BADGES_KEY, owned);
    try { window.dispatchEvent(new CustomEvent('md:badges-changed', { detail: { id: id } })); } catch (e) { /* noop */ }
    if (!(opts && opts.silent)) showBadgeToast(def);
    return true;
  }
  function ensureBadgeModal() {
    var el = document.getElementById('badgeModal');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'badgeModal';
    el.className = 'md-modal badge-modal';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'badgeTitle');
    el.innerHTML =
      '<div class="md-modal-card badge-card">' +
        '<button type="button" class="md-modal-close" id="badgeClose" aria-label="닫기">' + icon('close', 14) + '</button>' +
        '<h3 id="badgeTitle">' + icon('trophy', 18) + ' 내 배지 <span class="bm-count" id="badgeCount">0 / 12</span></h3>' +
        '<p class="md-modal-desc">한 판 끝내고, 콤보를 잇고, 오늘의 도전·3분 한 수를 이어 가면 배지가 하나씩 모입니다. 기록은 이 기기에만 저장됩니다.</p>' +
        '<div class="bm-tier" id="badgeTier"></div>' +
        '<div class="bm-streak" id="badgeStreak"></div>' +
        '<div class="bm-grid" id="badgeGrid"></div>' +
      '</div>';
    document.body.appendChild(el);
    wireModal(el, ['badgeClose']);
    return el;
  }
  function renderBadgeModal() {
    var el = ensureBadgeModal();
    var owned = getBadgeMap();
    var cnt = el.querySelector('#badgeCount');
    if (cnt) cnt.textContent = earnedBadgeCount() + ' / ' + BADGES.length;
    var tierEl = el.querySelector('#badgeTier');
    if (tierEl) {
      var bi = brainInfo();
      var nextTxt = bi.next ? (bi.next + '까지 ' + bi.remaining + '점') : '최고 티어 달성';
      tierEl.dataset.tier = bi.id;
      tierEl.innerHTML = '<div class="bmt-top"><span class="bmt-ico" aria-hidden="true">' + icon('brain', 18) + '</span>' +
        '<b class="bmt-name" id="badgeTierName">' + escHtml(bi.name) + ' 티어</b>' +
        '<span class="bmt-xp" id="badgeTierXp">두뇌 점수 ' + commaNum(bi.xp) + '점</span></div>' +
        '<div class="bmt-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + bi.pct + '" aria-label="' + escHtml(bi.next ? bi.next + ' 티어까지' : '최고 티어') + '"><i style="width:' + bi.pct + '%"></i></div>' +
        '<div class="bmt-sub" id="badgeTierNext">' + escHtml(nextTxt) + (bi.next ? ' (' + bi.pct + '%)' : '') + '</div>';
    }
    var st = el.querySelector('#badgeStreak');
    if (st) {
      var cur = currentStreak(), best = bestStreak();
      st.innerHTML = '<span class="bms-ico" aria-hidden="true">' + icon('flame', 18) + '</span>' +
        '<b id="badgeStreakCount">' + (cur > 0 ? cur + '일 연속' : '아직 연속 기록 없음') + '</b>' +
        '<span class="bms-sub">오늘의 도전 · 오늘의 3분 한 수 · 최고 ' + best + '일</span>';
    }
    var grid = el.querySelector('#badgeGrid');
    if (grid) {
      grid.innerHTML = BADGES.map(function (b) {
        var on = !!owned[b.id];
        return '<div class="bm-item' + (on ? ' earned' : '') + '" data-badge="' + b.id + '" data-earned="' + (on ? '1' : '0') + '">' +
          '<span class="bm-ico" aria-hidden="true">' + icon(on ? b.icon : 'lock', 19) + '</span>' +
          '<span class="bm-body"><b>' + escHtml(b.name) + '</b><span>' + escHtml(b.desc) + '</span></span>' +
          (on ? '<span class="bm-on">' + icon('check', 13) + '</span>' : '') +
          '</div>';
      }).join('');
    }
  }
  function openBadgeModal() {
    var el = ensureBadgeModal();
    renderBadgeModal();
    openModal(el);
  }

  // ---- 선택형 챌린지 모드: 무힌트 챌린지 · 3분 타임어택 ----
  //  · 기본 플레이는 그대로. 설정(md:challenge-nohint · md:challenge-timer)을 켰을 때만 동작합니다.
  var CHALLENGE_LIMIT = 180;
  var challengeHooks = null;
  var challengeEnd = 0, challengeLeftMs = 0, challengeTicking = null, challengeRunning = false;
  function flagOn(key) {
    var v = get(key, null);
    return v === true || v === 1 || v === '1' || v === 'on' || v === 'true';
  }
  function challengeNoHint() { return flagOn('challenge-nohint'); }
  function challengeTimerOn() { return flagOn('challenge-timer'); }
  function hintBlocked() { return challengeNoHint(); }
  function applyChallengeUI() {
    var noh = challengeNoHint(), tm = challengeTimerOn();
    var hb = document.getElementById('btn-hint');
    if (hb) {
      hb.disabled = noh;
      hb.classList.toggle('challenge-locked', noh);
      hb.title = noh ? '무힌트 챌린지 중에는 힌트를 쓸 수 없어요' : '';
      hb.setAttribute('aria-label', noh ? '힌트 (무힌트 챌린지 중에는 사용할 수 없음)' : '힌트');
    }
    var tb = document.getElementById('tb-hint');
    if (tb) { tb.disabled = noh; tb.classList.toggle('challenge-locked', noh); }
    var on = document.getElementById('opt-nohint');
    if (on) { on.setAttribute('aria-pressed', noh ? 'true' : 'false'); on.classList.toggle('on', noh); }
    var ot = document.getElementById('opt-timer');
    if (ot) { ot.setAttribute('aria-pressed', tm ? 'true' : 'false'); ot.classList.toggle('on', tm); }
    var clock = document.getElementById('challengeClock');
    if (clock) clock.hidden = !(tm && challengeRunning);
  }
  function setChallengeNoHint(on) {
    set('challenge-nohint', !!on);
    applyChallengeUI();
    try { window.dispatchEvent(new CustomEvent('md:challenge-changed')); } catch (e) { /* noop */ }
  }
  function ensureChallengeClock() {
    var el = document.getElementById('challengeClock');
    if (el) return el;
    var host = document.querySelector('.status-line');
    if (!host) return null;
    el = document.createElement('span');
    el.id = 'challengeClock';
    el.className = 'challenge-clock';
    el.hidden = true;
    el.setAttribute('role', 'timer');
    el.setAttribute('aria-label', '3분 타임어택 남은 시간');
    host.appendChild(el);
    return el;
  }
  function paintChallengeClock() {
    var el = ensureChallengeClock();
    if (document.body) document.body.classList.toggle('challenge-running', !!challengeRunning);
    if (!el) return;
    if (!challengeRunning) { el.hidden = true; return; }
    var left = Math.max(0, Math.ceil(challengeLeftMs / 1000));
    el.hidden = false;
    el.dataset.left = String(left);
    el.innerHTML = icon('bolt', 13) + '<b>3분 타임어택</b><span class="cc-time">' + fmtTime(left) + '</span>';
    el.classList.toggle('urgent', left <= 30);
  }
  function challengeTick() {
    if (!challengeRunning) return;
    challengeLeftMs = Math.max(0, challengeEnd - Date.now());
    paintChallengeClock();
    if (challengeLeftMs <= 0) challengeTimeUp();
  }
  function challengeStart() {
    if (!challengeTimerOn()) return;
    if (document.body && document.body.dataset && document.body.dataset.tab !== 'play') return;
    challengeEnd = Date.now() + CHALLENGE_LIMIT * 1000;
    challengeLeftMs = CHALLENGE_LIMIT * 1000;
    challengeRunning = true;
    if (challengeTicking) clearInterval(challengeTicking);
    challengeTicking = setInterval(challengeTick, 250);
    paintChallengeClock();
  }
  function challengeStop(hide) {
    challengeRunning = false;
    if (document.body) document.body.classList.remove('challenge-running');
    if (challengeTicking) { clearInterval(challengeTicking); challengeTicking = null; }
    if (hide !== false) { var el = document.getElementById('challengeClock'); if (el) el.hidden = true; }
  }
  function setChallengeTimer(on) {
    set('challenge-timer', !!on);
    if (on) challengeStart(); else challengeStop(true);
    applyChallengeUI();
    try { window.dispatchEvent(new CustomEvent('md:challenge-changed')); } catch (e2) { /* noop */ }
  }
  function challengeRemaining() { return challengeRunning ? Math.max(0, Math.ceil(challengeLeftMs / 1000)) : 0; }
  function challengeSkip(sec) {
    if (!challengeRunning) return 0;
    challengeEnd -= (sec || 0) * 1000;
    challengeTick();
    return challengeRemaining();
  }
  function setChallengeHooks(h) { challengeHooks = h || null; }
  function ensureChallengeModal() {
    var el = document.getElementById('challengeModal');
    if (el) return el;
    el = document.createElement('div');
    el.id = 'challengeModal';
    el.className = 'md-modal challenge-modal';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'challengeTitle');
    el.innerHTML =
      '<div class="md-modal-card challenge-card">' +
        '<div class="cm-ico" aria-hidden="true">' + icon('bolt', 34) + '</div>' +
        '<h3 id="challengeTitle">시간 초과!</h3>' +
        '<p class="cm-text">3분 타임어택이 끝났습니다.<br>아깝다! 조금만 더 하면 풀 수 있었어요 — 이 판 한 번 더 도전해 보세요.</p>' +
        '<p class="cm-sub">챌린지 기록은 일반 전적과 따로 셉니다. 타임어택을 끄면 느긋한 기본 플레이로 돌아갑니다.</p>' +
        '<div class="cm-actions">' +
          '<button type="button" class="btn primary" id="cm-new">' + icon('refresh', 15) + '<span>새 게임</span></button>' +
          '<button type="button" class="btn" id="cm-replay">' + icon('undo', 15) + '<span>이 게임 한 번 더</span></button>' +
          '<button type="button" class="btn ghost" id="cm-cancel">취소</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(el);
    el.querySelector('#cm-new').addEventListener('click', function () {
      closeModal(el);
      if (challengeHooks && typeof challengeHooks.onNew === 'function') challengeHooks.onNew();
    });
    el.querySelector('#cm-replay').addEventListener('click', function () {
      closeModal(el);
      if (challengeHooks && typeof challengeHooks.onReplay === 'function') challengeHooks.onReplay();
    });
    el.querySelector('#cm-cancel').addEventListener('click', function () { closeModal(el); });
    el.addEventListener('click', function (e) { if (e.target === el) closeModal(el); });
    return el;
  }
  function challengeTimeUp() {
    challengeStop(true);
    var froze = true;
    try { if (challengeHooks && typeof challengeHooks.freeze === 'function') froze = challengeHooks.freeze() !== false; } catch (e) { froze = true; }
    if (!froze) return;
    var el = ensureChallengeModal();
    openModal(el);
  }

  // ---- 초기 연결: 홈(#btn-backup · #btn-daily-cal) · 게임 툴바(#btn-cal · #btn-share · #btn-save-scene) 버튼 ----
  try {
    var btnBackup = document.getElementById('btn-backup');
    if (btnBackup) btnBackup.addEventListener('click', function () {
      var pop = document.getElementById('settingsPop'), sb = document.getElementById('btn-settings');
      if (pop) pop.hidden = true;
      if (sb) sb.setAttribute('aria-expanded', 'false');
      openBackupModal();
    });
    var btnCalHome = document.getElementById('btn-daily-cal');
    if (btnCalHome) btnCalHome.addEventListener('click', function () { openDailyCal(null); });
    var btnCalGame = document.getElementById('btn-cal');
    if (btnCalGame) btnCalGame.addEventListener('click', function () { openDailyCal(null); });
    var btnShare = document.getElementById('btn-share');
    if (btnShare) btnShare.addEventListener('click', function () {
      var info = null;
      try { info = typeof shareInfoProvider === 'function' ? shareInfoProvider() : null; } catch (eS) { info = null; }
      if (info) shareGameLink(info);
    });
    var btnShareNum = document.getElementById('btn-share-num');
    if (btnShareNum) btnShareNum.addEventListener('click', function () {
      var info = null;
      try { info = typeof shareInfoProvider === 'function' ? shareInfoProvider() : null; } catch (eS2) { info = null; }
      if (info) shareSeedNumber(info);
    });
    var btnShareKakao = document.getElementById('btn-share-kakao');
    if (btnShareKakao) btnShareKakao.addEventListener('click', function () {
      var info = null;
      try { info = typeof shareInfoProvider === 'function' ? shareInfoProvider() : null; } catch (eS3) { info = null; }
      if (info) shareToKakao(info);
    });
    var btnSaveScene = document.getElementById('btn-save-scene');
    if (btnSaveScene) btnSaveScene.addEventListener('click', saveSceneNow);
    var btnBadgeOpen = document.getElementById('btn-badge-open');
    if (btnBadgeOpen) btnBadgeOpen.addEventListener('click', function () {
      var pop = document.getElementById('settingsPop'), sb = document.getElementById('btn-settings');
      if (pop) pop.hidden = true;
      if (sb) sb.setAttribute('aria-expanded', 'false');
      openBadgeModal();
    });
    var btnBadgesStats = document.getElementById('btn-badges-stats');
    if (btnBadgesStats) btnBadgesStats.addEventListener('click', openBadgeModal);
    var btnHomeBadges = document.getElementById('homeBadges');
    if (btnHomeBadges) btnHomeBadges.addEventListener('click', openBadgeModal);
    var btnHomeTier = document.getElementById('homeTier');
    if (btnHomeTier) btnHomeTier.addEventListener('click', openBadgeModal);
  } catch (eBind) { /* noop */ }

  // 초기 적용: 큰 글씨 모드 · 테이블 테마 · 카드 뒷면 · 4색 카드 · 엄지 조작 바 · 챌린지 UI
  try { applyBigFont(); document.documentElement.dataset.tableTheme = tableTheme(); applyCardBack(); } catch (e) { /* noop */ }
  try { applyViewOptions(); } catch (eVo) { /* noop */ }
  try { applyFourColor(); applyThumbBar(); buildThumbBar(); buildLandscapeChips(); } catch (eFc) { /* noop */ }
  try { if (!(typeof TUT !== 'undefined' && TUT.active)) checkUnlocks({ silent: true }); } catch (eUnl0) { /* noop */ }
  try { if (!(typeof TUT !== 'undefined' && TUT.active)) checkBackupNudge(); } catch (eNudge) { /* noop */ }
  window.addEventListener('md:brain-changed', function () { try { renderGameStats(); } catch (eBr0) { /* noop */ } });
  window.addEventListener('md:unlocks-changed', function () { try { syncSettingsUI(); } catch (eUn0) { /* noop */ } });
  try { applyMobileToolbarLayout(); } catch (eMt) { /* noop */ }
  try { applyChallengeUI(); if (challengeTimerOn() && document.body && document.body.dataset && document.body.dataset.tab === 'play') challengeStart(); } catch (eCh0) { /* noop */ }
  // 게임 페이지 전적 블록 첫 렌더 + 뒤로 가기 복귀 시 갱신 (+ 백업 복원·기록 변경 시 즉시 갱신)
  try { renderGameStats(); } catch (eGs) { /* noop */ }
  window.addEventListener('pageshow', function () { try { renderGameStats(); } catch (eGs2) { /* noop */ } });
  window.addEventListener('md:stats-restored', function () { try { renderGameStats(); } catch (eGs3) { /* noop */ } });
  window.addEventListener('md:stats-changed', function () { try { renderGameStats(); } catch (eGs4) { /* noop */ } });
  // 설정 팝오버가 있는 페이지에서 자동 연결 (defer 스크립트: DOM 준비 완료)
  try { if (document.getElementById('btn-settings')) initGameSettings(); } catch (e2) { /* noop */ }

  // ---- 모바일 가로 몰입 뷰(landscape · 높이 ≤ 540px) 감지 ----
  //  · 데스크톱·태블릿의 큰 화면(height > 540)에는 영향 없음.
  function landscapeCompactOn() {
    try { return !!(window.matchMedia && window.matchMedia('(orientation: landscape) and (max-height: 540px)').matches); }
    catch (e) { return false; }
  }
  // 모바일 가로 회전: 뷰포트가 갱신된 뒤 각 게임의 resize 핸들러를 다시 태워 레이아웃을 재계산합니다.
  window.addEventListener('orientationchange', function () {
    setTimeout(function () { try { window.dispatchEvent(new Event('resize')); } catch (e) { /* noop */ } }, 120);
    setTimeout(function () { try { window.dispatchEvent(new Event('resize')); } catch (e2) { /* noop */ } }, 420);
  });

  // =======================================================================
  // 2026-12-24f · 🎓 배우기 — 게임판 위 실전 인터랙티브 튜토리얼 엔진
  //  · 각 게임 JS 가 MD.tutorial.register(def) 로 등록한다.
  //    def  = { game, steps:[...], mount(), enter(), exit(), restart(), playReal() }
  //    step = { final?, what, why, targets(): el|selector[], done(), enter(), allow(el,kind),
  //             probe(el,kind), onProbe(el,kind), wrong, targetLabel, key(e) }
  //  · 강조된 대상만 게임으로 전달하고 그 밖을 누르면 친절한 안내만 띄운다(튜토리얼 판 보호).
  //  · 튜토리얼 중에는 게임의 자동 저장(persistSave)을 각 게임이 MD.tutorial.active() 로 막는다.
  // =======================================================================
  var TUT = { def: null, active: false, idx: 0, done: false, card: null, obs: null, hl: [], timers: [], wrongAt: 0, fbHide: 0, lastKeyMsg: '', hlSig: '', browse: false, actAt: 0, swipeAt: 0 };

  function tutStep() { return (TUT.def && TUT.def.steps) ? TUT.def.steps[TUT.idx] : null; }
  function tutIsActive() { return !!TUT.active; }

  // 20261226a · 초보자 눈높이 개편 보조
  //  · phase(): 두 단계로 누르는 단계(고르기 → 놓을 곳)에서 지금이 1단계인지 2단계인지 알려 줍니다.
  //  · pointer: 반짝이는 대상 옆에 붙는 말풍선 문구(없으면 ‘여기를 누르세요’).
  //  · tag: 안내 카드 첫머리에 붙는 짧은 행동 이름(탭하기 · 짝 맞추기 · 방향 선택 등).
  function tutStageOf(st) {
    if (!st || typeof st.phase !== 'function') return 0;
    try { return st.phase() || 0; } catch (e) { return 0; }
  }
  function tutPointerLabel(st) {
    if (!st) return '';
    if (typeof st.pointer === 'function') { try { return st.pointer() || ''; } catch (e) { return ''; } }
    if (typeof st.pointer === 'string') return st.pointer;
    return '';
  }
  function tutJosa(word, withB, withoutB) {
    var s = String(word == null ? '' : word).replace(/\s+$/, '');
    if (!s) return withB;
    var ch = s.charCodeAt(s.length - 1);
    if (ch < 0xAC00 || ch > 0xD7A3) return withB;
    return ((ch - 0xAC00) % 28) ? withB : withoutB;
  }

  function tutClearTimers() {
    for (var i = 0; i < TUT.timers.length; i++) { try { clearTimeout(TUT.timers[i]); } catch (e) {} }
    TUT.timers = [];
  }
  function tutLater(fn, ms) {
    var id = setTimeout(function () {
      for (var i = 0; i < TUT.timers.length; i++) if (TUT.timers[i] === id) { TUT.timers.splice(i, 1); break; }
      try { fn(); } catch (e) {}
    }, ms);
    TUT.timers.push(id);
    return id;
  }

  // 현재 단계가 강조할 요소 목록 (각 단계의 targets() 재평가)
  function tutEls() {
    var st = tutStep();
    if (!st || st.final || !st.targets) return [];
    var out = [];
    try {
      var t = st.targets();
      if (!t) return [];
      if (Object.prototype.toString.call(t) !== '[object Array]') t = [t];
      for (var i = 0; i < t.length; i++) {
        var it = t[i];
        if (!it) continue;
        if (typeof it === 'string') {
          var q = document.querySelectorAll(it);
          for (var k = 0; k < q.length; k++) out.push(q[k]);
        } else if (it.nodeType === 1) out.push(it);
      }
    } catch (e) { return []; }
    return out;
  }
  function tutInEls(el, list) {
    for (var i = 0; i < list.length; i++) if (list[i] === el || (list[i].contains && list[i].contains(el))) return true;
    return false;
  }
  function tutClearHighlight() {
    var stale = document.querySelectorAll('.tut-target');
    for (var i = 0; i < stale.length; i++) { stale[i].classList.remove('tut-target'); stale[i].classList.remove('tut-stage-2'); }
    TUT.hl = [];
    TUT.hlSig = '';
    tutHidePointer();
  }

  // 20261226a · ‘여기를 누르세요’ 말풍선 — 반짝이는 대상 바로 위(공간이 없으면 아래)에 붙습니다.
  var TUT_PTR = null;
  function tutPointerEl() {
    if (TUT_PTR && TUT_PTR.parentNode) return TUT_PTR;
    TUT_PTR = document.getElementById('tutPointer');
    if (!TUT_PTR) {
      TUT_PTR = document.createElement('div');
      TUT_PTR.id = 'tutPointer';
      TUT_PTR.className = 'tut-pointer';
      TUT_PTR.setAttribute('aria-hidden', 'true');
      document.body.appendChild(TUT_PTR);
    }
    return TUT_PTR;
  }
  function tutHidePointer() {
    var p = TUT_PTR || document.getElementById('tutPointer');
    if (p) p.classList.remove('on', 'stage-2', 'below');
  }
  function tutUpdatePointer() {
    if (!TUT.active || TUT.done) { tutHidePointer(); return; }
    var st = tutStep();
    if (!st || st.final || !TUT.hl.length) { tutHidePointer(); return; }
    var el = TUT.hl[0];
    var r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) { tutHidePointer(); return; }
    var vw = window.innerWidth, vh = window.innerHeight;
    if (r.bottom < 0 || r.top > vh) { tutHidePointer(); return; }
    var p = tutPointerEl();
    var stg = tutStageOf(st);
    p.textContent = tutPointerLabel(st) || '여기를 누르세요';
    p.classList.toggle('stage-2', stg === 2);
    p.classList.add('on');
    var pw = p.offsetWidth, ph = p.offsetHeight;
    var hdrHead = 0;
    try { var hd = document.querySelector('.site-header'); if (hd) { var hr = hd.getBoundingClientRect(); if (hr.height > 0) hdrHead = Math.min(hr.height, Math.max(0, hr.bottom)); } } catch (e) {}
    var hdr = hdrHead, cardBottom = 0;
    if (TUT.card) {
      try {
        var cr = TUT.card.getBoundingClientRect();
        if (cr.height > 0 && cr.bottom > hdr) { hdr = Math.max(hdr, Math.min(cr.bottom, vh)); cardBottom = Math.min(cr.bottom, vh); }
      } catch (eC) {}
    }
    var minTop = hdr + 6;
    var left = r.left + r.width / 2 - pw / 2;
    left = Math.max(6, Math.min(left, vw - pw - 6));
    var top = r.top - ph - 12;
    var below = false;
    if (top < minTop) {
      // 20261226b(2) · 대상이 안내 카드보다 위(툴바·숫자 패드 등)에 있으면 말풍선을 대상 위에 띄워
      // 카드를 가리지 않게 합니다. 위에도 자리가 없을 때만 대상 아래로 둡니다.
      var upTop = r.top - ph - 8;
      if (cardBottom > 0 && r.bottom <= cardBottom + 2 && upTop >= hdrHead + 4) { top = upTop; below = false; }
      else { top = r.bottom + 12; below = true; }
    }
    if (top + ph > vh - 4) {
      var up = r.top - ph - 12;
      if (up >= minTop) { top = up; below = false; }
      else { top = Math.max(minTop, vh - ph - 4); }
    }
    p.classList.toggle('below', below);
    p.style.left = Math.round(left) + 'px';
    p.style.top = Math.round(top) + 'px';
    var tip = r.left + r.width / 2 - left;
    p.style.setProperty('--ptr-x', Math.round(Math.max(12, Math.min(pw - 12, tip))) + 'px');
  }

  // 20261226a · 대상이 화면 밖(아래 접힘)에 있으면 안내 카드 밑 안전 영역 가운데로 부드럽게 스크롤해 옵니다.
  function tutEnsureVisible() {
    if (!TUT.active || TUT.done || !TUT.hl.length) return;
    var el = TUT.hl[0];
    var r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    var hdr = 0;
    try { var hd = document.querySelector('.site-header'); if (hd) { var hr = hd.getBoundingClientRect(); hdr = Math.max(0, Math.min(hr.height, hr.bottom)); } } catch (e) {}
    var card = TUT.card ? TUT.card.getBoundingClientRect() : null;
    var topLimit = hdr + 8;
    if (card && card.height > 0) topLimit = Math.max(topLimit, card.bottom + 10);
    var bottomLimit = window.innerHeight - 10;
    try {
      var tb = document.getElementById('thumbBar');
      if (tb && getComputedStyle(tb).display !== 'none') { var tr = tb.getBoundingClientRect(); if (tr.height > 0 && tr.top > 0) bottomLimit = Math.min(bottomLimit, tr.top - 10); }
    } catch (e2) {}
    var avail = bottomLimit - topLimit;
    if (avail < 80) { topLimit = hdr + 8; avail = bottomLimit - topLimit; }
    if (r.top >= topLimit && r.bottom <= bottomLimit) return;
    var want = (r.height <= avail) ? (topLimit + (avail - r.height) / 2) : topLimit;
    var dy = r.top - want;
    var maxY = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    var targetY = Math.max(0, Math.min(maxY, window.scrollY + dy));
    if (Math.abs(targetY - window.scrollY) < 4) return;
    try { window.scrollTo({ top: targetY, behavior: 'smooth' }); } catch (e3) { window.scrollTo(0, targetY); }
    tutLater(tutUpdatePointer, 70); tutLater(tutUpdatePointer, 220); tutLater(tutUpdatePointer, 420); tutLater(tutUpdatePointer, 700);
  }
  function tutHlSignature(st) {
    var out = [];
    for (var i = 0; i < TUT.hl.length; i++) out.push(TUT.hl[i].id || TUT.hl[i].className || TUT.hl[i].tagName);
    return (st ? (st.what || '') : '') + '|' + tutStageOf(st) + '|' + tutPointerLabel(st) + '|' + out.join(',');
  }
  function tutHighlight() {
    if (!TUT.active) return;
    tutClearHighlight();
    if (TUT.done) { tutHidePointer(); return; }
    var st = tutStep();
    var want = tutEls();
    var stage = tutStageOf(st);
    for (var i = 0; i < want.length; i++) {
      want[i].classList.add('tut-target');
      if (stage === 2) want[i].classList.add('tut-stage-2');
      TUT.hl.push(want[i]);
    }
    tutUpdatePointer();
    var sig = tutHlSignature(st);
    if (sig !== TUT.hlSig) { TUT.hlSig = sig; tutEnsureVisible(); }
  }
  try {
    var tutPtrRaf = 0;
    window.addEventListener('scroll', function () {
      if (!TUT.active || tutPtrRaf) return;
      tutPtrRaf = requestAnimationFrame(function () { tutPtrRaf = 0; tutUpdatePointer(); });
    }, { passive: true });
    window.addEventListener('resize', function () { if (TUT.active) tutUpdatePointer(); });
  } catch (eTutPtr) { /* noop */ }

  function tutSetFeedback(msg, shake) {
    var fb = document.getElementById('tutFeedback');
    if (!fb) return;
    if (TUT.fbHide) { clearTimeout(TUT.fbHide); TUT.fbHide = 0; }
    fb.textContent = msg || '';
    fb.classList.toggle('on', !!msg);
    var card = TUT.card;
    if (card && shake) {
      card.classList.remove('tut-shake');
      void card.offsetWidth;
      card.classList.add('tut-shake');
      setTimeout(function () { if (card) card.classList.remove('tut-shake'); }, 420);
    }
    if (msg && !shake) {
      TUT.fbHide = setTimeout(function () { TUT.fbHide = 0; var f = document.getElementById('tutFeedback'); if (f) { f.textContent = ''; f.classList.remove('on'); } }, 3200);
    }
  }

  function tutWrong(el, kind) {
    var now = Date.now();
    if (now - TUT.wrongAt < 160) return;
    TUT.wrongAt = now;
    var st = tutStep();
    var msg = '';
    if (st) {
      if (typeof st.wrong === 'function') { try { msg = st.wrong(el, kind) || ''; } catch (e) { msg = ''; } }
      else if (st.wrong) msg = st.wrong;
    }
    if (!msg) {
      var tgt = (st && st.targets) ? tutEls() : [];
      var inBoard = false;
      try { var m = TUT.def && TUT.def.mount ? TUT.def.mount() : null; inBoard = !!(m && el && m.contains && m.contains(el)); } catch (e) { inBoard = false; }
      var lab = (st && st.targetLabel) || '곳';
      if (el && el.closest && el.closest('.game-toolbar, .game-bar, .thumb-bar, #thumbBar, .status-line')) {
        msg = '지금은 안내 카드와 반짝이는 곳만 누를 수 있어요. 그만 보려면 [배우기 종료]를 눌러 주세요.';
      } else if (!inBoard) {
        msg = '지금은 반짝이는 ' + lab + '만 눌러 보세요!';
      } else {
        msg = '지금은 반짝이는 ' + lab + tutJosa(lab, '을', '를') + ' 먼저 눌러 보세요!';
      }
    }
    tutSetFeedback(msg, true);
    // 강조 대상을 한 번 더 콕 보여줍니다.
    var tg = tutEls();
    for (var i = 0; i < tg.length; i++) {
      tg[i].classList.remove('tut-nudge');
      void tg[i].offsetWidth;
      tg[i].classList.add('tut-nudge');
      (function (node) { setTimeout(function () { if (node) node.classList.remove('tut-nudge'); }, 620); })(tg[i]);
    }
  }

  // 오작동 방지 가드: 단계에서 허용하지 않은 클릭은 게임에 전달되지 않게 막는다.
  function tutGuard(e) {
    if (!TUT.active) return;
    // 20261226c · 스와이프로 안내 카드를 끌어 옮긴 직후 따라오는 클릭이 게임판으로 새지 않게 잠깐 막습니다.
    //  (설명 박스 안의 버튼 클릭은 그대로 통과시켜 ‘배우기 종료’ 같은 버튼이 바로 동작합니다.)
    if ((e.type === 'click' || e.type === 'dblclick') && TUT.swipeAt && Date.now() - TUT.swipeAt < 400) {
      var swT = e.target;
      if (!(swT && swT.closest && swT.closest('#tutCard'))) {
        if (e.cancelable) e.preventDefault();
        if (e.stopImmediatePropagation) e.stopImmediatePropagation();
        e.stopPropagation();
        return;
      }
    }
    var t = e.target;
    if (t && t.closest && (t.closest('#tutCard') || t.closest('#btn-learn'))) return;
    var kind = e.type;
    if (TUT.done) {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      e.stopPropagation();
      return;
    }
    var st = tutStep();
    var hasAllow = !!(st && typeof st.allow === 'function');
    var allowed = false;
    if (hasAllow) { try { allowed = !!st.allow(t, kind); } catch (eA) { allowed = false; } }
    var tg = tutEls();
    if (!hasAllow && t && tutInEls(t, tg)) allowed = true;
    if (allowed) {
      TUT.actAt = Date.now();   // 20261226c · 직접 해낸 단계는 스와이프로 살펴보던 중이어도 다음으로 넘어갑니다.
      // probe(허용하되 정답은 아닌 체험 대상) 클릭이면 단계에 알려 준다.
      var isTg = t && tutInEls(t, tg);
      if (!isTg && st && st.onProbe) { try { st.onProbe(t, kind); } catch (eP) {} }
      tutScheduleCheck();
      return;
    }
    if (st && st.probe) {
      var isProbe = false;
      try { isProbe = !!st.probe(t, kind); } catch (eQ) { isProbe = false; }
      if (isProbe) {
        try { if (st.onProbe) st.onProbe(t, kind); } catch (eR) {}
        tutScheduleCheck();
        return;
      }
    }
    e.preventDefault();
    if (e.stopImmediatePropagation) e.stopImmediatePropagation();
    e.stopPropagation();
    tutWrong(t, kind);
  }

  function tutKeyGuard(e) {
    if (!TUT.active || TUT.done) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target;
    if (t && t.closest && t.closest('#tutCard')) return;
    var st = tutStep();
    var k = e.key;
    var gameKey = (k >= '1' && k <= '9') || k === 'Backspace' || k === 'Delete' || k === '0' || k === 'n' || k === 'N' || k === 'Enter';
    if (!gameKey) return;
    var ok = false;
    try { ok = !!(st && st.key && st.key(e)); } catch (eK) { ok = false; }
    if (ok) { TUT.actAt = Date.now(); tutScheduleCheck(); return; }
    e.preventDefault();
    if (e.stopImmediatePropagation) e.stopImmediatePropagation();
    e.stopPropagation();
    tutWrong(null, 'key');
  }

  function tutScheduleCheck() {
    if (!TUT.active) return;
    tutLater(tutCheck, 30);
    tutLater(tutCheck, 160);
    tutLater(tutCheck, 480);
    tutLater(tutCheck, 1100);
  }

  function tutCheck() {
    if (!TUT.active || TUT.done) return;
    var st = tutStep();
    if (!st || st.final) return;
    var ok = false;
    try { ok = !!(st.done && st.done()); } catch (e) { ok = false; }
    if (!ok) { tutHighlight(); return; }
    // 20261226c · 스와이프로 옮겨 본 단계는 사용자가 반짝이는 곳을 직접 눌러 해냈을 때만 다음 단계로 넘어갑니다.
    if (TUT.browse) {
      if (Date.now() - (TUT.actAt || 0) > 4000) { tutHighlight(); return; }
      TUT.browse = false;
    }
    TUT.actAt = 0;
    try { if (st.onDone) st.onDone(); } catch (e2) {}
    tutAdvance();
  }

  function tutAdvance() {
    var steps = TUT.def.steps;
    TUT.browse = false; TUT.actAt = 0;
    if (TUT.idx + 1 < steps.length) TUT.idx++;
    var nx = steps[TUT.idx];
    tutSetFeedback('', false);
    if (!nx || nx.final) { TUT.done = true; tutClearHighlight(); tutPaint(); return; }
    tutEnterStep();
  }

  // ---- 20261226c · 배우기 안내 카드 좌우 드래그(스와이프)로 이전·다음 단계 ----
  //  · 왼쪽으로 40px 이상(가로 이동이 세로 이동의 1.3배 초과) 밀면 다음 단계, 오른쪽으로 밀면 이전 단계.
  //  · 첫 단계에서 오른쪽(이전) / 마지막(완료 화면 포함)에서 왼쪽(다음)은 조용히 그대로 둡니다.
  //  · 스와이프로 옮겨 본 단계는 자동으로 넘기지 않고(살펴보기), 그 단계를 직접 해내거나 다시 밀 때까지 머무릅니다.
  function tutSwipeMove(idx) {
    if (!TUT.active || !TUT.def || !TUT.def.steps) return false;
    var steps = TUT.def.steps, last = steps.length - 1;
    if (idx < 0 || idx > last) return false;
    var st = steps[idx];
    var isDoneView = !st || !!st.final;
    if (idx === TUT.idx && (!!TUT.done === isDoneView)) return false;
    TUT.idx = idx;
    TUT.browse = true; TUT.actAt = 0; TUT.hlSig = '';
    tutSetFeedback('', false);
    if (isDoneView) { TUT.done = true; tutClearHighlight(); tutPaint(); return true; }
    TUT.done = false;
    tutEnterStep();
    return true;
  }
  function tutSwipeNext() { return TUT.active ? tutSwipeMove(TUT.idx + 1) : false; }
  function tutSwipePrev() { return TUT.active ? tutSwipeMove(TUT.idx - 1) : false; }
  function tutBindSwipe(card) {
    var drag = null;
    function isControl(t) { return !!(t && t.closest && t.closest('button, a, input, select, textarea, label, [role="button"]')); }
    function endDrag(e, cancel) {
      if (!drag) return;
      if (e && e.pointerId !== undefined && e.pointerId !== drag.id) return;
      var d = drag; drag = null;
      card.classList.remove('tut-swiping');
      if (cancel || !TUT.active) return;
      var dx = (e ? e.clientX : d.x) - d.sx, dy = (e ? e.clientY : d.y) - d.sy;
      if (Math.abs(dx) < 40 || Math.abs(dx) <= Math.abs(dy) * 1.3) return;
      TUT.swipeAt = Date.now();
      try { var sel = window.getSelection && window.getSelection(); if (sel && sel.removeAllRanges) sel.removeAllRanges(); } catch (eS) { /* noop */ }
      if (dx <= -40) tutSwipeNext(); else tutSwipePrev();
    }
    card.addEventListener('pointerdown', function (e) {
      if (!TUT.active || drag) return;
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      if (isControl(e.target)) return;               // 설명 박스 안 버튼·링킬은 기존 클릭·탭 그대로
      drag = { id: e.pointerId, sx: e.clientX, sy: e.clientY, x: e.clientX, y: e.clientY, horiz: false };
      try { if (card.setPointerCapture) card.setPointerCapture(e.pointerId); } catch (eC) { /* noop */ }
    });
    card.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerId !== drag.id) return;
      var dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
      if (!drag.horiz && Math.abs(dx) >= 10 && Math.abs(dx) > Math.abs(dy) * 1.3) { drag.horiz = true; card.classList.add('tut-swiping'); }
      if (drag.horiz && e.cancelable) e.preventDefault();   // 가로로 잡힌 뒤에는 텍스트 선택 없이 드래그만
      drag.x = e.clientX; drag.y = e.clientY;
    }, { passive: false });
    card.addEventListener('pointerup', function (e) { endDrag(e, false); });
    card.addEventListener('pointercancel', function (e) { endDrag(e, true); });
    card.addEventListener('selectstart', function (e) { if (drag) e.preventDefault(); });
    card.addEventListener('dragstart', function (e) { e.preventDefault(); });
  }

  function tutEnterStep() {
    var st = tutStep();
    if (!st) return;
    if (st.enter) { try { st.enter(); } catch (e) {} }
    tutClearHighlight();
    if (TUT.done || st.final) { tutPaint(); return; }
    tutHighlight();
    tutPaint();
    tutScheduleCheck();
  }

  function tutPaint() {
    if (!TUT.card) return;
    var steps = TUT.def.steps || [];
    var total = steps.length;
    var st = steps[TUT.idx] || {};
    var cCount = document.getElementById('tutCount');
    var cDots = document.getElementById('tutDots');
    var cMain = document.getElementById('tutMain');
    var cDone = document.getElementById('tutDone');
    var cWhat = document.getElementById('tutWhat');
    var cWhy = document.getElementById('tutWhy');
    var cTag = document.getElementById('tutTag');
    if (cCount) cCount.textContent = TUT.done ? '완료' : ((TUT.idx + 1) + ' / ' + total + '단계');
    if (cTag) {
      if (!TUT.done && st && st.tag) { cTag.textContent = st.tag; cTag.hidden = false; }
      else { cTag.textContent = ''; cTag.hidden = true; }
    }
    if (cDots) {
      var dh = '';
      for (var i = 0; i < total; i++) {
        var cls = (i < TUT.idx || TUT.done) ? 'on' : '';
        if (i === TUT.idx && !TUT.done) cls += ' cur';
        dh += '<i class="' + cls + '"></i>';
      }
      cDots.innerHTML = dh;
    }
    if (TUT.done) {
      if (cMain) cMain.hidden = true;
      if (cDone) cDone.hidden = false;
      var dt = document.getElementById('tutDoneText');
      if (dt) dt.textContent = (steps[total - 1] && steps[total - 1].doneText) || '이제 실제 게임판에서 한 판 시작해 볼까요?';
      TUT.card.classList.add('is-done');
    } else {
      if (cMain) cMain.hidden = false;
      if (cDone) cDone.hidden = true;
      if (cWhat) cWhat.textContent = st.what || '';
      if (cWhy) cWhy.textContent = st.why || '';
      TUT.card.classList.remove('is-done');
    }
  }

  function tutSyncLearnBtn() {
    var b = document.getElementById('btn-learn');
    if (b) {
      var lab = b.querySelector('.tb-learn-label');
      if (lab) lab.textContent = TUT.active ? '배우기 종료' : '배우기';
      b.classList.toggle('on', !!TUT.active);
      b.setAttribute('aria-pressed', TUT.active ? 'true' : 'false');
    }
    if (document.body) document.body.classList.toggle('tut-active', !!TUT.active);
  }

  function tutEnsureCard() {
    if (TUT.card) return TUT.card;
    var host = document.querySelector('.play-section .wrap') || document.querySelector('.play-section') || document.body;
    var el = document.createElement('div');
    el.id = 'tutCard';
    el.className = 'tut-card';
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', '배우기 안내');
    el.innerHTML =
      '<div class="tut-head">' +
        '<span class="tut-badge">' + icon('learn', 15) + ' 배우기</span>' +
        '<span class="tut-count" id="tutCount">1 / 5</span>' +
        '<span class="tut-dots" id="tutDots" aria-hidden="true"></span>' +
        '<button type="button" class="tut-exit" id="tutExit">' + icon('close', 13) + '<span>배우기 종료</span></button>' +
      '</div>' +
      '<div class="tut-main" id="tutMain">' +
        '<p class="tut-what"><span class="tut-tag" id="tutTag" hidden></span><span id="tutWhat"></span></p>' +
        '<p class="tut-why" id="tutWhy"></p>' +
      '</div>' +
      '<p class="tut-feedback" id="tutFeedback" aria-live="polite"></p>' +
      '<div class="tut-done" id="tutDone" hidden>' +
        '<p class="tut-done-title">' + icon('trophy', 17) + '<span>기본 규칙을 모두 익혔어요!</span></p>' +
        '<p class="tut-done-text" id="tutDoneText"></p>' +
        '<div class="tut-actions">' +
          '<button type="button" class="btn primary small" id="tutPlay">' + icon('play', 14) + '<span>실전 한 판 바로 시작</span></button>' +
          '<button type="button" class="btn small" id="tutAgain">' + icon('refresh', 14) + '<span>처음부터 다시 배우기</span></button>' +
          '<button type="button" class="btn small ghost" id="tutClose">닫기</button>' +
        '</div>' +
      '</div>' +
      '<p class="tut-swipe" id="tutSwipeHint">' + icon('prev', 11) + icon('next', 11) + '<span>좌우로 밀어 이전 · 다음 단계</span></p>';
    var anchor = null;
    try {
      var m = TUT.def && TUT.def.mount ? TUT.def.mount() : null;
      if (m && host.contains(m)) {
        var n = m;
        while (n.parentElement && n.parentElement !== host) n = n.parentElement;
        if (n.parentElement === host) anchor = n;
      }
    } catch (e) { anchor = null; }
    if (anchor && anchor.parentNode === host) host.insertBefore(el, anchor);
    else host.insertBefore(el, host.firstChild);
    TUT.card = el;
    el.querySelector('#tutExit').addEventListener('click', function () { tutStop(); });
    el.querySelector('#tutClose').addEventListener('click', function () { tutStop(); });
    el.querySelector('#tutAgain').addEventListener('click', function () { tutRestart(); });
    el.querySelector('#tutPlay').addEventListener('click', function () { tutPlayReal(); });
    tutBindSwipe(el);   // 20261226c · 안내 카드 좌우 드래그(스와이프)로 이전·다음 단계
    return el;
  }

  // 2026-12-24g · PC(>720px)에서 단계가 바뀌어도 안내 카드 높이가 변하지 않도록,
  //  모든 단계(+오답 안내 한 줄·완료 화면)의 높이를 미리 재어 카드 min-height 로 고정합니다.
  //  → 배우기 중 게임판이 위아래로 밀리지 않습니다. (모바일 ≤720px 는 그대로)
  function tutStabilizeHeight() {
    var card = TUT.card;
    if (!card || !TUT.def || !TUT.def.steps) return;
    try {
      if (!window.matchMedia || !window.matchMedia('(min-width: 721px)').matches) { card.style.minHeight = ''; return; }
    } catch (e) { return; }
    var steps = TUT.def.steps || [];
    var cMain = document.getElementById('tutMain'), cDone = document.getElementById('tutDone');
    var cWhat = document.getElementById('tutWhat'), cWhy = document.getElementById('tutWhy');
    var cCount = document.getElementById('tutCount'), cDoneText = document.getElementById('tutDoneText');
    var cTag = document.getElementById('tutTag');
    var fb = document.getElementById('tutFeedback');
    if (!cMain || !cDone || !cWhat || !cWhy || !fb) return;
    var before = { pWhat: cWhat.textContent, pWhy: cWhy.textContent, pCount: cCount ? cCount.textContent : '',
                   pDoneText: cDoneText ? cDoneText.textContent : '', pFb: fb.textContent, pFbOn: fb.classList.contains('on'),
                   pTag: cTag ? cTag.textContent : '', pTagHidden: cTag ? cTag.hidden : true,
                   mainHidden: cMain.hidden, doneHidden: cDone.hidden };
    card.style.minHeight = '';
    var maxH = 0;
    function measure() { var h = card.getBoundingClientRect().height; if (h > maxH) maxH = h; }
    cDone.hidden = true; cMain.hidden = false; fb.textContent = ''; fb.classList.remove('on');
    for (var i = 0; i < steps.length; i++) {
      var st = steps[i];
      if (!st || st.final) continue;
      cWhat.textContent = st.what || '';
      cWhy.textContent = st.why || '';
      if (cTag) { if (st.tag) { cTag.textContent = st.tag; cTag.hidden = false; } else { cTag.textContent = ''; cTag.hidden = true; } }
      measure();
      fb.textContent = '지금은 안내 카드와 반짝이는 곳만 누를 수 있어요. 그만 보려면 [배우기 종료]를 눌러 주세요.'; fb.classList.add('on');
      measure();
    }
    fb.textContent = ''; fb.classList.remove('on');
    cMain.hidden = true; cDone.hidden = false;
    if (cTag) { cTag.textContent = ''; cTag.hidden = true; }
    if (cCount) cCount.textContent = '완료';
    if (cDoneText) cDoneText.textContent = (steps[steps.length - 1] && steps[steps.length - 1].doneText) || '이제 실제 게임판에서 한 판 시작해 볼까요?';
    measure();
    cWhat.textContent = before.pWhat; cWhy.textContent = before.pWhy;
    if (cCount) cCount.textContent = before.pCount;
    if (cDoneText) cDoneText.textContent = before.pDoneText;
    if (cTag) { cTag.textContent = before.pTag; cTag.hidden = before.pTagHidden; }
    fb.textContent = before.pFb; fb.classList.toggle('on', before.pFbOn);
    cMain.hidden = before.mainHidden; cDone.hidden = before.doneHidden;
    card.style.minHeight = Math.ceil(maxH) + 'px';
  }

  function tutStart() {
    if (!TUT.def) return false;
    if (TUT.active) return true;
    TUT.active = true; TUT.idx = 0; TUT.done = false; TUT.wrongAt = 0; TUT.hlSig = '';
    TUT.browse = false; TUT.actAt = 0; TUT.swipeAt = 0;
    try { TUT.def.enter(); } catch (e) { /* noop */ }
    tutEnsureCard();
    tutSyncLearnBtn();
    var m = null;
    try { m = TUT.def.mount(); } catch (e2) { m = null; }
    if (m && window.MutationObserver) {
      try {
        TUT.obs = new MutationObserver(function () {
          if (!TUT.active) return;
          tutHighlight();
          tutScheduleCheck();
        });
        TUT.obs.observe(m, { childList: true, subtree: true });
      } catch (e3) { TUT.obs = null; }
    }
    var st = tutStep();
    if (st && st.final) { TUT.done = true; tutPaint(); }
    else tutEnterStep();
    tutStabilizeHeight();
    // 높이 고정 뒤 카드 높이가 바꿔 안전 영역을 다시 재어 스크롤합니다.
    tutLater(tutEnsureVisible, 40);
    tutLater(tutUpdatePointer, 60);
    tutScheduleCheck();
    return true;
  }

  function tutStop() {
    if (!TUT.active) return false;
    if (TUT.obs) { try { TUT.obs.disconnect(); } catch (e) {} TUT.obs = null; }
    tutClearTimers();
    if (TUT.fbHide) { clearTimeout(TUT.fbHide); TUT.fbHide = 0; }
    TUT.active = false; TUT.done = false; TUT.idx = 0; TUT.hlSig = '';
    TUT.browse = false; TUT.actAt = 0; TUT.swipeAt = 0;
    tutClearHighlight();
    try { TUT.def.exit(); } catch (e2) {}
    if (TUT.card && TUT.card.parentNode) TUT.card.parentNode.removeChild(TUT.card);
    TUT.card = null;
    tutSyncLearnBtn();
    return true;
  }

  function tutRestart() {
    if (!TUT.active) return false;
    TUT.idx = 0; TUT.done = false; TUT.hlSig = '';
    TUT.browse = false; TUT.actAt = 0; TUT.swipeAt = 0;
    tutClearTimers();
    tutSetFeedback('', false);
    try { TUT.def.restart(); } catch (e) {}
    var st = tutStep();
    if (st && st.final) { TUT.done = true; tutPaint(); }
    else tutEnterStep();
    tutScheduleCheck();
    return true;
  }

  function tutPlayReal() {
    if (!TUT.active) return false;
    var fn = TUT.def && TUT.def.playReal;
    tutStop();
    try { if (fn) fn(); } catch (e) {}
    return true;
  }

  function tutToggle() {
    if (TUT.active) return tutStop();
    return tutStart();
  }

  function tutState() {
    var steps = (TUT.def && TUT.def.steps) || [];
    var st = steps[TUT.idx] || null;
    return {
      active: !!TUT.active, idx: TUT.idx, total: steps.length, done: !!TUT.done,
      final: !!(st && st.final), what: TUT.done ? '' : ((st && st.what) || ''),
      why: TUT.done ? '' : ((st && st.why) || ''),
      count: TUT.done ? '완료' : ((TUT.idx + 1) + ' / ' + steps.length + '단계'),
      tag: (st && !TUT.done && st.tag) || '',
      stage: tutStageOf(st),
      pointer: (!TUT.done && st && !st.final) ? (tutPointerLabel(st) || '여기를 누르세요') : '',
      targets: tutEls().length,
      card: !!TUT.card
    };
  }

  function tutRegister(def) { TUT.def = def || null; return true; }

  // 문서 전체 캡처 단계 가드 (게임 핸들러보다 먼저 실행)
  try {
    document.addEventListener('pointerdown', tutGuard, true);
    document.addEventListener('click', tutGuard, true);
    document.addEventListener('contextmenu', tutGuard, true);
    document.addEventListener('dblclick', tutGuard, true);
    document.addEventListener('keydown', tutKeyGuard, true);
  } catch (eTutBind) { /* noop */ }

  // =========================================================================
  // 20261225h · ⚡ 실시간 페이스 비교 — 진행 시간을 '이 게임 내 최고 기록'과 견줘 상태 줄에 표시
  //  · 모든 게임에 공통 적용(게임 JS 수정 없이 #stat-time · .status-line · #gameStats 만 읽습니다)
  // =========================================================================
  function parseClockText(txt) {
    var m = /^(\d+):(\d{1,2})(?::(\d{1,2}))?$/.exec(String(txt == null ? '' : txt).trim());
    if (!m) return null;
    if (m[3] != null) return (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]);
    return (+m[1]) * 60 + (+m[2]);
  }
  function paceBestTime() {
    var box = document.getElementById('gameStats');
    if (!box) return null;
    var game = box.getAttribute('data-game-stats');
    var s = getStats();
    var modes = (s.byMode && s.byMode[game]) || {};
    var best = null;
    for (var mk in modes) {
      var bt = modes[mk] && modes[mk].bestTime;
      if (typeof bt === 'number' && isFinite(bt) && (best === null || bt < best)) best = bt;
    }
    return { game: game, best: best };
  }
  function updatePace() {
    try {
      var elTime = document.getElementById('stat-time');
      var line = document.querySelector('.status-line');
      if (!elTime || !line) return;
      var chip = document.getElementById('paceChip');
      if (!chip) {
        chip = document.createElement('span');
        chip.id = 'paceChip';
        chip.className = 'pace-chip';
        chip.hidden = true;
        chip.setAttribute('role', 'status');
        line.appendChild(chip);
      }
      if (tutIsActive() || isEnded()) { chip.hidden = true; return; }
      var pb = paceBestTime();
      if (!pb || pb.best == null) { chip.hidden = true; return; }
      var el = parseClockText(elTime.textContent);
      if (el == null || el < 3) { chip.hidden = true; return; }
      var d = Math.round(pb.best) - el; // 양수 = 내 최고 기록보다 빠른 페이스
      chip.hidden = false;
      chip.classList.toggle('ahead', d > 0);
      chip.classList.toggle('behind', d < 0);
      var txt;
      if (d > 0) txt = '내 최고보다 ' + fmtDelta(d) + ' 빠른 페이스!';
      else if (d < 0) txt = '내 최고보다 ' + fmtDelta(-d) + ' 느림';
      else txt = '내 최고 기록과 같은 페이스';
      chip.innerHTML = icon('bolt', 12) + '<span>' + escHtml(txt) + '</span>';
      chip.title = '이 게임 내 최고 기록 ' + fmtTime(pb.best) + ' 기준 (' + (d > 0 ? d + '초 앞섬' : d < 0 ? (-d) + '초 뒤처짐' : '동일') + ')';
      chip.dataset.game = pb.game || '';
      chip.dataset.ahead = d > 0 ? '1' : '0';
    } catch (e) { /* noop */ }
  }
  try { if (typeof setInterval === 'function') setInterval(updatePace, 500); } catch (ePaceInit) { /* noop */ }

  window.MD = {
    SUITS: SUITS, RANK: RANK, GAME_NAMES: GAME_NAMES,
    landscapeCompact: landscapeCompactOn,
    bigFontOn: bigFontOn, setBigFont: setBigFont,
    tableTheme: tableTheme, setTableTheme: setTableTheme, TABLE_THEMES: TABLE_THEMES,
    ambientMode: ambientModeName, ambientActive: ambientActive, setAmbient: setAmbient,
    hintBubble: hintBubble, hideHintBubble: hideHintBubble,
    hintFlow: hintFlow, hintNext: hintNext, hintStep: hintStepNow, cancelHintFlow: cancelHintFlow,
    GEN_VERSION: GEN_VERSION, queryParams: queryParams, qStr: qStr, qInt: qInt,
    buildGameUrl: buildGameUrl, shareTextFor: shareTextFor, shareGameLink: shareGameLink,
    seedShareText: seedShareText, shareToKakao: shareToKakao, shareSeedNumber: shareSeedNumber, webShareAvailable: webShareAvailable, shareWithApp: shareWithApp,
    setShareInfo: setShareInfo, setSceneProvider: setSceneProvider, shareQuery: shareQuery, gamePageFile: gamePageFile,
    getScenes: getScenes, saveScene: saveScene, removeScene: removeScene, getScene: getScene, sceneUrl: sceneUrl, takeSceneFromQuery: takeSceneFromQuery,
    getProgressMap: getProgressMap, saveProgressNow: saveProgressNow, touchProgress: touchProgress, flushProgress: flushProgress, clearProgress: clearProgress,
    saveSceneNow: saveSceneNow,
    cardKo: function (c) { return SUITS[c.s].name + ' ' + RANK[c.r]; },
    suitSVG: suitSVG, suitSymbol: suitSymbol, isRed: isRed, cardName: cardName, cardText: cardText,
    makeDeck: makeDeck, mulberry32: mulberry32, hashStr: hashStr, shuffle: shuffle,
    dateKey: dateKey, prevDateKey: prevDateKey, dateLabel: dateLabel,
    dailyNumber: dailyNumber, dailySeedInt: dailySeedInt,
    get: get, set: set, getStats: getStats, recordWin: recordWin, recordLose: recordLose,
    resetStreak: resetStreak, getRecent: getRecent, isDailyDone: isDailyDone,
    clearedSeeds: clearedSeeds, markClearedSeed: markClearedSeed, seedWasCleared: seedWasCleared, freshSeed: freshSeed, shouldOpenDaily: shouldOpenDaily,
    GAME_IDS: GAME_IDS, GAME_MODES: GAME_MODES, LEGACY_MODE: LEGACY_MODE, normalizeMode: normalizeMode,
    renderGameStats: renderGameStats,
    fmtTime: fmtTime, commaNum: commaNum, calcScore: calcScore,
    toast: toast, showOverlay: showOverlay, hideOverlay: hideOverlay,
    josa: josa, josaWord: function (w, kind) { return String(w == null ? '' : w) + josa(w, kind); },
    bigBoardOn: bigBoardOn, setBigBoard: setBigBoard, zoomPct: zoomPct, setZoomPct: setZoomPct, zoomStep: zoomStep, zoomFactor: zoomFactor, ZOOM_LEVELS: ZOOM_LEVELS,
    leftHandOn: leftHandOn, setLeftHand: setLeftHand, applyViewOptions: applyViewOptions,
    toggleFullscreen: toggleFullscreen, fullscreenOn: fullscreenOn,
    // 도파민 업그레이드 (2026-12-24e)
    comboFx: comboFx, floatBadge: floatBadge, playComboSound: playComboSound, comboNote: comboNote,
    nextChain: nextChain, resetChain: resetChain, autoFoundComboFx: autoFoundComboFx, vibrate: vibrate,
    centerOfEl: centerOfEl, centerOfSelector: centerOfSelector, bestSummary: bestSummary, fmtDelta: fmtDelta,
    getSoundLog: getSoundLog, clearSoundLog: function () { soundLog.length = 0; },
    BADGES: BADGES, badgeDef: badgeDef, getBadges: getBadgeMap, hasBadge: hasBadge, awardBadge: awardBadge, earnedBadgeCount: earnedBadgeCount,
    openBadgeModal: openBadgeModal, renderBadgeModal: renderBadgeModal, summarizeBadges: earnedIn,
    getStreakData: getStreakData, currentStreak: currentStreak, bestStreak: bestStreak, streakDoneToday: streakDoneToday, markStreak: markStreak,
    challengeNoHint: challengeNoHint, challengeTimerOn: challengeTimerOn, hintBlocked: hintBlocked,
    setChallengeNoHint: setChallengeNoHint, setChallengeTimer: setChallengeTimer, setChallengeHooks: setChallengeHooks,
    applyChallengeUI: applyChallengeUI, challengeStart: challengeStart, challengeStop: challengeStop,
    challengeRemaining: challengeRemaining, challengeSkip: challengeSkip, CHALLENGE_LIMIT: CHALLENGE_LIMIT,
    createCardEl: createCardEl, calcCardWidth: calcCardWidth, calcLandscapeCardWidth: calcLandscapeCardWidth,
    cardHeadH: cardHeadH, cardHeadFactor: cardHeadFactor, landscapeHeadH: landscapeHeadH,
    mountLandscapeChips: mountLandscapeChips,
    autoFoundOn: autoFoundOn, setAutoFound: setAutoFound, autoCompleteOn: autoCompleteOn, setAutoComplete: setAutoComplete,
    isMobileLike: isMobileLike, oneTapOn: oneTapOn, bindOneTapToggle: bindOneTapToggle,
    showGhost: showGhost, moveGhost: moveGhost, removeGhost: removeGhost,
    prepareDropZones: prepareDropZones, hoverDropZone: hoverDropZone,
    clearDropZones: clearDropZones, setDropHover: setDropHover,
    closestEl: closestEl,
    captureRects: captureRects, playFlip: playFlip, pileUnderlay: pileUnderlay, prefersReducedMotion: prefersReducedMotion,
    FLIP_MS: FLIP_MS, FLIP_EASE: FLIP_EASE, AUTO_STEP_MS: AUTO_STEP_MS, FLIP_REVEAL_MS: FLIP_REVEAL_MS,
    sound: playSound, soundEnabled: soundEnabled, bindSoundToggle: bindSoundToggle,
    icon: icon, iconLabelHtml: iconLabelHtml, ICON_PATHS: ICON_PATHS, EMOJI_ICON_MAP: EMOJI_ICON_MAP,
    celebrate: celebrate, confetti: confetti, stopCelebrate: stopCelebrate, fxActive: fxActive,
    markEnded: markEnded, clearEnded: clearEnded, isEnded: isEnded, hideEndBanner: hideEndBanner, showEndBanner: showEndBanner,
    endModalButtons: endModalButtons, cancelEnd: cancelEnd,
    openReview: openReview, closeReview: closeReview, isReviewOpen: isReviewOpen, setReviewStep: setReviewStep,
    cardBoardHeight: cardBoardHeight, cardFanFloor: cardFanFloor,
    // 1단계 기능
    fourColorOn: fourColorOn, setFourColor: setFourColor,
    thumbbarOn: thumbbarOn, applyThumbBar: applyThumbBar,
    applyMobileToolbarLayout: applyMobileToolbarLayout,
    setRestartGuard: setRestartGuard,
    copyText: copyText,
    buildBackupCode: buildBackupCode, parseBackupCode: parseBackupCode, mergeStats: mergeStats,
    openBackupModal: openBackupModal, summarizeStats: summarizeStats,
    dailyFromQuery: dailyFromQuery, dailyTag: dailyTag, dailyUrl: dailyUrl,
    dailyShareText: dailyShareText, shareDaily: shareDaily,
    openDailyCal: openDailyCal, DAILY_GAMES: DAILY_GAMES,
    // 2026-12-24f · 🎓 배우기 실전 튜토리얼
    tutorial: { register: tutRegister, start: tutStart, stop: tutStop, restart: tutRestart, playReal: tutPlayReal, toggle: tutToggle, active: tutIsActive, state: tutState, sync: function () { if (TUT.active) { tutHighlight(); tutScheduleCheck(); } } },
    // 20261225h · 도파민 보상 4종 + 백업 파일(.json) 통합
    brainInfo: brainInfo, getBrain: getBrain, addBrainXp: addBrainXp, BRAIN_TIERS: BRAIN_TIERS,
    getUnlocked: getUnlocked, checkUnlocks: checkUnlocks, unlockProgress: unlockProgress, unlockTextFor: unlockTextFor, unlockedFor: unlockedFor,
    THEME_UNLOCK: THEME_UNLOCK, BACK_UNLOCK: BACK_UNLOCK, TABLE_THEME_LABEL: TABLE_THEME_LABEL,
    CARD_BACKS: CARD_BACKS, CARD_BACK_LABEL: CARD_BACK_LABEL, cardBack: cardBack, setCardBack: setCardBack, applyCardBack: applyCardBack,
    overtakeInfo: overtakeInfo, overtakeFx: overtakeFx,
    getGallery: getGalleryMap, galleryCount: galleryCount, recordGalleryEntry: recordGalleryEntry, mergeGallery: mergeGallery, GALLERY_TOTAL: GALLERY_TOTAL,
    buildBackupFileJson: buildBackupFileJson, parseBackupFileText: parseBackupFileText, downloadBackupFile: downloadBackupFile, backupFileName: backupFileName,
    updatePace: updatePace, parseClockText: parseClockText,
    openModal: openModal, closeModal: closeModal, wireModal: wireModal,
    UNLOCK_KEY: UNLOCK_KEY, GALLERY_KEY: GALLERY_KEY, BRAIN_KEY: BRAIN_KEY
  };
})();
