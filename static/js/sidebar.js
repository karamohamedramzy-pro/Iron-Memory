// السلايد الجانبي للخدمات: فتح / إغلاق مع حفظ الاختيار في localStorage.
(function () {
  var layout = document.getElementById('servicesLayout');
  if (!layout) return;
  try {
    if (localStorage.getItem('iron_sidebar_closed') === '1') layout.classList.add('closed');
  } catch (err) { /* localStorage اختياري */ }
  document.querySelectorAll('.services-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () {
      layout.classList.toggle('closed');
      try {
        localStorage.setItem('iron_sidebar_closed', layout.classList.contains('closed') ? '1' : '0');
      } catch (err) { /* تجاهل */ }
    });
  });
})();
