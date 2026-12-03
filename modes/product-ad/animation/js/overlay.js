// Motionboard · Product Ad pack · overlay (screened over the cut): the brand name and tagline settle in over the
// hero close-up, and in the tail a small "Made with Motionboard" credit, unless the theme turns it off.
// No follow or subscribe ask anywhere.
// Required Notice: Copyright (c) 2026 Navjyot Nishant. PolyForm Noncommercial 1.0.0.
(function () {
  var K = window.K, W = K.W, H = K.H, S = K.S, T = K.T, COL = T.colors || {};
  var IVORY = COL.ivory || [246, 238, 228], GOLD = COL.gold || [255, 210, 130], AMBER = [232, 162, 74];
  var MUTED = [179, 167, 148];
  var g = document.getElementById("fx").getContext("2d");
  var TITLE_Y = H * (T.title_y != null ? Number(T.title_y) : 0.17);

  function title(t) {
    var a = K.ss((t - K.TITLE) / 0.7), rise = (1 - K.eo((t - K.TITLE) / 1.1)) * 26 * S;
    if (a <= 0) return;
    g.save(); g.shadowColor = "rgba(0,0,0,0)";
    if (T.brand) {
      var f = K.font("CG", "500", "normal", 112 * S), k = K.fit(g, String(T.brand), f, 6 * S, W * 0.86);
      K.text(g, String(T.brand), W / 2, TITLE_Y + rise, K.font("CG", "500", "normal", 112 * S * k), 6 * S,
             K.rgba(IVORY, a));
    }
    var b = K.ss((t - K.TITLE - 0.45) / 0.7);
    if (T.tagline && b > 0) {
      var f2 = K.font("CG", "400", "italic", 60 * S), k2 = K.fit(g, String(T.tagline), f2, 1 * S, W * 0.84);
      K.text(g, String(T.tagline), W / 2, TITLE_Y + 92 * S + rise, K.font("CG", "400", "italic", 60 * S * k2), 1 * S,
             K.rgba(GOLD, b));
    }
    var c = K.ss((t - K.TITLE - 0.9) / 0.7);
    if (T.url && c > 0) K.text(g, String(T.url), W / 2, TITLE_Y + 160 * S + rise, K.font("CG", "500", "normal", 38 * S),
                               3 * S, K.rgba(IVORY, 0.85 * c));
    g.restore();
  }

  function credit(t) {
    if (String(T.credit || "on").toLowerCase() === "off") return;
    var a = K.ss((t - K.CREDIT) / 0.4);
    if (a <= 0) return;
    var cy = H - 170 * S;
    K.text(g, "MADE WITH", W / 2, cy - 64 * S, K.font("CG", "500", "normal", 24 * S), 5 * S, K.rgba(MUTED, a));
    var word = "Motionboard", f = K.font("CG", "500", "normal", 58 * S);
    g.font = f; g.letterSpacing = 1 * S + "px";
    var ww = g.measureText(word).width, mark = 44 * S, gap = 16 * S, x0 = W / 2 - (ww + mark + gap) / 2;
    var u = mark / 32, my = cy - 40 * S;
    g.fillStyle = K.rgba(AMBER, a); g.fillRect(x0 + 5 * u, my + 7 * u, 9 * u, 18 * u);
    g.fillStyle = K.rgba(IVORY, a); g.fillRect(x0 + 17 * u, my + 7 * u, 10 * u, 8 * u);
    g.fillStyle = K.rgba(IVORY, 0.5 * a); g.fillRect(x0 + 17 * u, my + 17 * u, 10 * u, 8 * u);
    K.text(g, word, x0 + mark + gap, cy, f, 1 * S, K.rgba(IVORY, a), "left");
    K.text(g, "motionboard.njlabs.dev", W / 2, cy + 40 * S, K.font("CG", "500", "normal", 26 * S), 2 * S,
           K.rgba(AMBER, a));
  }

  window.OVERLAY = {
    init: function () {},
    render: function (t) {
      g.clearRect(0, 0, W, H); g.fillStyle = "#000"; g.fillRect(0, 0, W, H);
      title(t); credit(t);
    },
  };
})();
