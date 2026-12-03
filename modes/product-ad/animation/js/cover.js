// Motionboard · Product Ad pack · cover: the brand name and tagline over a clean frame of the hero shot.
// Required Notice: Copyright (c) 2026 Navjyot Nishant. PolyForm Noncommercial 1.0.0.
(function () {
  var K = window.K, W = K.W, H = K.H, S = K.S, T = K.T, g = document.getElementById("fx").getContext("2d");
  var TITLE_Y = H * (T.title_y != null ? Number(T.title_y) : 0.17);
  window.COVER = {
    init: function () {
      var sh = g.createLinearGradient(0, 0, 0, TITLE_Y + 260 * S);
      sh.addColorStop(0, "rgba(10,8,6,0.75)"); sh.addColorStop(0.7, "rgba(10,8,6,0.45)"); sh.addColorStop(1, "rgba(10,8,6,0)");
      g.fillStyle = sh; g.fillRect(0, 0, W, TITLE_Y + 260 * S);
      if (T.brand) {
        var f = K.font("CG", "500", "normal", 120 * S), k = K.fit(g, String(T.brand), f, 6 * S, W * 0.86);
        K.text(g, String(T.brand), W / 2, TITLE_Y, K.font("CG", "500", "normal", 120 * S * k), 6 * S, "#f6eee4");
      }
      if (T.tagline) {
        var f2 = K.font("CG", "400", "italic", 62 * S), k2 = K.fit(g, String(T.tagline), f2, 1 * S, W * 0.84);
        K.text(g, String(T.tagline), W / 2, TITLE_Y + 96 * S, K.font("CG", "400", "italic", 62 * S * k2), 1 * S, "#ffd282");
      }
    },
    render: function () {},
  };
})();
