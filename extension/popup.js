const LISTER_API_BASE = "http://localhost:8010";
const listEl = document.getElementById("list");

const SITE_URLS = {
  vinted: "https://www.vinted.co.uk/items/new",
  // eBay has no single static "new listing" form URL like Vinted - selling starts
  // in Seller Hub, where you search/match a category before reaching the actual
  // title/description/price fields. The content script waits for those fields to
  // appear on whichever page you land on, however many clicks that takes.
  ebay: "https://www.ebay.co.uk/sh/lst/active",
};

async function loadReadyListings() {
  try {
    const res = await fetch(`${LISTER_API_BASE}/listings?status=reviewed_ready`);
    const listings = await res.json();
    render(listings);
  } catch (err) {
    listEl.innerHTML = `<p class="empty">Can't reach Lister backend at ${LISTER_API_BASE}. Is it running?</p>`;
  }
}

function render(listings) {
  if (!listings.length) {
    listEl.innerHTML = '<p class="empty">No listings marked "reviewed_ready" yet. Approve some in the Lister web UI first.</p>';
    return;
  }
  listEl.innerHTML = "";
  for (const listing of listings) {
    const div = document.createElement("div");
    div.className = "listing";
    div.innerHTML = `
      <div class="platform">${listing.platform}</div>
      <div class="title">${listing.title ?? "(untitled)"}</div>
      <button data-id="${listing.id}" data-platform="${listing.platform}">Open ${listing.platform} & fill draft</button>
    `;
    div.querySelector("button").addEventListener("click", () => openAndFill(listing));
    listEl.appendChild(div);
  }
}

async function openAndFill(listing) {
  // Stash the listing payload for the content script to pick up once the tab loads.
  // Includes a timestamp so the content script can give up after a while if the
  // user navigates away entirely instead of retrying forever.
  await chrome.storage.local.set({
    [`lister_pending_${listing.platform}`]: { ...listing, stashedAt: Date.now() },
  });
  const url = SITE_URLS[listing.platform];
  if (url) {
    chrome.tabs.create({ url });
  }
}

loadReadyListings();
