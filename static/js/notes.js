// قائمة النقاط الثلاث (⋮) في بطاقات الملاحظات وصندوق المشاركة بالهاتف.
(function () {
  document.querySelectorAll('[data-menu-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var menu = document.getElementById(btn.getAttribute('data-menu-toggle'));
      if (!menu) return;
      var wasOpen = menu.classList.contains('open');
      document.querySelectorAll('.note-menu.open').forEach(function (m) { m.classList.remove('open'); });
      if (!wasOpen) menu.classList.add('open');
    });
  });
  document.addEventListener('click', function () {
    document.querySelectorAll('.note-menu.open').forEach(function (m) { m.classList.remove('open'); });
  });
  document.querySelectorAll('.share-open').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var box = document.getElementById(btn.getAttribute('data-target'));
      if (!box) return;
      box.classList.add('open');
      var select = box.querySelector('.share-permission');
      if (select) select.value = btn.getAttribute('data-permission') || 'read';
      var phoneInput = box.querySelector('input[name="phone"]');
      if (phoneInput) phoneInput.focus();
      document.querySelectorAll('.note-menu.open').forEach(function (m) { m.classList.remove('open'); });
    });
  });
  document.querySelectorAll('.share-close').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var box = document.getElementById(btn.getAttribute('data-target'));
      if (box) box.classList.remove('open');
    });
  });
})();
