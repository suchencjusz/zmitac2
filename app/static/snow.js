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

    // sniezynki: szesciopromienne gwiazdki rysowane raz, potem tylko obracane
    var RADII = [3, 5, 7];
    var sprites = RADII.map(function (r) {
        var c = document.createElement('canvas'), g = c.getContext('2d');
        c.width = c.height = 2 * r + 2;
        g.translate(r + 1, r + 1);
        g.strokeStyle = '#FFFFFF';
        g.beginPath();
        for (var k = 0; k < 6; k++) {
            var a = k * Math.PI / 3;
            g.moveTo(0, 0);
            g.lineTo(r * Math.cos(a), r * Math.sin(a));
            if (r >= 5) {
                for (var d = -1; d <= 1; d += 2) {
                    g.moveTo(r * 0.6 * Math.cos(a), r * 0.6 * Math.sin(a));
                    g.lineTo(r * 0.6 * Math.cos(a) + r * 0.35 * Math.cos(a + d * Math.PI / 3), r * 0.6 * Math.sin(a) + r * 0.35 * Math.sin(a + d * Math.PI / 3));
                }
            }
        }
        g.stroke();
        return c;
    });

    function spawn(x, y, vx, v, debris) {
        var s = Math.random() < 0.5 ? 0 : (Math.random() < 0.6 ? 1 : 2);
        flakes.push({ x: x, y: y, vx: vx, v: v - s * 5, s: s, p: Math.random() * 6, a: Math.random() * 6, w: (Math.random() - 0.5) * 2, d: debris });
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
        for (var k = -6; k <= 6; k++) {
            var j = c + k;
            if (j >= 0 && j < L.p.length) L.p[j] = Math.min(MAX, L.p[j] + 0.9 * (1 + Math.cos(Math.PI * k / 7)) / 2);
        }
    }

    function knock(x, y) {
        var debris = flakes.length - FLAKES;
        ledges.forEach(function (L) {
            if (y < L.r.top - 30 || y > L.r.top + 15) return;
            var R = 45, a = Math.max(0, Math.floor((x - R - L.r.left) / COL)), b = Math.min(L.p.length, Math.ceil((x + R - L.r.left) / COL));
            for (var i = a; i < b; i++) {
                var k = Math.abs(L.r.left + (i + 0.5) * COL - x) / R;  // 0 przy myszce, 1 na brzegu zasiegu
                if (k >= 1) continue;
                if (L.p[i] > 0 && debris < DEBRIS && Math.random() < 0.3) {
                    spawn(L.r.left + i * COL, L.r.top - L.p[i], (Math.random() - 0.5) * 120, 20 + Math.random() * 60, true);
                    debris++;
                }
                L.p[i] *= k * k;  // miekki brzeg zamiast urwiska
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
            f.a += f.w * dt;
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
            var sp = sprites[f.s], c = Math.cos(f.a), n = Math.sin(f.a), h = sp.width / 2;
            cx.setTransform(c, n, -n, c, f.x, f.y);
            cx.drawImage(sp, -h, -h);
        }
        cx.setTransform(1, 0, 0, 1, 0, 0);
        // zaspy: gladka krzywa przez srodki kolumn
        ledges.forEach(function (L) {
            var p = L.p, top = L.r.top, left = L.r.left, any = false, i;
            for (i = 0; i < p.length; i++) if (p[i] > 0.05) { any = true; break; }
            if (!any) return;
            cx.beginPath();
            cx.moveTo(left, top);
            for (i = 0; i < p.length - 1; i++) {
                var x0 = left + (i + 0.5) * COL, y0 = top - p[i], x1 = x0 + COL, y1 = top - p[i + 1];
                cx.quadraticCurveTo(x0, y0, (x0 + x1) / 2, (y0 + y1) / 2);
            }
            cx.lineTo(L.r.right, top);
            cx.closePath();
            cx.fill();
        });
    }

    function start() { last = 0; raf = requestAnimationFrame(frame); }
    document.addEventListener('visibilitychange', function () {
        if (document.hidden) cancelAnimationFrame(raf); else start();
    });
    start();
})();
