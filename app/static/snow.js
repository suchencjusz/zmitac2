// Boomerski snieg: platki spadaja, zbieraja sie na gornych krawedziach boksow, mysz/dotyk je zrzuca.
(function () {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    var SEL = '.container, .stats-box, .grid-item, table, .flash, .login-container';
    var COL = 4;       // szerokosc kolumny zaspy (px)
    var MAX = 8;       // maks. wysokosc zaspy (px)
    var FLAKES = 50;   // platki "stale"
    var DEBRIS = 120;  // limit platkow zrzuconych myszka

    var cv = document.createElement('canvas');
    cv.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:1000';
    cv.setAttribute('aria-hidden', 'true');
    document.body.appendChild(cv);
    var cx = cv.getContext('2d');
    var W, H, flakes = [], ledges = [], piles = new WeakMap(), raf, last = 0;

    function resize() { W = cv.width = window.innerWidth; H = cv.height = window.innerHeight; }
    window.addEventListener('resize', resize);
    resize();

    function spawn(x, y, vx, v, debris) {
        flakes.push({ x: x, y: y, vx: vx, v: v, s: 2 + Math.floor(Math.random() * 2), p: Math.random() * 6, d: debris });
    }
    for (var n = 0; n < FLAKES; n++) spawn(Math.random() * W, Math.random() * H, 0, 30 + Math.random() * 30, false);

    // krawedzie boksow: liczone co klatke, wiec przewijanie i zmiana ukladu nie wymagaja osobnej obslugi
    function scan() {
        ledges = [];
        var els = document.querySelectorAll(SEL);
        for (var i = 0; i < els.length; i++) {
            var r = els[i].getBoundingClientRect();
            if (r.width < 40 || r.bottom < 0 || r.top > H) continue;
            var cols = Math.ceil(r.width / COL), p = piles.get(els[i]);
            if (!p || p.length !== cols) { p = new Float32Array(cols); piles.set(els[i], p); }
            ledges.push({ r: r, p: p });
        }
    }

    function land(L, x) {
        var c = Math.floor((x - L.r.left) / COL);
        for (var k = -3; k <= 3; k++) {
            var j = c + k;
            if (j >= 0 && j < L.p.length) L.p[j] = Math.min(MAX, L.p[j] + (4 - Math.abs(k)) / 3);
        }
    }

    function knock(x, y) {
        var debris = flakes.length - FLAKES;
        ledges.forEach(function (L) {
            if (y < L.r.top - 30 || y > L.r.top + 15) return;
            var a = Math.max(0, Math.floor((x - 40 - L.r.left) / COL)), b = Math.min(L.p.length, Math.ceil((x + 40 - L.r.left) / COL));
            for (var i = a; i < b; i++) {
                if (L.p[i] > 0 && debris < DEBRIS && Math.random() < 0.3) {
                    spawn(L.r.left + i * COL, L.r.top - L.p[i], (Math.random() - 0.5) * 120, 20 + Math.random() * 60, true);
                    debris++;
                }
                L.p[i] = 0;
            }
        });
    }
    window.addEventListener('mousemove', function (e) { knock(e.clientX, e.clientY); });
    window.addEventListener('touchmove', function (e) { knock(e.touches[0].clientX, e.touches[0].clientY); }, { passive: true });

    function frame(t) {
        raf = requestAnimationFrame(frame);
        if (t - last < 33) return;  // ~30 klatek/s wystarczy
        var dt = Math.min((t - last) / 1000, 0.1);
        last = t;
        scan();
        cx.clearRect(0, 0, W, H);
        cx.fillStyle = '#FFFFFF';
        for (var i = flakes.length - 1; i >= 0; i--) {
            var f = flakes[i], py = f.y;
            f.x += (f.vx + Math.sin(t / 1000 + f.p) * 15) * dt;
            f.y += f.v * dt;
            var gone = f.y > H || f.x < -10 || f.x > W + 10;
            for (var j = 0; j < ledges.length && !gone; j++) {
                var L = ledges[j];
                if (py < L.r.top && f.y >= L.r.top && f.x >= L.r.left && f.x < L.r.right && Math.random() < 0.5) {
                    land(L, f.x);
                    gone = true;
                }
            }
            if (gone) {
                if (f.d) { flakes.splice(i, 1); continue; }
                f.x = Math.random() * W; f.y = -5; f.vx = 0;
            }
            cx.fillRect(f.x, f.y, f.s, f.s);
        }
        ledges.forEach(function (L) {
            for (var i = 0; i < L.p.length; i++) {
                if (L.p[i] > 0) cx.fillRect(L.r.left + i * COL, L.r.top - Math.ceil(L.p[i]), COL, Math.ceil(L.p[i]));
            }
        });
    }

    function start() { last = 0; raf = requestAnimationFrame(frame); }
    document.addEventListener('visibilitychange', function () {
        if (document.hidden) cancelAnimationFrame(raf); else start();
    });
    start();
})();
