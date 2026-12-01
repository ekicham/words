'use strict';

(() => {
  if (location.hostname !== 'words.westlake.sarl') return;

  const inRegularPractice = () => document.body.matches('.practicing:not(.focus-mode)');
  const observePractice = new MutationObserver(() => {
    if (!data?.practice_ads_enabled || !inRegularPractice()) return;
    observePractice.disconnect();

    // The app rebuilds #main when the next word appears. Keep one ad per document.
    const panel = document.createElement('aside');
    panel.className = 'card practice-ad';
    panel.setAttribute('aria-label', '广告');
    panel.innerHTML = `
      <p class="practice-ad-label">广告</p>
      <ins class="adsbygoogle"
        data-ad-client="ca-pub-8207779071454540"
        data-ad-slot="2918747619"
        data-ad-format="auto"
        data-full-width-responsive="true"
        data-tag-for-age-treatment="1"></ins>
      <p class="practice-ad-label"><a href="/guide#advertising-privacy">广告隐私说明</a></p>
    `;
    $('#main').after(panel);

    const observeAd = new IntersectionObserver(entries => {
      if (!inRegularPractice() || !entries.some(entry => entry.isIntersecting)) return;
      observeAd.disconnect();
      const script = document.createElement('script');
      script.async = true;
      script.crossOrigin = 'anonymous';
      script.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8207779071454540';
      document.head.append(script);
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    });
    observeAd.observe(panel);
  });
  observePractice.observe(document.body, {attributes: true, attributeFilter: ['class']});
})();
