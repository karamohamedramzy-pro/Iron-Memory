// صفحة «من نحن»: تحديث رمز QR عند تعديل الرابط + زر نسخ الرابط.
// الرمز يُولَّد من قيمة الخانة نفسها (مسار /about/qr مع معامل url)،
// والنسخ يستعمل Clipboard API مع رجوع للأسلوب الكلاسيكي للهواتف القديمة.
document.addEventListener("DOMContentLoaded", function () {
  var input = document.getElementById("appLinkInput");
  var img = document.getElementById("qrImg");
  function refreshQr() {
    if (input && img) {
      var base = img.getAttribute("data-qr-base") || "/about/qr";
      img.src = base + "?url=" + encodeURIComponent(input.value.trim());
    }
  }
  if (input) {
    input.addEventListener("input", refreshQr);
    refreshQr();
  }

  var btn = document.getElementById("copyAppLinkBtn");
  if (!btn || !input) { return; }
  var msg = document.getElementById("copyMsg");
  function done(ok) {
    if (msg) {
      msg.textContent = ok ? btn.getAttribute("data-ok") : btn.getAttribute("data-fail");
    }
  }
  btn.addEventListener("click", function () {
    function fallbackCopy() {
      var ok = false;
      try {
        input.select();
        input.setSelectionRange(0, input.value.length);
        ok = document.execCommand("copy");
      } catch (e) { ok = false; }
      done(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(input.value).then(function () { done(true); }, fallbackCopy);
    } else {
      fallbackCopy();
    }
  });
});
