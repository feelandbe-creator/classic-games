// =========================================================================
// Hey, My Brain! — 노노그램 · 네모로직 (Nonogram)
//  · 행·열의 숫자 단서대로 칸을 칠해 숨은 픽셀 그림을 완성하는 논리 퍼즐.
//  · 입문 5×5(8종) · 보통 10×10(13종) · 어려움 15×15(8종) — 모두 직접 그린 도안이며
//    컴퓨터로 ‘유일 해답 + 줄 논리만으로 완성 가능’을 확인한 그림만 냅니다.
//  · 조작: 채우기 / X 표시(모바일 토글 · PC 우클릭) · 드래그 연속 칠하기 · 되돌리기 · 자동 저장.
//  · 완성된 줄의 숫자 단서는 자동으로 회색 처리되고, 완성하면 컬러 그림과 제목이 공개됩니다.
//  · 100% 자체 코드 · 외부 라이브러리/이미지 없음
// =========================================================================
(function () {
  'use strict';
  var MD = window.MD;
  if (!MD) return;

  var layoutEl = document.getElementById('ngLayout');
  var gridEl = document.getElementById('ngGrid');
  var wrapEl = document.getElementById('ngWrap');
  var topEl = document.getElementById('ngCluesTop');
  var leftEl = document.getElementById('ngCluesLeft');
  var cardEl = document.getElementById('ngCard');
  var overlay = document.getElementById('overlay');
  var elMsg = document.getElementById('status-msg');
  var elMode = document.getElementById('stat-mode');
  var elTime = document.getElementById('stat-time');
  var elFilled = document.getElementById('stat-filled');
  var elWins = document.getElementById('stat-wins');
  var btnNew = document.getElementById('btn-new');
  var btnUndo = document.getElementById('btn-undo');
  var btnHint = document.getElementById('btn-hint');
  var btnDaily = document.getElementById('btn-daily');
  var btnCal = document.getElementById('btn-cal');
  var btnEasy = document.getElementById('btn-easy');
  var btnMedium = document.getElementById('btn-medium');
  var btnHard = document.getElementById('btn-hard');
  var btnFill = document.getElementById('btn-fill');
  var btnCross = document.getElementById('btn-cross');
  var btnXMode = document.getElementById('btn-xmode');
  var btnGallery = document.getElementById('btn-ng-gallery');
  var elGalleryCount = document.getElementById('ngGalleryCount');
  if (!gridEl || !layoutEl) return;

  var SAVE_KEY = 'nonogram:save';
  var PREF_KEY = 'nonogram:mode';
  var MAX_HISTORY = 200;

  // -----------------------------------------------------------------------
  // 1) 도안 은행 — 100% 자체 제작 픽셀 그림(모두 유일 해답 + 줄 논리 풀이 가능)
  //    · 20261226d · 보통(10×10) 무늬 14~90 (77개) 추가 → 데일리 90일분 이상(tools/build_nonogram_daily.py 로 생성·줄 논리 완주 검증)
  // -----------------------------------------------------------------------
  var RAW_BANK = {
  easy: [
    { name: '하트', desc: '두근두근 하트', c1: '#e2405a', c2: '#ff7a8a', art: '.#.#./#####/#####/.###./..#..' },
    { name: '십자가', desc: '반짝이는 십자가', c1: '#2f8f5b', c2: '#5cc38e', art: '..#../..#../#####/..#../..#..' },
    { name: '나무', desc: '작은 소나무', c1: '#2e8b57', c2: '#5fc182', art: '..#../.###./#####/..#../..#..' },
    { name: '집', desc: '포근한 집', c1: '#c96a32', c2: '#e89a62', art: '..#../.###./#####/#.#.#/#.#.#' },
    { name: '별', desc: '반짝이는 별', c1: '#e0a800', c2: '#ffd54a', art: '..#../#####/.###./#####/..#..' },
    { name: '화살표', desc: '하늘로 쏜 화살', c1: '#2563eb', c2: '#6ea0ff', art: '..#../.###./#.#.#/..#../..#..' },
    { name: '왕관', desc: '반짝이는 왕관', c1: '#d4a017', c2: '#f6cf55', art: '#.#.#/#####/#####/.###./.....' },
    { name: '편지', desc: '손편지', c1: '#3b82f6', c2: '#86b6ff', art: '#...#/#####/#####/#####/#####' },
  ],
  medium: [
    { name: '하트', desc: '커다란 하트', c1: '#e2405a', c2: '#ff7a8a', art: '.##....##./####..####/##########/##########/##########/.########./..######../...####.../....##..../..........' },
    { name: '우산', desc: '비 오는 날의 우산', c1: '#7c5cd6', c2: '#b09bf0', art: '....##..../...####.../##########/##########/##########/....##..../....##..../....##..../....##..../....##....' },
    { name: '배', desc: '돛단배', c1: '#2d7dd2', c2: '#74b3f0', art: '....#...../...#....../##########/.########./..######../...####.../....##..../....##..../........../..........' },
    { name: '나무', desc: '우뚝 선 나무', c1: '#2e8b57', c2: '#5fc182', art: '....##..../...####.../...####.../..######../.########./##########/....##..../....##..../....##..../....##....' },
    { name: '물고기', desc: '헤엄치는 물고기', c1: '#1f8ac0', c2: '#6cc4ea', art: '........../....####../..#######./.#########/##.#######/.#########/..#######./....####../........../..........' },
    { name: '버섯', desc: '빨간 버섯', c1: '#d6455d', c2: '#ff8a9c', art: '...####.../.########./##########/#.##..##.#/##########/...####.../...####.../...####.../..######../..........' },
    { name: '집', desc: '창문 두 개 달린 집', c1: '#c96a32', c2: '#e89a62', art: '....##..../...####.../..######../.########./##########/..######../..#.##.#../..#.##.#../..#.##.#../..######..' },
    { name: '달', desc: '초승달', c1: '#eab308', c2: '#fde047', art: '...####.../..#####.../.######.../.#####..../.#####..../.#####..../.######.../..#####.../...####.../..........' },
    { name: '사과', desc: '빨간 사과', c1: '#dc2626', c2: '#f87171', art: '...####.../..######../.########./.########./##########/##########/.########./..######../...####.../....##....' },
    { name: '꽃', desc: '활짝 핀 꽃', c1: '#e0569b', c2: '#ff9ccb', art: '....##..../...####.../.##.##.##./..######../##########/##########/..######../.##.##.##./...####.../....##....' },
    { name: '음표', desc: '콩나물 음표', c1: '#6d28d9', c2: '#a78bfa', art: '....#####./....#####./....#####./....##.##./....##..../....##..../....##..../..####..../.#####..../..###.....' },
    { name: '열쇠', desc: '황금 열쇠', c1: '#b8860b', c2: '#f0c24b', art: '..###...../.#####..../.#####..../..###...../...##...../...##...../...######./...##..##./...######./..........' },
    { name: '물음표', desc: '궁금한 물음표', c1: '#0ea5e9', c2: '#7dd3fc', art: '..######../.##....##./........##/......####/....####../....##..../........../....##..../....##..../..........' },
    { name: '무늬 14', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '#.######.#/#.##.#.#.#/#.######.#/........../#.######.#/........../#.######.#/#.#.#.##.#/#.##.#.#.#/#.######.#' },
    { name: '무늬 15', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '####.#.#.#/........../####.#.#.#/........../####.#.#.#/#.##.#.#.#/##.#.#.#.#/####.#.#.#/##.#.#.#.#/####.#.#.#' },
    { name: '무늬 16', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '#.######.#/........../#.######.#/#.#.##.#.#/#.##.###.#/#.####.#.#/#.#.#.##.#/#.######.#/........../#.######.#' },
    { name: '무늬 17', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '#.#.####.#/........../#.#.####.#/#.#.#.##.#/#.#.####.#/........../#.#.####.#/#.#.##.#.#/#.#.#.##.#/#.#.####.#' },
    { name: '무늬 18', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '#.#####.##/........../#.#####.##/#.#####.##/#.#####.##/#.#####.##/........../#.#####.##/........../#.#####.##' },
    { name: '무늬 19', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '#.#.####.#/#.#.####.#/#.#.####.#/#.#.#.##.#/#.#.####.#/........../#.#.####.#/........../#.#.####.#/#.#.####.#' },
    { name: '무늬 20', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '#.####.#.#/........../#.####.#.#/#.#.##.#.#/#.####.#.#/#.##.#.#.#/#.####.#.#/#.####.#.#/........../#.####.#.#' },
    { name: '무늬 21', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '####.#.#.#/........../####.#.#.#/#.##.#.#.#/####.#.#.#/##.#.#.#.#/####.#.#.#/........../####.#.#.#/####.#.#.#' },
    { name: '무늬 22', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '#.#.######/........../#.#.######/........../#.#.######/#.#.##.###/#.#.#.##.#/#.#.######/........../#.#.######' },
    { name: '무늬 23', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '####.#.#.#/........../####.#.#.#/####.#.#.#/####.#.#.#/####.#.#.#/........../####.#.#.#/####.#.#.#/####.#.#.#' },
    { name: '무늬 24', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '######.#.#/#.#.##.#.#/##.#.#.#.#/######.#.#/........../######.#.#/##.#.#.#.#/######.#.#/........../######.#.#' },
    { name: '무늬 25', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '#.######.#/#.##.#.#.#/#.######.#/........../#.######.#/#.##.#.#.#/#.#.#.##.#/#.######.#/........../#.######.#' },
    { name: '무늬 26', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '##.###.###/........../##.###.###/##.###.###/##.#.#.#.#/##.###.###/........../##.###.###/........../##.###.###' },
    { name: '무늬 27', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '####.#.#.#/........../####.#.#.#/####.#.#.#/##.#.#.#.#/#.##.#.#.#/####.#.#.#/####.#.#.#/........../####.#.#.#' },
    { name: '무늬 28', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '##.#.#.#.#/##.#.#.#.#/##.#.#.#.#/##.#.#.#.#/........../##.#.#.#.#/##.#.#.#.#/##.#.#.#.#/##.#.#.#.#/##.#.#.#.#' },
    { name: '무늬 29', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '##.##.####/##.##.####/##.##.####/........../##.##.####/##.##.####/........../##.##.####/........../##.##.####' },
    { name: '무늬 30', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '##.#######/........../##.#######/........../##.#######/........../##.#######/##.#######/........../##.#######' },
    { name: '무늬 31', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '#####.#.##/........../#####.#.##/#.#.#.#.##/#####.#.##/........../#####.#.##/#.###.#.##/##.##.#.##/#####.#.##' },
    { name: '무늬 32', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '######.#.#/........../######.#.#/........../######.#.#/##.#.#.#.#/#.#.##.#.#/######.#.#/#.##.#.#.#/######.#.#' },
    { name: '무늬 33', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '####.##.##/........../####.##.##/#.##.##.##/####.##.##/........../####.##.##/####.##.##/........../####.##.##' },
    { name: '무늬 34', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '####.#.#.#/##.#.#.#.#/#.##.#.#.#/####.#.#.#/........../####.#.#.#/........../####.#.#.#/##.#.#.#.#/####.#.#.#' },
    { name: '무늬 35', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '#.########/#.#.#.####/#.##.#.#.#/#.########/........../#.########/........../#.########/........../#.########' },
    { name: '무늬 36', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '##.##.##.#/##.##.##.#/##.##.##.#/##.##.##.#/##.##.##.#/##.##.##.#/........../##.##.##.#/........../##.##.##.#' },
    { name: '무늬 37', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '####.###.#/........../####.###.#/####.###.#/####.###.#/........../####.###.#/........../####.###.#/####.###.#' },
    { name: '무늬 38', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '#.###.#.##/#.###.#.##/........../#.###.#.##/#.###.#.##/........../#.###.#.##/#.###.#.##/#.###.#.##/#.###.#.##' },
    { name: '무늬 39', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '####.###.#/####.###.#/####.###.#/........../####.###.#/####.###.#/........../####.###.#/........../####.###.#' },
    { name: '무늬 40', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '#.####.#.#/#.##.#.#.#/#.####.#.#/........../#.####.#.#/........../#.####.#.#/#.#.##.#.#/#.####.#.#/#.####.#.#' },
    { name: '무늬 41', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '##.#.##.##/........../##.#.##.##/........../##.#.##.##/##.#.##.##/##.#.##.##/##.#.##.##/##.#.##.##/##.#.##.##' },
    { name: '무늬 42', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '#.###.####/........../#.###.####/........../#.###.####/........../#.###.####/#.###.####/#.#.#.##.#/#.###.####' },
    { name: '무늬 43', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '#.#.####.#/........../#.#.####.#/#.#.##.#.#/#.#.####.#/........../#.#.####.#/#.#.##.#.#/#.#.####.#/#.#.####.#' },
    { name: '무늬 44', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '#.#.######/........../#.#.######/........../#.#.######/#.#.###.##/#.#.####.#/#.#.#.#.##/#.#.##.#.#/#.#.######' },
    { name: '무늬 45', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '####.#.#.#/##.#.#.#.#/#.##.#.#.#/##.#.#.#.#/#.##.#.#.#/####.#.#.#/........../####.#.#.#/........../####.#.#.#' },
    { name: '무늬 46', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '######.#.#/##.#.#.#.#/#.####.#.#/##.#.#.#.#/#.####.#.#/######.#.#/........../######.#.#/........../######.#.#' },
    { name: '무늬 47', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '#.#.####.#/#.#.##.#.#/#.#.####.#/........../#.#.####.#/........../#.#.####.#/#.#.####.#/#.#.####.#/#.#.####.#' },
    { name: '무늬 48', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '####.#.#.#/........../####.#.#.#/####.#.#.#/#.##.#.#.#/####.#.#.#/#.##.#.#.#/####.#.#.#/........../####.#.#.#' },
    { name: '무늬 49', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '#.#.######/#.#.#.#.##/#.#.######/........../#.#.######/#.#.##.#.#/#.#.#.#.##/#.#.######/........../#.#.######' },
    { name: '무늬 50', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '#.#.####.#/#.#.####.#/#.#.##.#.#/#.#.#.##.#/#.#.####.#/........../#.#.####.#/#.#.####.#/........../#.#.####.#' },
    { name: '무늬 51', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '###.#.#.##/###.#.#.##/#.#.#.#.##/###.#.#.##/###.#.#.##/###.#.#.##/........../###.#.#.##/........../###.#.#.##' },
    { name: '무늬 52', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '#.##.#.###/#.##.#.###/#.##.#.#.#/#.##.#.###/#.##.#.#.#/#.##.#.###/........../#.##.#.###/........../#.##.#.###' },
    { name: '무늬 53', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '##.#.#.###/........../##.#.#.###/##.#.#.#.#/##.#.#.###/##.#.#.###/##.#.#.###/........../##.#.#.###/##.#.#.###' },
    { name: '무늬 54', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '#.######.#/#.##.#.#.#/#.###.##.#/#.#.##.#.#/#.###.##.#/#.######.#/........../#.######.#/........../#.######.#' },
    { name: '무늬 55', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '##.##.####/........../##.##.####/##.##.####/........../##.##.####/##.##.####/........../##.##.####/##.##.####' },
    { name: '무늬 56', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '#.#####.##/........../#.#####.##/........../#.#####.##/#.##.##.##/#.###.#.##/#.#####.##/........../#.#####.##' },
    { name: '무늬 57', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '##.###.#.#/........../##.###.#.#/##.#.#.#.#/##.###.#.#/........../##.###.#.#/##.###.#.#/##.###.#.#/##.###.#.#' },
    { name: '무늬 58', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '#.####.#.#/........../#.####.#.#/#.####.#.#/#.#.##.#.#/#.##.#.#.#/#.#.##.#.#/#.##.#.#.#/#.#.##.#.#/#.####.#.#' },
    { name: '무늬 59', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '######.#.#/........../######.#.#/##.#.#.#.#/###.##.#.#/##.###.#.#/#.##.#.#.#/######.#.#/........../######.#.#' },
    { name: '무늬 60', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '#.######.#/#.######.#/#.###.##.#/#.######.#/........../#.######.#/........../#.######.#/........../#.######.#' },
    { name: '무늬 61', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '#.#.######/#.#.#.####/#.#.######/........../#.#.######/........../#.#.######/#.#.######/........../#.#.######' },
    { name: '무늬 62', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '###.#.####/###.#.#.##/#.#.#.##.#/###.#.####/........../###.#.####/........../###.#.####/........../###.#.####' },
    { name: '무늬 63', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '#.#.######/........../#.#.######/#.#.###.##/#.#.##.###/#.#.######/........../#.#.######/........../#.#.######' },
    { name: '무늬 64', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '#.#####.##/........../#.#####.##/........../#.#####.##/#.#.###.##/#.#####.##/........../#.#####.##/#.#####.##' },
    { name: '무늬 65', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '###.####.#/........../###.####.#/#.#.##.#.#/###.#.##.#/###.##.#.#/#.#.#.##.#/###.####.#/........../###.####.#' },
    { name: '무늬 66', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '##.#.#.###/........../##.#.#.###/........../##.#.#.###/##.#.#.#.#/##.#.#.###/##.#.#.#.#/##.#.#.###/##.#.#.###' },
    { name: '무늬 67', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '#.####.#.#/#.####.#.#/........../#.####.#.#/#.#.##.#.#/#.####.#.#/#.####.#.#/........../#.####.#.#/#.####.#.#' },
    { name: '무늬 68', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '#.#.######/#.#.##.#.#/#.#.###.##/#.#.##.#.#/#.#.#.####/#.#.######/........../#.#.######/........../#.#.######' },
    { name: '무늬 69', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '#.######.#/#.#.#.##.#/#.####.#.#/#.###.##.#/#.##.#.#.#/#.######.#/........../#.######.#/........../#.######.#' },
    { name: '무늬 70', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '###.#.####/........../###.#.####/#.#.#.##.#/###.#.#.##/###.#.##.#/#.#.#.#.##/###.#.####/........../###.#.####' },
    { name: '무늬 71', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '########.#/........../########.#/........../########.#/........../########.#/#.####.#.#/##.#####.#/########.#' },
    { name: '무늬 72', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '#####.##.#/........../#####.##.#/........../#####.##.#/##.##.##.#/#.#.#.##.#/#####.##.#/........../#####.##.#' },
    { name: '무늬 73', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '#.########/........../#.########/#.##.###.#/#.#.#.#.##/#.########/........../#.########/........../#.########' },
    { name: '무늬 74', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '#.###.#.##/#.#.#.#.##/#.###.#.##/........../#.###.#.##/#.###.#.##/#.###.#.##/........../#.###.#.##/#.###.#.##' },
    { name: '무늬 75', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '#.##.#####/........../#.##.#####/#.##.#####/#.##.#.###/#.##.#####/........../#.##.#####/........../#.##.#####' },
    { name: '무늬 76', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '######.#.#/........../######.#.#/######.#.#/###.##.#.#/######.#.#/........../######.#.#/........../######.#.#' },
    { name: '무늬 77', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '######.#.#/........../######.#.#/##.#.#.#.#/#.#.##.#.#/##.#.#.#.#/######.#.#/........../######.#.#/######.#.#' },
    { name: '무늬 78', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '#.####.#.#/........../#.####.#.#/#.##.#.#.#/#.#.##.#.#/#.##.#.#.#/#.####.#.#/#.#.##.#.#/#.##.#.#.#/#.####.#.#' },
    { name: '무늬 79', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#16a34a', c2: '#86efac', art: '#.####.###/#.#.##.#.#/#.##.#.###/#.#.##.#.#/#.##.#.###/#.####.###/........../#.####.###/........../#.####.###' },
    { name: '무늬 80', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0f766e', c2: '#5eead4', art: '#.#.####.#/........../#.#.####.#/#.#.##.#.#/#.#.#.##.#/#.#.####.#/#.#.##.#.#/#.#.#.##.#/#.#.##.#.#/#.#.####.#' },
    { name: '무늬 81', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#b45309', c2: '#fcd34d', art: '####.#.#.#/####.#.#.#/##.#.#.#.#/####.#.#.#/........../####.#.#.#/####.#.#.#/####.#.#.#/........../####.#.#.#' },
    { name: '무늬 82', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#4f46e5', c2: '#a5b4fc', art: '#####.##.#/#####.##.#/#.###.##.#/#####.##.#/........../#####.##.#/........../#####.##.#/........../#####.##.#' },
    { name: '무늬 83', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#be123c', c2: '#fda4af', art: '#.#.#.####/#.#.#.####/........../#.#.#.####/#.#.#.####/........../#.#.#.####/#.#.#.####/#.#.#.##.#/#.#.#.####' },
    { name: '무늬 84', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#475569', c2: '#cbd5e1', art: '###.####.#/###.####.#/###.##.#.#/###.####.#/........../###.####.#/........../###.####.#/........../###.####.#' },
    { name: '무늬 85', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#9333ea', c2: '#d8b4fe', art: '#.#.##.###/#.#.##.#.#/#.#.##.###/#.#.##.###/........../#.#.##.###/#.#.##.###/#.#.##.###/........../#.#.##.###' },
    { name: '무늬 86', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#2563eb', c2: '#7aa8ff', art: '#.##.#####/#.##.#####/#.##.#####/........../#.##.#####/........../#.##.#####/........../#.##.#####/#.##.#####' },
    { name: '무늬 87', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#0ea5e9', c2: '#7dd3fc', art: '#.##.#####/#.##.##.##/#.##.#####/#.##.#####/........../#.##.#####/........../#.##.#####/........../#.##.#####' },
    { name: '무늬 88', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#7c3aed', c2: '#c4b5fd', art: '###.####.#/###.####.#/........../###.####.#/........../###.####.#/........../###.####.#/###.#.##.#/###.####.#' },
    { name: '무늬 89', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#db2777', c2: '#f9a8d4', art: '#.######.#/#.###.##.#/#.#.####.#/#.##.#.#.#/#.#.#.##.#/#.######.#/........../#.######.#/........../#.######.#' },
    { name: '무늬 90', desc: '10×10 무늬 퍼즐 · 자유 무늬', c1: '#ea580c', c2: '#fdba74', art: '####.#.###/##.#.#.###/#.##.#.#.#/##.#.#.###/#.##.#.#.#/####.#.###/........../####.#.###/........../####.#.###' },
  ],
  hard: [
    { name: '로켓', desc: '하늘로 날아오르는 로켓', c1: '#ef4444', c2: '#fca5a5', art: '.......#......./......###....../......###....../.....#####...../.....#####...../....#######..../....##.#.##..../....#######..../....#######..../....#######..../.....#####...../....##.#.##..../....##...##..../...###...###.../..###.....###..' },
    { name: '여우', desc: '영리한 여우 얼굴', c1: '#e07a30', c2: '#ffb46b', art: '..#.........#../.###.......###./.####.....####./.#############./###############/###.#######.###/###.#######.###/###############/.#############./..###########../...####.####.../...#.##.##.#.../...#.##.##.#.../....##...##..../.....#...#.....' },
    { name: '고래', desc: '물을 뿜는 고래', c1: '#2563eb', c2: '#7aa8ff', art: '.............../....#####....../..#########..../.###########.../############.../###.#########../#############../.##.##########./..###########../...####.####.../....##....#..../.............../.............../.............../...............' },
    { name: '성', desc: '탑이 있는 성', c1: '#8b5cf6', c2: '#c4b5fd', art: '..#...#...#..../..##.##...##.../.#######.###.../.#############./###############/###..###...###./###############/#####...#######/###############/.#############./..##.#####.##../..##..###..##../..##..###..##../.###..###..###./...............' },
    { name: '나비', desc: '팔랑팔랑 나비', c1: '#ec4899', c2: '#f9a8d4', art: '.............../..#.........#../.###.......###./####.......####/.#############./..###########../...#########.../..###########../.#############./####.......####/.###.......###./..#.........#../.............../.............../...............' },
    { name: '집', desc: '지붕이 뾰족한 집', c1: '#c96a32', c2: '#e89a62', art: '.......#......./......###....../.....#####...../....#######..../...#########.../..###########../.#############./###############/..###.....###../..#.#.....#.#../..###.....###../..#.#.....#.#../..#.#.....#.#../.#############./...............' },
    { name: '안경', desc: '동그란 안경', c1: '#334155', c2: '#64748b', art: '.............../.............../..####...####../.##..##.##..##./.#....###....#./.#.....#####.#./.#....#..#....#/.######..######/.............../.............../.............../.............../.............../.............../...............' },
    { name: '별', desc: '커다란 별', c1: '#eab308', c2: '#fde047', art: '.......#......./......###....../.....#####...../.....#####...../###############/.#############./..###########../...####.####.../..####...####../..###.....###../.###.......###./..#.........#../.............../.............../...............' },
  ],
  };
  var BANK = { easy: [], medium: [], hard: [] };
  var SIZES = { easy: 5, medium: 10, hard: 15 };
  function runsOfLine(bits, n) {
    var out = [], run = 0;
    for (var i = 0; i < n; i++) {
      if (bits[i]) run++;
      else if (run) { out.push(run); run = 0; }
    }
    if (run) out.push(run);
    return out;
  }
  function buildPuzzle(sizeKey, def) {
    var n = SIZES[sizeKey];
    var rows = def.art.split('/');
    var sol = new Array(n * n).fill(0);
    for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) sol[r * n + c] = rows[r].charAt(c) === '#' ? 1 : 0;
    var rowClues = [], colClues = [];
    for (r = 0; r < n; r++) rowClues.push(runsOfLine(sol.slice(r * n, r * n + n), n));
    for (c = 0; c < n; c++) { var col = []; for (r = 0; r < n; r++) col.push(sol[r * n + c]); colClues.push(runsOfLine(col, n)); }
    return { sizeKey: sizeKey, n: n, name: def.name, desc: def.desc, c1: def.c1, c2: def.c2, sol: sol, rowClues: rowClues, colClues: colClues };
  }
  ['easy', 'medium', 'hard'].forEach(function (k) {
    RAW_BANK[k].forEach(function (def) { BANK[k].push(buildPuzzle(k, def)); });
  });

  // -----------------------------------------------------------------------
  // 2) 줄 후보(배치) 계산 — 힌트·단서 회색 처리에 씁니다.
  // -----------------------------------------------------------------------
  var PLACE_CACHE = {};
  function placements(n, clue) {
    var key = n + ':' + clue.join(',');
    if (PLACE_CACHE[key]) return PLACE_CACHE[key];
    var res = [];
    if (!clue.length) { res.push(0); PLACE_CACHE[key] = res; return res; }
    var k = clue.length;
    function rec(i, start, mask) {
      if (i === k) { res.push(mask); return; }
      var c = clue[i], rest = 0;
      for (var j = i; j < k; j++) rest += clue[j];
      var last = n - rest - (k - 1 - i);
      for (var p = start; p <= last; p++) {
        rec(i + 1, p + c + 1, mask | (((1 << c) - 1) << p));
      }
    }
    rec(0, 0, 0);
    PLACE_CACHE[key] = res;
    return res;
  }
  // 한 줄의 현재 상태(1=칠함, 2=X)에서 가능한 배치를 모두 만족하는 칸을 찾습니다.
  // 반환: { total, forcedFill:[i...], forcedEmpty:[i...], conflict:bool }
  function lineDeduce(n, clue, cells, base, stride) {
    var cand = placements(n, clue), i, j, k;
    var knownFill = 0, knownCross = 0;
    for (i = 0; i < n; i++) {
      var v = cells[base + i * stride];
      if (v === 1) knownFill |= 1 << i;
      else if (v === 2) knownCross |= 1 << i;
    }
    var union = 0, inter = (1 << n) - 1, cnt = 0;
    for (j = 0; j < cand.length; j++) {
      var pl = cand[j];
      if ((pl & knownFill) === knownFill && (pl & knownCross) === 0) { union |= pl; inter &= pl; cnt++; }
    }
    var forcedFill = [], forcedEmpty = [];
    if (cnt === 0) return { total: 0, forcedFill: forcedFill, forcedEmpty: forcedEmpty, conflict: true };
    for (i = 0; i < n; i++) {
      var isF = (inter >> i) & 1, canF = (union >> i) & 1;
      var cur = cells[base + i * stride];
      if (isF && cur !== 1) forcedFill.push(i);
      else if (!canF && cur !== 2) forcedEmpty.push(i);
    }
    return { total: cnt, forcedFill: forcedFill, forcedEmpty: forcedEmpty, conflict: false };
  }

  // -----------------------------------------------------------------------
  // 3) 상태 · 게임 시작 · 자동 저장
  // -----------------------------------------------------------------------
  var state = null;
  var history = [];
  var modePref = ['easy', 'medium', 'hard'].indexOf(MD.get(PREF_KEY, 'medium')) !== -1 ? MD.get(PREF_KEY, 'medium') : 'medium';
  var toolPref = 'fill';
  var justTimer = 0;

  function puzzleOf(st) { return BANK[st.sizeKey][st.puzzleIdx]; }
  function modeLabel(st) {
    if (!st) return '';
    if (st.daily) return (st.dailyKey && st.dailyKey !== MD.dateKey() ? MD.dateLabel(st.dailyKey) + ' 퍼즐' : '오늘의 퍼즐') + ' · 10×10';
    return { easy: '입문 5×5', medium: '보통 10×10', hard: '어려움 15×15' }[st.sizeKey] || '';
  }
  // 20261226d · 데일리(보통 10×10 뱅크 · 90개 이상) 선택 — 날짜 순번에 서로소 간격(step)을 곱해 돌리는 순환이라
  //   연속 90일이 서로 다른 도안입니다(기존 도안 id·순서는 그대로, 뱅크 끝에 무늬 14~90 추가).
  function gcdInt(a, b) { while (b) { var t = a % b; a = b; b = t; } return a; }
  function dailyPuzzleIdx(dk) {
    var n = BANK.medium.length;
    if (n <= 1) return 0;
    var dayNo = Math.floor(new Date(dk + 'T00:00:00Z').getTime() / 86400000);
    var step = 7;
    while (gcdInt(step, n) !== 1) step++;
    return (((dayNo * step + 11) % n) + n) % n;
  }
  function getElapsed() { return state ? (state.elapsed || 0) + (state._t0 ? (Date.now() - state._t0) / 1000 : 0) : 0; }
  function startTimer() { if (state && !state._t0 && !state.won && !state.over) state._t0 = Date.now(); }
  function stopTimer() { if (state) { state.elapsed = getElapsed(); state._t0 = null; } }
  function newSeed() {
    for (var i = 0; i < 40; i++) {
      var s = (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
      if (!MD.seedWasCleared('nonogram', s)) return s;
    }
    return (Math.floor(Math.random() * 0x7FFFFFFF) | 1) >>> 0;
  }
  function resetFx() {
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    MD.clearEnded();
  }
  function newGame(opts) {
    opts = opts || {};
    var sk = opts.mode === 'easy' || opts.mode === 'hard' || opts.mode === 'medium' ? opts.mode : modePref;
    var list = BANK[sk], n = SIZES[sk];
    var idx;
    if (opts.idx != null && list[opts.idx]) idx = opts.idx | 0;
    else if (opts.seed != null) idx = (((opts.seed | 0) - 1) % list.length + list.length) % list.length;
    else {
      idx = Math.floor(Math.random() * list.length);
      // 20261225h · 이미 완성한 도안(클리어한 시드)과 방금 푼 도안은 새 판에서 피합니다(재진입 중복 방지).
      for (var tr = 0; tr < 40 && list.length > 1 && (MD.seedWasCleared('nonogram', idx + 1) || (state && state.sizeKey === sk && state.puzzleIdx === idx)); tr++) {
        idx = (idx + 1 + Math.floor(Math.random() * (list.length - 1))) % list.length;
      }
    }
    resetFx();
    state = {
      mode: sk, sizeKey: sk, size: n, daily: false, dailyKey: null, puzzleIdx: idx,
      seed: idx + 1, cells: new Array(n * n).fill(0),
      moves: 0, elapsed: 0, _t0: null, won: false, over: false, done: false,
      tool: toolPref, hint: null, justPlaced: [], justDone: [], hintUsed: false
    };
    history = [];
    layout(); render();
    setMsg('행과 열의 숫자 단서대로 칸을 칠해 숨은 그림을 완성해 보세요. PC는 왼쪽 클릭 채우기 · 오른쪽 클릭 X 표시.');
    persistSave();
    MD.sound('deal');
  }
  function startDaily(dKey) {
    var dk = (typeof dKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dKey)) ? dKey : MD.dateKey();
    var idx = dailyPuzzleIdx(dk);
    resetFx();
    state = {
      mode: 'daily', sizeKey: 'medium', size: 10, daily: true, dailyKey: dk, puzzleIdx: idx,
      seed: (idx + 1) >>> 0, cells: new Array(100).fill(0),
      moves: 0, elapsed: 0, _t0: null, won: false, over: false, done: false,
      tool: toolPref, hint: null, justPlaced: [], justDone: [], hintUsed: false
    };
    history = [];
    layout(); render();
    setMsg((dk !== MD.dateKey() ? MD.dateLabel(dk) + ' ' : '') + '오늘의 퍼즐 — 날짜로 정해진 같은 10×10 그림을 완성해 보세요.');
    persistSave();
    MD.sound('deal');
  }
  function replaySame(overState) {
    if (!overState) return;
    if (overState.daily) startDaily(overState.dailyKey);
    else newGame({ mode: overState.sizeKey, idx: overState.puzzleIdx });
  }

  function serializeSave() {
    if (!state) return null;
    return {
      v: 1, mode: state.mode, sizeKey: state.sizeKey, size: state.size, daily: !!state.daily, dailyKey: state.dailyKey || null,
      puzzleIdx: state.puzzleIdx, seed: state.seed >>> 0, cells: state.cells.slice(),
      moves: state.moves, elapsed: Math.round(getElapsed() * 10) / 10, hintUsed: !!state.hintUsed,
      hist: history.slice(-60), savedAt: Date.now()
    };
  }
  function restoreFromSave(sv) {
    if (!sv || typeof sv !== 'object' || sv.won || sv.over) return false;
    // 20261226d · 오늘의 퍼즐(데일리) 저장 복원 — 저장된 daily·dailyKey 를 그대로 되살려, 같은 날 새로고침하면
    //   오늘의 퍼즐 모드가 유지되고 완성 시 오늘의 도전 기록(markDailyDone·배지·연속)이 반영됩니다.
    var isDaily = !!(sv.daily && typeof sv.dailyKey === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(sv.dailyKey));
    var sk = isDaily ? 'medium' : (sv.sizeKey === 'easy' || sv.sizeKey === 'hard' || sv.sizeKey === 'medium' ? sv.sizeKey : null);
    if (!sk) return false;
    var n = SIZES[sk], list = BANK[sk];
    var idx = sv.puzzleIdx | 0;
    if (isDaily && (idx < 0 || idx >= list.length)) idx = dailyPuzzleIdx(sv.dailyKey);
    if (idx < 0 || idx >= list.length) return false;
    if (!Array.isArray(sv.cells) || sv.cells.length !== n * n) return false;
    var cells = sv.cells.map(function (x) { var v = x | 0; return (v === 1 || v === 2) ? v : 0; });
    resetFx();
    var el = (typeof sv.elapsed === 'number' && sv.elapsed >= 0) ? sv.elapsed : 0;
    state = {
      mode: isDaily ? 'daily' : sk, sizeKey: sk, size: n, daily: isDaily, dailyKey: isDaily ? sv.dailyKey : null, puzzleIdx: idx, seed: (sv.seed >>> 0) || (idx + 1),
      cells: cells, moves: Math.max(0, sv.moves | 0), elapsed: el, _t0: el > 0 ? Date.now() : null,
      won: false, over: false, done: false, tool: toolPref, hint: null, justPlaced: [], justDone: [], hintUsed: !!sv.hintUsed
    };
    history = (Array.isArray(sv.hist) ? sv.hist : []).filter(function (sn) {
      return sn && Array.isArray(sn.cells) && sn.cells.length === n * n;
    }).slice(-MAX_HISTORY);
    layout(); render();
    return true;
  }
  function progressInfo() {
    if (!state || state.won || state.over) return null;
    var pz = puzzleOf(state);
    return { title: '노노그램', note: modeLabel(state) + ' · ' + MD.fmtTime(getElapsed()), state: null, _n: pz.name };
  }
  function persistSave() {
    if (MD.tutorial && MD.tutorial.active()) return;
    if (!state) return;
    if (state.won || state.over) { clearSave(); return; }
    try { window.localStorage.setItem('md:' + SAVE_KEY, JSON.stringify(serializeSave())); } catch (e) { /* noop */ }
    MD.saveProgressNow('nonogram', progressInfo());
  }
  function clearSave() {
    try { window.localStorage.removeItem('md:' + SAVE_KEY); } catch (e) { /* noop */ }
    MD.clearProgress('nonogram');
  }

  // -----------------------------------------------------------------------
  // 4) 칠하기 · X 표시 · 되돌리기
  // -----------------------------------------------------------------------
  function setMsg(t) { if (elMsg) elMsg.textContent = t; }
  function snapshot() { return { cells: state.cells.slice(), moves: state.moves, elapsed: getElapsed() }; }
  function pushHistory() { history.push(snapshot()); if (history.length > MAX_HISTORY) history.shift(); }
  function restoreSnapshot(sn) {
    state.cells = sn.cells.slice(); state.moves = sn.moves; state.elapsed = sn.elapsed || 0;
    state._t0 = null; state.won = false; state.over = false; state.done = false; state.hint = null;
    state.justPlaced = []; state.justDone = [];
  }
  function setTool(t) {
    toolPref = t === 'cross' ? 'cross' : 'fill';
    if (state) state.tool = toolPref;
    updateTools();
  }
  function updateTools() {
    var t = state ? state.tool : toolPref;
    if (btnFill) { btnFill.classList.toggle('on', t === 'fill'); btnFill.setAttribute('aria-pressed', t === 'fill' ? 'true' : 'false'); }
    if (btnCross) { btnCross.classList.toggle('on', t === 'cross'); btnCross.setAttribute('aria-pressed', t === 'cross' ? 'true' : 'false'); }
    if (btnXMode) btnXMode.setAttribute('aria-pressed', t === 'cross' ? 'true' : 'false');
  }

  // 셀 하나에 값을 적용(0 지우기 · 1 채우기 · 2 X). 바뀌면 true
  function applyCell(i, v, opts) {
    if (!state || state.won || state.over) return false;
    if (state.cells[i] === v) return false;
    state.cells[i] = v;
    state.moves++;
    startTimer();
    state.justPlaced.push(i);
    if (state.hint && state.hint.cells && state.hint.cells.indexOf(i) !== -1) {
      state.hint.cells = state.hint.cells.filter(function (x) { return x !== i; });
    }
    return true;
  }
  function afterChange(quiet) {
    if (!state) return;
    computeDoneLines();
    if (checkWin()) return;
    render();
    if (justTimer) clearTimeout(justTimer);
    justTimer = setTimeout(function () { justTimer = 0; if (state) { state.justPlaced = []; state.justDone = []; paintCells(); } }, 260);
    persistSave();
    if (!quiet) checkMistakes();
  }
  // 완성된 줄: 칠한 칸의 덩어리가 단서와 정확히 같으면 그 줄의 숫자를 회색 처리
  function computeDoneLines() {
    var pz = puzzleOf(state), n = pz.n, r, c;
    var doneRows = [], doneCols = [];
    for (r = 0; r < n; r++) {
      var row = [];
      for (c = 0; c < n; c++) row.push(state.cells[r * n + c] === 1 ? 1 : 0);
      var runs = runsOfLine(row, n);
      if (runs.join(',') === pz.rowClues[r].join(',')) doneRows.push(r);
    }
    for (c = 0; c < n; c++) {
      var col = [];
      for (r = 0; r < n; r++) col.push(state.cells[r * n + c] === 1 ? 1 : 0);
      var runs2 = runsOfLine(col, n);
      if (runs2.join(',') === pz.colClues[c].join(',')) doneCols.push(c);
    }
    state.doneRows = doneRows; state.doneCols = doneCols;
  }
  function checkWin() {
    if (!state || state.won) return false;
    var pz = puzzleOf(state), n = pz.n;
    for (var i = 0; i < n * n; i++) {
      var filled = state.cells[i] === 1 ? 1 : 0;
      if (filled !== pz.sol[i]) return false;
    }
    win();
    return true;
  }
  var lastMistakeToast = 0;
  function checkMistakes() {
    // 틀린 칸을 직접 알려 주지는 않지만, 단서와 맞지 않는 줄이 생기면 조용히 알려 줍니다.
    var pz = puzzleOf(state), n = pz.n, r, c;
    for (r = 0; r < n; r++) { if (lineDeduce(n, pz.rowClues[r], state.cells, r * n, 1).conflict) { mistakeHint('행'); return; } }
    for (c = 0; c < n; c++) { if (lineDeduce(n, pz.colClues[c], state.cells, c, n).conflict) { mistakeHint('열'); return; } }
  }
  function mistakeHint(kind) {
    var now = Date.now();
    if (now - lastMistakeToast < 1500) return;
    lastMistakeToast = now;
    setMsg(kind + ' 단서와 맞지 않는 칸이 있어요 — 되돌리기로 지우고 다시 확인해 보세요.');
  }

  function undo() {
    if (!state) return;
    if (state.won) { MD.toast('그림이 완성되었습니다 — 새 퍼즐에 도전해 보세요.'); return; }
    if (!history.length) { MD.toast('되돌릴 수 있는 수가 없습니다.'); return; }
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    restoreSnapshot(history.pop());
    computeDoneLines();
    MD.sound('undo');
    setMsg('한 칸 되돌렸습니다.');
    render(); persistSave();
  }

  // -----------------------------------------------------------------------
  // 5) 승리 — 컬러 그림 공개 + 결과 창
  // -----------------------------------------------------------------------
  var revealTimer = 0;
  function win() {
    if (!state || state.won) return;
    stopTimer();
    state.won = true; state.over = true; state.done = true; state.hint = null;
    if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    computeDoneLines();
    var pz = puzzleOf(state), n = pz.n;
    var t = Math.round(getElapsed());
    var score = Math.max(100, MD.calcScore(t, state.moves));
    var winInfo = MD.recordWin('nonogram', {
      time: t, mode: state.sizeKey, daily: !!state.daily, dateKey: state.dailyKey || undefined,
      label: state.daily ? '노노그램 · ' + MD.dailyTag(state.dailyKey) : '노노그램 ' + pz.name,
      score: score, moves: state.moves, noHint: !state.hintUsed
    });
    MD.markClearedSeed('nonogram', state.seed);
    clearSave();
    // 20261225h · 완성한 도안을 그림 도감(컬러 픽셀 갤러리)에 등록
    var galKey = state.sizeKey + ':' + state.puzzleIdx;
    var galEntry = null;
    if (MD.recordGalleryEntry) {
      galEntry = MD.recordGalleryEntry(galKey, { at: state.dailyKey || MD.dateKey(), time: t, moves: state.moves });
      updateGalleryCount();
    }
    var st = MD.getStats().nonogram || { wins: 0, bestTime: {} };
    var best = MD.bestSummary(winInfo);
    var wonState = state;
    setMsg('그림 완성! 「' + pz.name + '」 — ' + pz.desc + ' · ' + MD.fmtTime(t) + ' · ' + state.moves + '수');
    paintCells();
    MD.sound('complete');
    var showModal = function () {
      if (!state || state !== wonState || !state.won) return;
      MD.showOverlay(overlay, {
        icon: 'trophy', title: '그림 완성!',
        text: '「' + pz.name + '」 — ' + pz.desc + ' · ' + modeLabel(state) + (state.daily ? ' · ' + MD.dailyTag(state.dailyKey) : ''),
        best: best,
        stats: [
          { label: '시간', value: MD.fmtTime(t) },
          { label: '칠한 횟수', value: state.moves + '수' },
          { label: '난이도', value: n + '×' + n },
          { label: '승리', value: (st.wins || 0) + '승' },
          { label: '도감', value: (MD.galleryCount ? MD.galleryCount() : 0) + ' / ' + (MD.GALLERY_TOTAL || 106) }
        ],
        buttons: MD.endModalButtons(overlay, {
          onNew: function () { newGame({ mode: modePref }); },
          onReplay: function () { if (state === wonState) replaySame(wonState); },
          extra: [
            { label: '🖼️ 그림 도감 보기', cls: '', onClick: function () { openGallery(); } },
            { label: '📤 결과 공유', cls: '', onClick: function () {
              MD.shareDaily({ game: 'nonogram', gameName: '노노그램', seed: wonState.seed, time: t, moves: wonState.moves, movesLabel: '칠한 횟수', dateKey: wonState.dailyKey || undefined });
            } }
          ]
        })
      });
      MD.markEnded({
        daily: !!wonState.daily,
        onNew: function () { newGame({ mode: modePref }); },
        onReplay: function () { if (state === wonState) replaySame(wonState); }
      });
    };
    if (MD.celebrate) MD.celebrate({ cascade: false, count: 110, duration: 1200, onDone: showModal });
    else showModal();
  }

  // -----------------------------------------------------------------------
  // 6) 3단계 논리 이유 힌트
  // -----------------------------------------------------------------------
  function computeHint() {
    if (!state || state.won) return null;
    var pz = puzzleOf(state), n = pz.n, r, c, i;
    var bestEmpty = null, conflictLine = null;
    for (r = 0; r < n; r++) {
      var d = lineDeduce(n, pz.rowClues[r], state.cells, r * n, 1);
      if (d.conflict) { if (!conflictLine) conflictLine = { kind: 'row', idx: r }; continue; }
      if (d.forcedFill.length) return { kind: 'row', idx: r, clue: pz.rowClues[r], ded: d };
      if (d.forcedEmpty.length && !bestEmpty) bestEmpty = { kind: 'row', idx: r, clue: pz.rowClues[r], ded: d };
    }
    for (c = 0; c < n; c++) {
      var d2 = lineDeduce(n, pz.colClues[c], state.cells, c, n);
      if (d2.conflict) { if (!conflictLine) conflictLine = { kind: 'col', idx: c }; continue; }
      if (d2.forcedFill.length) return { kind: 'col', idx: c, clue: pz.colClues[c], ded: d2 };
      if (d2.forcedEmpty.length && !bestEmpty) bestEmpty = { kind: 'col', idx: c, clue: pz.colClues[c], ded: d2 };
    }
    if (bestEmpty) return bestEmpty;
    if (conflictLine) return { conflict: true, kind: conflictLine.kind, idx: conflictLine.idx };
    return null;
  }
  function showHint() {
    if (!state) return;
    if (state.won) { MD.toast('그림이 완성되었습니다 — 새 퍼즐에 도전해 보세요.'); return; }
    if (MD.hintBlocked && MD.hintBlocked()) { MD.toast('무힌트 챌린지 중에는 힌트를 쓸 수 없어요 — 챌린지를 끄면 다시 사용할 수 있어요.'); return; }
    state.hintUsed = true;
    var h = computeHint();
    if (!h) { if (MD.hintBubble) MD.hintBubble('지금은 확정할 수 있는 칸이 없어요 — 칠한 칸을 다시 확인해 보세요.'); return; }
    var pz = puzzleOf(state), n = pz.n;
    if (h.conflict) {
      var lname = h.kind === 'row' ? (h.idx + 1) + '번째 행' : (h.idx + 1) + '번째 열';
      var cmsg = lname + '의 단서와 지금 표시된 칸이 맞지 않아요.';
      var cwhy = lname + '의 단서 [' + (h.kind === 'row' ? pz.rowClues[h.idx] : pz.colClues[h.idx]).join(', ') + ']로는 지금 같은 배열이 나올 수 없어요. 되돌리기로 칸을 지우고 다시 살펴보세요.';
      var cans = '되돌리기(Ctrl+Z)를 몇 번 눌러 이 줄의 칸을 지우고, 단서부터 다시 세어 보세요.';
      state.hint = { kind: h.kind, idx: h.idx, cells: [], final: false };
      render();
      MD.hintFlow({ where: cmsg, why: cwhy, answer: cans, onStep: function () { if (state) render(); }, onClose: function () { if (state) { state.hint = null; render(); } } });
      return;
    }
    var isRow = h.kind === 'row';
    var lname2 = isRow ? (h.idx + 1) + '번째 행' : (h.idx + 1) + '번째 열';
    var lines = h.ded.cells = [];
    var fillCells = h.ded.forcedFill.map(function (k) { return isRow ? h.idx * n + k : k * n + h.idx; });
    var emptyCells = h.ded.forcedEmpty.map(function (k) { return isRow ? h.idx * n + k : k * n + h.idx; });
    var clueText = '[' + h.clue.join(', ') + ']';
    var useFill = h.ded.forcedFill.length > 0;
    var where = lname2 + '의 단서 ' + clueText + '와 지금까지 표시된 칸을 함께 보세요 — ' + lname2 + '이에요.';
    var why;
    var showsNums = fillCells.map(function (idx) { return (isRow ? (idx % n) : Math.floor(idx / n)) + 1; }).join(', ');
    if (useFill) {
      why = lname2 + ' 단서 ' + clueText + '로 놓을 수 있는 배열은 모두 ' + h.ded.total + '가지예요. 그 모든 배열에서 ' + showsNums + '번째 칸은 반드시 칠하게 되니 어림짐작이 아니라 확정이에요.';
    } else {
      why = lname2 + ' 단서 ' + clueText + '로 놓을 수 있는 배열은 모두 ' + h.ded.total + '가지예요. 그 모든 배열에서 ' + showsNums + '번째 칸은 절대 칠해지지 않으니 X로 표시해도 안전해요.';
    }
    var answer = useFill
      ? '노란 테두리로 강조된 ' + showsNums + '번째 칸에 채우기 표시(PC 왼쪽 클릭 / 모바일 채우기)로 칠하세요.'
      : '노란 테두리로 강조된 ' + showsNums + '번째 칸에 X 표시(PC 오른쪽 클릭 / 모바일 X 표시)로 표시하세요.';
    var allForced = fillCells.concat(emptyCells);
    state.hint = { kind: h.kind, idx: h.idx, cells: allForced, emptyCells: emptyCells, final: false };
    MD.sound('select');
    render();
    // 20261226c · 힌트 문장은 #hintBar(힌트 안내바)에만 표시하고 상태 줄(.status-line)에는 같은 문장을 겹쳐 쓰지 않습니다.
    MD.hintFlow({
      where: where, why: why, answer: answer,
      onStep: function (step) {
        if (!state || state.won) return;
        if (state.hint) state.hint = { kind: h.kind, idx: h.idx, cells: allForced, emptyCells: emptyCells, final: step >= 2 };
        render();
      },
      onClose: function () { if (state && !state.won) { state.hint = null; render(); } }
    });
  }

  // -----------------------------------------------------------------------
  // 7) 렌더링
  // -----------------------------------------------------------------------
  function renderClues() {
    var pz = puzzleOf(state), n = pz.n, r, c;
    var doneRows = state.doneRows || [], doneCols = state.doneCols || [];
    var hint = state.hint;
    var th = '';
    for (c = 0; c < n; c++) {
      var cls = 'ng-ct' + (doneCols.indexOf(c) !== -1 ? ' done' : '') + (hint && hint.kind === 'col' && hint.idx === c ? ' ng-hint' : '');
      th += '<div class="' + cls + '" data-c="' + c + '">';
      for (var k = 0; k < pz.colClues[c].length; k++) th += '<span>' + pz.colClues[c][k] + '</span>';
      th += '</div>';
    }
    topEl.innerHTML = th;
    var lh = '';
    for (r = 0; r < n; r++) {
      var cls2 = 'ng-cl' + (doneRows.indexOf(r) !== -1 ? ' done' : '') + (hint && hint.kind === 'row' && hint.idx === r ? ' ng-hint' : '');
      lh += '<div class="' + cls2 + '" data-r="' + r + '">';
      for (k = 0; k < pz.rowClues[r].length; k++) lh += '<span>' + pz.rowClues[r][k] + '</span>';
      lh += '</div>';
    }
    leftEl.innerHTML = lh;
  }
  function cellClass(i, pz, n) {
    var v = state.cells[i];
    var r = Math.floor(i / n), c = i % n;
    var cls = 'ng-cell';
    if (v === 1) cls += ' filled';
    else if (v === 2) cls += ' cross';
    if ((c + 1) % 5 === 0 && c !== n - 1) cls += ' b-right';
    if ((r + 1) % 5 === 0 && r !== n - 1) cls += ' b-bottom';
    if (c === n - 1) cls += ' no-right';
    if (r === n - 1) cls += ' no-bottom';
    if (state.justPlaced && state.justPlaced.indexOf(i) !== -1) cls += ' pop';
    if (state.justDone && state.justDone.indexOf(i) !== -1) cls += ' pop';
    if (state.hint && state.hint.cells && state.hint.cells.indexOf(i) !== -1) cls += ' ng-hint';
    if (state.won) cls += ' done';
    return cls;
  }
  function paintCells() {
    if (!state) return;
    var pz = puzzleOf(state), n = pz.n;
    var els = gridEl.children;
    for (var i = 0; i < n * n; i++) {
      var el = els[i]; if (!el) continue;
      el.className = cellClass(i, pz, n);
      if (state.won && pz.sol[i]) {
        var rr = Math.floor(i / n), cc = i % n;
        var tone = ((rr + cc) % 2 === 0) ? pz.c1 : pz.c2;
        el.style.background = tone;
        el.style.boxShadow = 'inset 0 1px 0 rgba(255,255,255,0.4), inset 0 -2px 0 rgba(0,0,0,0.12)';
      } else if (state.won) {
        el.style.background = ''; el.style.boxShadow = '';
      }
    }
  }
  function renderGrid(rebuild) {
    var pz = puzzleOf(state), n = pz.n, i;
    if (rebuild) {
      var html = '';
      for (i = 0; i < n * n; i++) {
        var r = Math.floor(i / n), c = i % n;
        html += '<div class="ng-cell" data-i="' + i + '" data-r="' + r + '" data-c="' + c + '" role="gridcell" aria-label="' + (r + 1) + '행 ' + (c + 1) + '열"></div>';
      }
      gridEl.innerHTML = html;
      gridEl.style.setProperty('--ng-n', n);
    }
    paintCells();
  }
  function updateStats() {
    if (!state) return;
    var pz = puzzleOf(state);
    var st = MD.getStats().nonogram || { wins: 0, bestTime: {} };
    var filled = 0;
    for (var i = 0; i < state.cells.length; i++) if (state.cells[i] === 1) filled++;
    if (elMode) elMode.textContent = modeLabel(state);
    if (elTime) elTime.textContent = MD.fmtTime(getElapsed());
    if (elFilled) elFilled.textContent = filled + '/' + (pz.n * pz.n);
    if (elWins) elWins.textContent = (st.wins || 0) + '승';
    if (btnUndo) btnUndo.disabled = !history.length || state.won;
    if (btnEasy) btnEasy.setAttribute('aria-pressed', state.sizeKey === 'easy' && !state.daily ? 'true' : 'false');
    if (btnMedium) btnMedium.setAttribute('aria-pressed', state.sizeKey === 'medium' && !state.daily ? 'true' : 'false');
    if (btnHard) btnHard.setAttribute('aria-pressed', state.sizeKey === 'hard' && !state.daily ? 'true' : 'false');
    if (btnDaily) btnDaily.setAttribute('aria-pressed', state.daily ? 'true' : 'false');
    updateTools();
  }
  var lastN = 0;
  function render() {
    if (!state) return;
    var pz = puzzleOf(state), n = pz.n;
    if (lastN !== n || !gridEl.children.length) { rebuildAndLayout(); lastN = n; }
    else { layout(); }
    computeDoneLines();
    renderClues();
    renderGrid(false);
    updateStats();
  }

  // -----------------------------------------------------------------------
  // 8) 레이아웃 — 칸 크기를 화면(데스크톱·모바일·가로 몰입 뷰)에 맞춥니다
  // -----------------------------------------------------------------------
  var lastCell = 32;
  function layout() {
    if (!state) return;
    var pz = puzzleOf(state), n = pz.n;
    var land = MD.landscapeCompact && MD.landscapeCompact();
    var vw = window.innerWidth || document.documentElement.clientWidth || 390;
    if (window.screen && window.screen.width && window.screen.width < vw) vw = window.screen.width;
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    var maxRowClues = 1, maxColClues = 1, r, c;
    for (r = 0; r < n; r++) if (pz.rowClues[r].length > maxRowClues) maxRowClues = pz.rowClues[r].length;
    for (c = 0; c < n; c++) if (pz.colClues[c].length > maxColClues) maxColClues = pz.colClues[c].length;
    var cellMax = n <= 5 ? 58 : (n <= 10 ? 36 : 26);
    if (!land && vw > 720 && MD.bigBoardOn && MD.bigBoardOn()) cellMax = Math.round(cellMax * 1.15);
    if (land) cellMax = Math.min(cellMax, 34);
    var availW = land ? (vw - 170) : Math.min(vw - (vw <= 720 ? 26 : 60), 640);
    var availH = land ? (vh - 16) : Math.max(200, vh - 300);
    var cell = cellMax;
    // 가로: 전체 폭 = 왼쪽 단서 칸 수(clueW) + n*cell, 세로: 위쪽 단서 줄 수(clueH) + n*cell
    for (var k = 0; k < 40; k++) {
      var clueW = maxRowClues * Math.max(10, Math.round(cell * 0.52)) + 12;
      var clueH = maxColClues * Math.max(10, Math.round(cell * 0.54)) + 10;
      var totalW = clueW + n * cell + 22;
      var totalH = clueH + n * cell + 22;
      if (totalW <= availW && (land ? totalH <= availH : totalH <= Math.max(availH, 230))) break;
      if (cell <= 12) break;
      cell--;
    }
    cell = Math.max(13, cell);
    lastCell = cell;
    layoutEl.style.setProperty('--ng-cell', cell + 'px');
    layoutEl.style.setProperty('--ng-n', n);
    wrapEl.style.setProperty('--ng-n', n);
  }
  function rebuildAndLayout() {
    layout();
    renderGrid(true);
  }
  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { resizeTimer = 0; if (state) { layout(); paintCells(); } }, 70);
  });
  window.MD_LAYOUT_REFRESH = function () { try { if (state) { layout(); paintCells(); } } catch (e) { /* noop */ } };

  // -----------------------------------------------------------------------
  // 9) 입력 — 포인터(마우스·터치) 드래그 연속 칠하기 · 우클릭 X · 키보드
  // -----------------------------------------------------------------------
  var stroke = null;
  function cellIndexFromPoint(x, y) {
    var el = document.elementFromPoint(x, y);
    if (!el || !el.closest) return -1;
    var c = el.closest('.ng-cell');
    if (!c || !gridEl.contains(c)) return -1;
    return +c.dataset.i;
  }
  function startStroke(i, wantCross) {
    if (!state || state.won) return;
    var cur = state.cells[i];
    var action;
    if (wantCross) action = cur === 2 ? 0 : 2;
    else action = cur === 1 ? 0 : 1;
    stroke = { action: action, last: i, changed: false };
    if (MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
    state.hint = null;
    pushHistory();
    if (action === 0) MD.sound('select'); else MD.sound(action === 1 ? 'place' : 'select');
    if (applyCell(i, action)) { stroke.changed = true; }
    render();
  }
  function moveStroke(i) {
    if (!stroke || i < 0 || i === stroke.last) return;
    stroke.last = i;
    if (state.cells[i] === stroke.action) return;
    if (applyCell(i, stroke.action)) stroke.changed = true;
    render();
  }
  function endStroke() {
    if (!stroke) return;
    var changed = stroke.changed;
    stroke = null;
    if (!changed) { history.pop(); return; }
    afterChange(false);
    if (!state.won && !MD.isEnded()) persistSave();
    void 0;
  }
  gridEl.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  gridEl.addEventListener('pointerdown', function (e) {
    if (!state || state.won) return;
    var t = e.target && e.target.closest ? e.target.closest('.ng-cell') : null;
    if (!t) return;
    e.preventDefault();
    try { gridEl.setPointerCapture(e.pointerId); } catch (e2) { /* noop */ }
    var wantCross = e.button === 2 || state.tool === 'cross';
    startStroke(+t.dataset.i, wantCross);
  });
  gridEl.addEventListener('pointermove', function (e) {
    if (!stroke) return;
    var i = cellIndexFromPoint(e.clientX, e.clientY);
    if (i >= 0) moveStroke(i);
  });
  gridEl.addEventListener('pointerup', function () { endStroke(); });
  gridEl.addEventListener('pointercancel', function () { endStroke(); });

  if (btnUndo) btnUndo.addEventListener('click', undo);
  if (btnHint) btnHint.addEventListener('click', showHint);
  if (btnFill) btnFill.addEventListener('click', function () { setTool('fill'); setMsg('채우기 도구 — 칸을 누르면 칠해집니다.'); });
  if (btnCross) btnCross.addEventListener('click', function () { setTool('cross'); setMsg('X 표시 도구 — 칠하지 않을 칸에 X를 표시합니다.'); });
  if (btnXMode) btnXMode.addEventListener('click', function () { setTool(toolPref === 'cross' ? 'fill' : 'cross'); setMsg(toolPref === 'cross' ? 'X 표시 모드 — 칸을 누르면 X가 표시됩니다.' : '채우기 모드 — 칸을 누르면 칠해집니다.'); });

  MD.setRestartGuard(function () { return (state && !state.won && state.moves >= 3) ? state.moves : 0; });

  function setMode(sk) {
    modePref = sk; MD.set(PREF_KEY, sk);
    newGame({ mode: sk });
    MD.toast(({ easy: '입문 5×5', medium: '보통 10×10', hard: '어려움 15×15' })[sk] + ' 퍼즐을 시작합니다.');
  }
  if (btnEasy) btnEasy.addEventListener('click', function () { setMode('easy'); });
  if (btnMedium) btnMedium.addEventListener('click', function () { setMode('medium'); });
  if (btnHard) btnHard.addEventListener('click', function () { setMode('hard'); });
  if (btnNew) btnNew.addEventListener('click', function () { newGame({ mode: state && state.daily ? modePref : state.sizeKey }); });
  if (btnDaily) btnDaily.addEventListener('click', function () { startDaily(MD.dateKey()); });
  if (btnCal) btnCal.addEventListener('click', function () { MD.openDailyCal('nonogram'); });

  document.addEventListener('keydown', function (e) {
    if (!state) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && e.key && e.key.toLowerCase() === 'z') { e.preventDefault(); undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === 'x' || e.key === 'X') { setTool(toolPref === 'cross' ? 'fill' : 'cross'); }
    if (e.key === 'Escape') { state.hint = null; if (MD.cancelHintFlow) MD.cancelHintFlow(); render(); }
  });

  MD.bindSoundToggle(document.getElementById('btn-sound'));

  MD.setChallengeHooks && MD.setChallengeHooks({
    freeze: function () {
      if (!state || state.won || state.over) return false;
      stopTimer(); state.over = true; state.hint = null;
      if (MD.cancelHintFlow && MD.hintStep && MD.hintStep() > 0) MD.cancelHintFlow();
      clearSave(); render();
      return true;
    },
    onNew: function () { newGame({ mode: modePref }); },
    onReplay: function () { if (state) replaySame(state); }
  });

  // -----------------------------------------------------------------------
  // 10) 시작: 장면 → 공유 → 이어하기 → 날짜 → 자동 저장 복원 → 새 퍼즐
  // -----------------------------------------------------------------------
  var didInit = false;
  var initScene = MD.takeSceneFromQuery('nonogram');
  if (initScene && restoreFromSave(initScene.state)) { setMsg('📌 저장한 장면을 불러왔습니다 — 이어서 완성해 보세요.'); didInit = true; }
  var initShare = MD.shareQuery();
  if (!didInit && initShare.has) {
    var shMode = (initShare.mode === 'easy' || initShare.mode === 'hard' || initShare.mode === 'medium') ? initShare.mode : 'medium';
    if (initShare.mode === 'daily' || initShare.daily) startDaily(initShare.daily || MD.dateKey());
    else newGame({ mode: shMode, seed: initShare.seed });
    MD.toast('🔗 공유된 퍼즐로 시작했습니다 — 같은 그림에 도전해 보세요.');
    didInit = true;
  }
  if (!didInit && MD.qStr('resume') === '1') {
    var svR = MD.get(SAVE_KEY, null);
    if (svR && restoreFromSave(svR)) { MD.toast('↩ 하던 퍼즐을 이어서 엽니다.'); didInit = true; }
  }
  if (!didInit) {
    var initDaily = MD.dailyFromQuery();
    if (initDaily) { startDaily(initDaily); if (initDaily !== MD.dateKey()) MD.toast('📅 ' + MD.dateLabel(initDaily) + ' 오늘의 퍼즐을 불러왔습니다.'); didInit = true; }
  }
  if (!didInit) {
    var saved = MD.get(SAVE_KEY, null);
    if (saved && restoreFromSave(saved)) {
      setMsg('이어서 풀기 — 자동 저장해 둔 퍼즐을 불러왔습니다. (' + modeLabel(state) + ' · ' + MD.fmtTime(getElapsed()) + ')');
      MD.toast('↩ 저장해 둔 퍼즐을 이어서 엽니다.');
    } else {
      newGame({ mode: modePref });
    }
  }

  MD.setSceneProvider(function () {
    if (!state || state.won || state.over) return null;
    return { game: 'nonogram', title: '노노그램', note: modeLabel(state) + ' · ' + MD.fmtTime(getElapsed()), state: serializeSave() };
  });
  var shareInfoFn = function () {
    if (!state) return null;
    return {
      game: 'nonogram', gameName: '노노그램', seed: state.seed,
      mode: state.daily ? 'daily' : state.sizeKey, modeLabel: modeLabel(state),
      daily: !!state.daily, dateKey: state.dailyKey || undefined
    };
  };
  MD.setShareInfo(shareInfoFn);
  window.addEventListener('pagehide', function () { if (state && !state.won && !state.over) persistSave(); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && state && !state.won && !state.over) persistSave(); });
  window.addEventListener('pageshow', function () { if (state) render(); });
  setInterval(function () { if (state && !state.won && state._t0 && elTime) elTime.textContent = MD.fmtTime(getElapsed()); }, 500);

  // =====================================================================
  // 🖼️ 그림 도감 — 완성한 도안 106종(20261226d 보통 90종 포함)을 액자형 컬러 픽셀 갤러리로 모아 봅니다 (20261225h)
  // =====================================================================
  var galleryModalEl = null;
  var DIFF_LABEL = { easy: '입문 5×5', medium: '보통 10×10', hard: '어려움 15×15' };
  function galleryKey(sk, idx) { return sk + ':' + idx; }
  function escHtml(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function updateGalleryCount() {
    var n = MD.galleryCount ? MD.galleryCount() : 0;
    var total = MD.GALLERY_TOTAL || 106;
    if (elGalleryCount) elGalleryCount.textContent = n + ' / ' + total;
    if (btnGallery) btnGallery.setAttribute('aria-label', '노노그램 그림 도감 ' + n + ' / ' + total + ' 열기');
  }
  function ensureGalleryModal() {
    if (galleryModalEl && galleryModalEl.parentNode) return galleryModalEl;
    var el = document.getElementById('ngGalleryModal');
    if (el) { galleryModalEl = el; return el; }
    el = document.createElement('div');
    el.id = 'ngGalleryModal';
    el.className = 'md-modal ng-gallery-modal';
    el.hidden = true;
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-labelledby', 'ngGalleryTitle');
    el.innerHTML = '<div class="md-modal-card ngg-card">' +
      '<button type="button" class="md-modal-close" id="ngGalleryClose" aria-label="닫기">' + MD.icon('close', 14) + '</button>' +
      '<h3 id="ngGalleryTitle">' + MD.icon('gallery', 18) + ' 노노그램 그림 도감 <span class="ngg-count" id="ngGalleryTotal">0 / 106</span></h3>' +
      '<p class="md-modal-desc">도안을 완성하면 숨은 컬러 픽셀 그림이 이 액자에 하나씩 걸립니다. 잠긴 그림은 실루엣과 물음표로 남아 있어요.</p>' +
      '<div class="ngg-body" id="ngGalleryBody"></div>' +
      '</div>';
    document.body.appendChild(el);
    galleryModalEl = el;
    if (MD.wireModal) MD.wireModal(el, ['ngGalleryClose']);
    return el;
  }
  function galleryPixHtml(pz, unlocked) {
    var n = pz.n, out = '';
    for (var i = 0; i < n * n; i++) {
      if (!pz.sol[i]) { out += '<i class="ngg-c empty"></i>'; continue; }
      if (unlocked) {
        var r = Math.floor(i / n), c = i % n;
        out += '<i class="ngg-c" style="background:' + (((r + c) % 2 === 0) ? pz.c1 : pz.c2) + '"></i>';
      } else out += '<i class="ngg-c sil"></i>';
    }
    return out;
  }
  function renderGallery() {
    var el = ensureGalleryModal();
    var gal = MD.getGallery ? MD.getGallery() : {};
    var total = MD.GALLERY_TOTAL || 106;
    var cnt = Object.keys(gal).length;
    var totEl = el.querySelector('#ngGalleryTotal'); if (totEl) totEl.textContent = cnt + ' / ' + total;
    var body = el.querySelector('#ngGalleryBody');
    if (!body) return;
    var html = '';
    ['easy', 'medium', 'hard'].forEach(function (sk) {
      var list = BANK[sk];
      var got = 0;
      list.forEach(function (pz, idx) { if (gal[galleryKey(sk, idx)]) got++; });
      html += '<section class="ngg-sec" data-diff="' + sk + '"><h4 class="ngg-sec-title">' + DIFF_LABEL[sk] + ' <span>' + got + ' / ' + list.length + '</span></h4><div class="ngg-grid">';
      list.forEach(function (pz, idx) {
        var key = galleryKey(sk, idx), e = gal[key], on = !!e;
        html += '<article class="ngg-item' + (on ? ' unlocked' : ' locked') + '" data-key="' + key + '" data-unlocked="' + (on ? '1' : '0') + '" aria-label="' + (on ? escHtml(pz.name) + ' — ' + DIFF_LABEL[sk] : '잠긴 그림') + '">' +
          '<div class="ngg-frame" style="--n:' + pz.n + '">' + galleryPixHtml(pz, on) + (on ? '' : '<span class="ngg-q" aria-hidden="true">?</span>') + '</div>' +
          '<b class="ngg-name">' + (on ? escHtml(pz.name) : '???') + '</b>' +
          '<span class="ngg-meta">' + (on ? (DIFF_LABEL[sk].split(' ')[0] + ' · ' + escHtml(e.at || '')) : '완성하면 열려요') + '</span>' +
          '</article>';
      });
      html += '</div></section>';
    });
    body.innerHTML = html;
  }
  function openGallery() {
    renderGallery();
    var el = ensureGalleryModal();
    if (MD.openModal) MD.openModal(el); else el.hidden = false;
    var c = el.querySelector('#ngGalleryClose'); if (c) { try { c.focus(); } catch (eG) { /* noop */ } }
  }
  function closeGallery() { var el = ensureGalleryModal(); if (MD.closeModal) MD.closeModal(el); else el.hidden = true; }
  if (btnGallery) btnGallery.addEventListener('click', openGallery);
  window.addEventListener('md:gallery-changed', function () { updateGalleryCount(); if (galleryModalEl && !galleryModalEl.hidden) renderGallery(); });
  window.addEventListener('md:stats-restored', function () { updateGalleryCount(); if (galleryModalEl && !galleryModalEl.hidden) renderGallery(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && galleryModalEl && !galleryModalEl.hidden) closeGallery(); });
  updateGalleryCount();

  // =====================================================================
  // 배우기 — 노노그램 실전 인터랙티브 튜토리얼 (5×5 ‘하트’)
  // =====================================================================
  function tutBuildState() {
    var pz = BANK.easy[0]; // 하트
    return {
      mode: 'easy', sizeKey: 'easy', size: 5, daily: false, dailyKey: null, puzzleIdx: 0, seed: 1,
      cells: new Array(25).fill(0), moves: 0, elapsed: 0, _t0: null, won: false, over: false, done: false,
      tool: 'fill', hint: null, justPlaced: [], justDone: [], hintUsed: false, tut: true
    };
  }
  var tutSaved = null;
  function tutEnter() {
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    if (MD.hideHintBubble) MD.hideHintBubble();
    if (MD.hideOverlay) MD.hideOverlay(overlay);
    tutSaved = { state: state, history: history.slice(), tool: toolPref };
    toolPref = 'fill';
    state = tutBuildState();
    history = []; lastN = 0;
    layout(); renderGrid(true); renderClues(); updateStats();
    setMsg('배우기 — 반짝이는 칸과 버튼을 차례로 눌러 보세요.');
  }
  function tutExit() {
    if (justTimer) { clearTimeout(justTimer); justTimer = 0; }
    if (tutSaved) { state = tutSaved.state; history = tutSaved.history; toolPref = tutSaved.tool; tutSaved = null; }
    if (overlay) MD.hideOverlay(overlay);
    lastN = 0;
    if (state) { layout(); renderGrid(true); renderClues(); updateStats(); }
  }
  function tutRestart() {
    state = tutBuildState(); history = []; toolPref = 'fill'; lastN = 0;
    layout(); renderGrid(true); renderClues(); updateStats();
    setMsg('배우기 — 반짝이는 칸과 버튼을 차례로 눌러 보세요.');
  }
  function tutPlayReal() { newGame({ mode: modePref }); }
  function tutCellEl(i) { return gridEl.querySelector('.ng-cell[data-i="' + i + '"]'); }
  var tutSteps = [
    {
      tag: '칸 칠하기',
      what: '3번째 줄 옆의 단서 [5]를 보세요. 한 줄이 5칸인데 5칸을 이어서 칠해야 하니, 반짝이는 3번째 줄 가운데 칸을 눌러 칠하세요.',
      why: '노노그램은 줄 옆 숫자(단서)만큼 이어서 칠하는 퍼즐이에요. 3번째 줄의 단서가 5라면 그 줄의 다섯 칸을 모두 칠해야 한다는 뜻이에요.',
      targetLabel: '3번째 줄 가운데 칸',
      targets: function () { return tutCellEl(12); },
      allow: function (el) { return !!(el && el.closest && el.closest('.ng-cell[data-i="12"]')); },
      done: function () { return state.cells[12] === 1; },
      wrong: function () { return '지금은 반짝이는 3번째 줄 가운데 칸을 눌러 칠하세요.'; }
    },
    {
      tag: 'X 표시 도구',
      what: '아래 도구에서 ‘X 표시’ 단추를 눌러 X 표시 도구로 바꾸세요.',
      why: '칠하지 않을 칸에 X를 표시해 두면 나중에 헷갈리지 않아요. 모바일은 단추로 채우기·X 표시를 오가고, PC는 오른쪽 클릭이 X 표시예요.',
      targetLabel: 'X 표시 단추',
      targets: function () { return btnCross; },
      allow: function (el) { return !!(el && el.closest && (el.closest('#btn-cross'))); },
      done: function () { return state.tool === 'cross'; },
      wrong: function () { return '지금은 반짝이는 ‘X 표시’ 단추를 누르세요.'; }
    },
    {
      tag: 'X 표시하기',
      what: 'X 표시 도구로 맨 윗줄 왼쪽 끝 칸을 눌러 X를 표시하세요.',
      why: '맨 윗줄의 단서는 [1, 1]이에요. 1칸을 칠하고 한 칸 띄우고 다시 1칸을 칠해야 하니, 왼쪽 끝 모서리처럼 칠하기 어려운 칸에는 미리 X를 표시해 둘 수 있어요.',
      targetLabel: '맨 윗줄 왼쪽 끝 칸',
      targets: function () { return tutCellEl(0); },
      allow: function (el) { return !!(el && el.closest && el.closest('.ng-cell[data-i="0"]')); },
      done: function () { return state.cells[0] === 2; },
      wrong: function () { return '지금은 반짝이는 맨 윗줄 왼쪽 끝 칸을 눌러 X를 표시하세요.'; }
    },
    {
      tag: '채우기 도구',
      what: '다시 ‘채우기’ 단추를 눌러 채우기 도구로 돌아오세요.',
      why: '채우기와 X 표시를 자유롭게 오가며 칸을 표시해요. 완성된 줄은 단서 숫자가 회색으로 바뀌고, 모든 칸을 정답과 똑같이 채우면 숨은 그림이 컬러로 나타나요.',
      targetLabel: '채우기 단추',
      targets: function () { return btnFill; },
      allow: function (el) { return !!(el && el.closest && (el.closest('#btn-fill'))); },
      done: function () { return state.tool === 'fill'; },
      wrong: function () { return '지금은 반짝이는 ‘채우기’ 단추를 누르세요.'; }
    },
    { final: true, doneText: '단서를 읽고 칸 칠하기, X 표시로 바꾸기, X 표시하기, 채우기 도구로 돌아오기까지 해 봤어요. 이제 실전 퍼즐에 도전해 보세요!' }
  ];
  MD.tutorial.register({
    game: 'nonogram', steps: tutSteps,
    mount: function () { return gridEl; },
    enter: tutEnter, exit: tutExit, restart: tutRestart, playReal: tutPlayReal
  });
  var btnLearn = document.getElementById('btn-learn');
  if (btnLearn) btnLearn.addEventListener('click', function () { MD.tutorial.toggle(); });

  // 검증용 훅 (?test=1 일 때만)
  if (/[?&]test=1\b/.test(window.location.search)) {
    window.__mdTest = {
      state: function () { return state; },
      newGame: function (o) { newGame(o || {}); },
      startDaily: function (dk) { startDaily(dk); },
      puzzle: function () { var p = puzzleOf(state); return { name: p.name, n: p.n, sol: p.sol.slice(), rowClues: p.rowClues, colClues: p.colClues }; },
      bankCounts: function () { return { easy: BANK.easy.length, medium: BANK.medium.length, hard: BANK.hard.length }; },
      dailyIdx: function (dk) { return dailyPuzzleIdx(dk || MD.dateKey()); },
      setCells: function (arr) { if (!state) return false; state.cells = arr.map(function (x) { var v = x | 0; return (v === 1 || v === 2) ? v : 0; }); history = []; render(); persistSave(); return true; },
      fillSolution: function () { if (!state) return false; var pz = puzzleOf(state); state.cells = pz.sol.map(function (v) { return v === 1 ? 1 : 0; }); render(); return true; },
      win: function () { var pz = puzzleOf(state); state.cells = pz.sol.map(function (v) { return v === 1 ? 1 : 0; }); win(); },
      showHint: showHint,
      computeHint: computeHint,
      hintInfo: function () { return state && state.hint ? { kind: state.hint.kind, idx: state.hint.idx, cells: (state.hint.cells || []).slice(), final: !!state.hint.final } : null; },
      undo: function () { undo(); },
      lineDeduce: function (kind, idx) { var pz = puzzleOf(state); return kind === 'row' ? lineDeduce(pz.n, pz.rowClues[idx], state.cells, idx * pz.n, 1) : lineDeduce(pz.n, pz.colClues[idx], state.cells, idx, pz.n); },
      setTool: function (t) { setTool(t); },
      saved: function () { return MD.get(SAVE_KEY, null); },
      sceneState: function () { return serializeSave(); },
      restoreSave: function (sv) { return restoreFromSave(sv); },
      shareInfo: function () { return shareInfoFn(); },
      cellRect: function (i) { var el = tutCellEl(i); if (!el) return null; var r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; },
      doneLines: function () { return { rows: (state.doneRows || []).slice(), cols: (state.doneCols || []).slice() }; },
      layoutInfo: function () { return { cell: lastCell, n: state ? state.size : 0 }; },
      openGallery: openGallery,
      gallery: function () { return MD.getGallery ? MD.getGallery() : {}; },
      currentKey: function () { return state ? (state.sizeKey + ':' + state.puzzleIdx) : ''; }
    };
  }
})();
