/* Privacy-first optional GA4 integration. No ID means no banner and no tracking. */
(() => {
  "use strict";
  const measurementId = window.ADP_GOOGLE_ANALYTICS_ID;
  if (!measurementId || !/^G-[A-Z0-9]{5,20}$/.test(measurementId)) return;

  const storageKey = "adp-docs-analytics-consent-v1";
  let savedChoice = null;
  try {
    savedChoice = window.localStorage.getItem(storageKey);
  } catch (_error) {
    // Storage can be unavailable in hardened/private browser contexts.
  }

  function enableAnalytics() {
    if (window.__adpAnalyticsLoaded) return;
    window.__adpAnalyticsLoaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function gtag() { window.dataLayer.push(arguments); };
    window.gtag("consent", "default", {
      analytics_storage: "denied",
      ad_storage: "denied",
      ad_user_data: "denied",
      ad_personalization: "denied"
    });
    window.gtag("consent", "update", {
      analytics_storage: "granted",
      ad_storage: "denied",
      ad_user_data: "denied",
      ad_personalization: "denied"
    });
    window.gtag("js", new Date());
    window.gtag("config", measurementId, {
      anonymize_ip: true,
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      send_page_view: true
    });
    const script = document.createElement("script");
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(measurementId)}`;
    document.head.appendChild(script);
  }

  if (savedChoice === "accepted") {
    enableAnalytics();
    return;
  }
  if (savedChoice === "rejected") return;

  function showConsentPrompt() {
    if (!document.body || document.getElementById("adp-analytics-consent")) return;
    const banner = document.createElement("section");
    banner.id = "adp-analytics-consent";
    banner.setAttribute("role", "dialog");
    banner.setAttribute("aria-label", "Analytics consent");
    banner.innerHTML = `
      <div class="adp-consent-copy">
        <strong>Help improve these docs?</strong>
        <p>Optional Google Analytics measures documentation visits. It is not used by the parser and does not collect document contents. No analytics runs unless you accept.</p>
      </div>
      <div class="adp-consent-actions">
        <button type="button" data-choice="reject">Reject</button>
        <button type="button" data-choice="accept">Accept analytics</button>
      </div>`;
    banner.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-choice]");
      if (!button) return;
      const accepted = button.dataset.choice === "accept";
      try {
        window.localStorage.setItem(storageKey, accepted ? "accepted" : "rejected");
      } catch (_error) {
        // The current-page choice still applies even when persistence is blocked.
      }
      banner.remove();
      if (accepted) enableAnalytics();
    });
    document.body.appendChild(banner);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", showConsentPrompt, { once: true });
  } else {
    showConsentPrompt();
  }
})();
