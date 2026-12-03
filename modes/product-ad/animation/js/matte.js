// Motionboard · Product Ad pack · matte (multiplied over the cut): a short fade in and out, a soft shade at the
// top under the brand title from the hero shot on, and at the bottom under the credit in the tail.
// Required Notice: Copyright (c) 2026 Navjyot Nishant. PolyForm Noncommercial 1.0.0.
(function () {
  var K = window.K, W = K.W, H = K.H, T = K.T, g = document.getElementById("fx").getContext("2d");
  var TITLE_Y = T.title_y != null ? Number(T.title_y) : 0.17;
  function band(y0, y1, peak, a) {
    var gr = g.createLinearGradient(0, H * y0, 0, H * y1);
    gr.addColorStop(0, "rgba(0,0,0,0)"); gr.addColorStop(0.5, "rgba(0,0,0," + (peak * a).toFixed(4) + ")");
    gr.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = gr; g.fillRect(0, H * y0, W, H * (y1 - y0));
  }
  window.MATTE = {
    init: function () {},
    render: function (t) {
      g.fillStyle = "#fff"; g.fillRect(0, 0, W, H);
      var title = K.ss((t - K.TITLE + 0.2) / 0.8);
      if (title > 0) band(Math.max(0, TITLE_Y - 0.14), TITLE_Y + 0.16, 0.55, title);
      if (String(T.credit || "on").toLowerCase() !== "off") {
        var cr = K.ss((t - K.CREDIT + 0.2) / 0.5);
        if (cr > 0) band(0.8, 1.0, 0.6, cr);
      }
      var m = K.ss(t / 0.25) * (1 - K.ss((t - (K.D - 0.6)) / 0.6));
      if (m < 1) { g.fillStyle = "rgba(0,0,0," + (1 - m).toFixed(4) + ")"; g.fillRect(0, 0, W, H); }
    },
  };
})();
