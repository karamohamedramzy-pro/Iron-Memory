// الذاكرة الحديدية - تأكيدات، قائمة النقاط الثلاث، سلايد الخدمات، ساعة الصفحة الرئيسية وخلفية متغيرة
(function () {
  // ---------- تأكيد الحذف وإلغاء المشاركة والإرسال الخارجي ----------
  document.querySelectorAll('.confirm-delete').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('هل أنت متأكد من حذف هذا العنصر؟ لا يمكن التراجع.')) e.preventDefault();
    });
  });
  document.querySelectorAll('.confirm-unshare').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('سيتم إلغاء مشاركة هذه الملاحظة مع هذا الشخص. متابعة؟')) e.preventDefault();
    });
  });
  var pushForm = document.querySelector('.confirm-push');
  if (pushForm) {
    pushForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم إرسال كل بياناتك إلى الخادم الخارجي المُعدّ في الإعدادات. متابعة؟')) e.preventDefault();
    });
  }
  var pullForm = document.querySelector('.confirm-pull');
  if (pullForm) {
    pullForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم جلب البيانات من الخادم الخارجي واستيرادها محلياً. قد تتكرر السجلات. متابعة؟')) e.preventDefault();
    });
  }

  // ---------- قائمة النقاط الثلاث (⋮) في بطاقات الملاحظات ----------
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

  // ---------- سلايد الخدمات: فتح / إغلاق ---------- 
  var layout = document.getElementById('servicesLayout');
  if (layout) {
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
  }

  // ---------- الصفحة الرئيسية: ساعة حية (تاريخ + ساعة:دقائق:ثوانٍ) ----------
  var clockEl = document.getElementById('heroClock');
  var dateEl = document.getElementById('heroDate');
  if (clockEl || dateEl) {
    var locales = { ar: 'ar-DZ', en: 'en-GB', fr: 'fr-FR' };
    var loc = locales[document.documentElement.lang] || 'ar-DZ';
    function tick() {
      var now = new Date();
      if (clockEl) {
        clockEl.textContent = now.toLocaleTimeString(loc, { hour12: false });
      }
      if (dateEl) {
        dateEl.textContent = now.toLocaleDateString(loc, {
          weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
        });
      }
    }
    tick();
    setInterval(tick, 1000);
  }

  // ---------- الصفحة الرئيسية: خلفية متغيرة كل 5 ثوانٍ + زر تغيير + فيديو ----------
  var bgA = document.getElementById('heroBgA');
  var bgB = document.getElementById('heroBgB');
  if (bgA && bgB) {
    var images = ['/static/images/hero1.svg', '/static/images/hero2.svg',
                  '/static/images/hero3.svg', '/static/images/hero4.svg'];
    var layers = [bgA, bgB];
    var activeLayer = 0;
    var index = 0;
    var video = document.getElementById('heroVideo');
    var videoBtn = document.getElementById('heroVideoBtn');
    var videoOn = false;

    // تحميل مسبق للصور حتى لا يظهر وميض عند التبديل
    images.forEach(function (src) { var im = new Image(); im.src = src; });

    // مؤشرات النقاط أسفل الهيرو
    var indicators = document.getElementById('heroIndicators');
    var dots = [];
    if (indicators) {
      images.forEach(function (_, i) {
        var d = document.createElement('button');
        d.type = 'button';
        d.className = 'hero-dot' + (i === 0 ? ' active' : '');
        d.setAttribute('aria-label', 'Background ' + (i + 1));
        d.addEventListener('click', function () { show(i); restartAuto(); });
        indicators.appendChild(d);
        dots.push(d);
      });
    }

    function show(i) {
      index = ((i % images.length) + images.length) % images.length;
      var nextLayer = 1 - activeLayer;
      layers[nextLayer].style.backgroundImage = 'url("' + images[index] + '")';
      layers[nextLayer].classList.add('active');
      layers[activeLayer].classList.remove('active');
      activeLayer = nextLayer;
      dots.forEach(function (d, di) { d.classList.toggle('active', di === index); });
    }

    bgA.style.backgroundImage = 'url("' + images[0] + '")';

    var timer = null;
    function restartAuto() {
      if (timer) clearInterval(timer);
      timer = setInterval(function () { if (!videoOn) show(index + 1); }, 5000);
    }
    restartAuto();

    var changeBtn = document.getElementById('heroChangeBtn');
    if (changeBtn) {
      changeBtn.addEventListener('click', function () {
        if (videoOn && videoBtn) videoBtn.click();
        show(index + 1);
        restartAuto();
      });
    }

    if (video && videoBtn) {
      videoBtn.addEventListener('click', function () {
        videoOn = !videoOn;
        video.classList.toggle('active', videoOn);
        var isAr = document.documentElement.lang === 'ar';
        if (videoOn) {
          video.play().catch(function () { /* يحتاج تفاعل المستخدم - الضغطة نفسها تفاعل */ });
          videoBtn.innerHTML = '&#9632; ' + (isAr ? 'إيقاف الفيديو' : document.documentElement.lang === 'fr' ? 'Arrêter la vidéo' : 'Stop Video');
        } else {
          video.pause();
          videoBtn.innerHTML = '&#9654; ' + (isAr ? 'فيديو الخلفية' : document.documentElement.lang === 'fr' ? "Vidéo d'arrière-plan" : 'Background Video');
        }
      });
    }
  }
})();
