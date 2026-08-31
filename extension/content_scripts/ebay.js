// Fills the eBay "sell" form from a Lister listing. NEVER clicks "List it" /
// "Publish" - only fills fields and, if present, clicks an explicit
// "Save for later" (draft) control. eBay's DOM changes over time; adjust
// SELECTORS below if fields stop being found (check the console for warnings).
const SELECTORS = {
  title: 'input[name="title"], input#title-input, textarea[name="title"]',
  description: 'iframe#desc_ifr, textarea[name="description"], div[data-testid="description-editor"]',
  price: 'input[name="price"], input#price-input',
  saveDraftButton: 'button[data-testid="save-for-later-button"], button[aria-label*="Save for later" i]',
};

const FORBIDDEN_BUTTON_TEXT = /\b(list it|publish|submit listing)\b/i;

function setNativeValue(el, value) {
  const proto = Object.getPrototypeOf(el);
  const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
  setter ? setter.call(el, value) : (el.value = value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

function showBanner(text) {
  const banner = document.createElement("div");
  banner.textContent = text;
  Object.assign(banner.style, {
    position: "fixed", top: "10px", right: "10px", zIndex: 999999,
    background: "#2b6cb0", color: "white", padding: "10px 14px",
    borderRadius: "6px", fontFamily: "sans-serif", fontSize: "13px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.2)", maxWidth: "320px",
  });
  document.body.appendChild(banner);
  setTimeout(() => banner.remove(), 8000);
}

function waitForElement(selector, timeoutMs = 15000) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(selector);
    if (existing) return resolve(existing);
    const observer = new MutationObserver(() => {
      const el = document.querySelector(selector);
      if (el) {
        observer.disconnect();
        resolve(el);
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    setTimeout(() => {
      observer.disconnect();
      reject(new Error(`Timed out waiting for ${selector}`));
    }, timeoutMs);
  });
}

function fillDescription(el, text) {
  if (el.tagName === "IFRAME") {
    // eBay's rich text editor is inside an iframe (TinyMCE-style).
    const doc = el.contentDocument;
    if (doc?.body) {
      doc.body.innerHTML = text.replace(/\n/g, "<br>");
    }
  } else {
    setNativeValue(el, text);
  }
}

async function fillFromPendingListing() {
  const key = "lister_pending_ebay";
  const stored = await chrome.storage.local.get(key);
  const listing = stored[key];
  if (!listing) return;

  try {
    const titleEl = await waitForElement(SELECTORS.title);
    setNativeValue(titleEl, listing.title ?? "");

    const descEl = await waitForElement(SELECTORS.description);
    fillDescription(descEl, listing.description ?? "");

    if (listing.price) {
      try {
        const priceEl = await waitForElement(SELECTORS.price, 5000);
        setNativeValue(priceEl, listing.price);
      } catch {
        console.warn("[Lister] price field not found, skipping");
      }
    }

    showBanner("Lister filled the title/description/price. Review and save for later yourself.");

    const draftBtn = document.querySelector(SELECTORS.saveDraftButton);
    if (draftBtn && !FORBIDDEN_BUTTON_TEXT.test(draftBtn.textContent || "")) {
      draftBtn.click();
      chrome.runtime.sendMessage({ type: "LISTER_MARK_POSTED", id: listing.id });
      showBanner("Saved as a draft on eBay.");
    }
  } catch (err) {
    console.warn("[Lister] Could not fill eBay form:", err);
    showBanner("Lister couldn't find the eBay form fields - selectors may need updating.");
  } finally {
    await chrome.storage.local.remove(key);
  }
}

fillFromPendingListing();
