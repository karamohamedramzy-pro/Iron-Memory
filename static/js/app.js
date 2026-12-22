// الذاكرة الحديدية - تأكيد قبل الحذف والإرسال الخارجي + قائمة النقاط الثلاث ومشاركة الملاحظات
(function () {
  var deleteForms = document.querySelectorAll('.confirm-delete');
  deleteForms.forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('هل أنت متأكد من حذف هذا العنصر؟ لا يمكن التراجع.')) {
        e.preventDefault();
      }
    });
  });

  var unshareForms = document.querySelectorAll('.confirm-unshare');
  unshareForms.forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('سيتم إلغاء مشاركة هذه الملاحظة مع هذا الشخص. متابعة؟')) {
        e.preventDefault();
      }
    });
  });

  var pushForm = document.querySelector('.confirm-push');
  if (pushForm) {
    pushForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم إرسال كل بياناتك إلى الخادم الخارجي المُعدّ في الإعدادات. متابعة؟')) {
        e.preventDefault();
      }
    });
  }

  var pullForm = document.querySelector('.confirm-pull');
  if (pullForm) {
    pullForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم جلب البيانات من الخادم الخارجي واستيرادها محلياً. قد تتكرر السجلات. متابعة؟')) {
        e.preventDefault();
      }
    });
  }

  // --- قائمة النقاط الثلاث (⋮) في بطاقات الملاحظات ---
  var toggles = document.querySelectorAll('[data-menu-toggle]');
  toggles.forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var menu = document.getElementById(btn.getAttribute('data-menu-toggle'));
      if (!menu) return;
      var wasOpen = menu.classList.contains('open');
      document.querySelectorAll('.note-menu.open').forEach(function (m) {
        m.classList.remove('open');
      });
      if (!wasOpen) menu.classList.add('open');
    });
  });

  // إغلاق القائمة عند الضغط خارجها
  document.addEventListener('click', function () {
    document.querySelectorAll('.note-menu.open').forEach(function (m) {
      m.classList.remove('open');
    });
  });

  // --- فتح صندوق المشاركة وتحديد نوع الصلاحية من قائمة النقاط ---
  var shareOpeners = document.querySelectorAll('.share-open');
  shareOpeners.forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var box = document.getElementById(btn.getAttribute('data-target'));
      if (!box) return;
      box.classList.add('open');
      var select = box.querySelector('.share-permission');
      if (select) select.value = btn.getAttribute('data-permission') || 'read';
      var phoneInput = box.querySelector('input[name="phone"]');
      if (phoneInput) phoneInput.focus();
      // إغلاق قائمة النقاط بعد اختيار نوع المشاركة
      document.querySelectorAll('.note-menu.open').forEach(function (m) {
        m.classList.remove('open');
      });
    });
  });

  var shareClosers = document.querySelectorAll('.share-close');
  shareClosers.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var box = document.getElementById(btn.getAttribute('data-target'));
      if (box) box.classList.remove('open');
    });
  });
})();
