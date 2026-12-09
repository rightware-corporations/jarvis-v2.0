/* RIGHTWARE | R06-D | JARVIS native presentation preview.
 * Session only. No network, storage, credentials, app-state or handler changes.
 * Run again to remove. Use only in the authenticated JARVIS tab.
 */
(() => {
  "use strict";
  const ID = "rw-r06d-native-preview";
  const root = document.documentElement;
  const previous = document.getElementById(ID);
  if (previous) {
    previous.remove();
    root.removeAttribute("data-rw-r06d");
    document.getElementById(ID + "-brand")?.remove();
    console.info("R06-D: REMOVED");
    return;
  }
  if (!document.getElementById("rw-jarvis-visual") ||
      location.protocol !== "https:" && !["localhost","127.0.0.1"].includes(location.hostname)) {
    console.warn("R06-D: BLOCKED — expected authenticated JARVIS document with R06 overlay");
    return;
  }
  const css = `
html[data-rw-r06d] {
  --rw-r06d-loaded: 1;
  --background: 218 34% 5% !important;
  --foreground: 203 15% 83% !important;
  --card: 210 31% 10% !important;
  --card-foreground: 203 15% 83% !important;
  --primary: 155 37% 74% !important;
  --primary-foreground: 218 34% 5% !important;
  --accent: 155 37% 74% !important;
  --accent-foreground: 218 34% 5% !important;
  --border: 205 19% 24% !important;
  --ring: 155 37% 74% !important;
  color-scheme: dark;
}
html[data-rw-r06d] body {
  background-color: #080b10;
  -webkit-font-smoothing: antialiased;
}
html[data-rw-r06d] [data-winter-composer="true"] {
  background-color: #111820 !important;
  border-color: #35444b !important;
  border-radius: 18px !important;
  box-shadow: 0 0 0 1px #a5d6c31c, 0 14px 36px #0005 !important;
}
html[data-rw-r06d] [data-winter-composer="true"]:focus-within {
  border-color: #a5d6c3 !important;
  box-shadow: 0 0 0 1px #a5d6c340, 0 16px 38px #0005 !important;
}
html[data-rw-r06d] [data-testid="winter-composer-ice"][aria-hidden="true"],
html[data-rw-r06d] .winter-composer-hat[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-hat--md[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-hat--sm[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-hat--xs[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-ice[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-ice--sm[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-ice-defs[aria-hidden="true"],
html[data-rw-r06d] .winter-composer-ice-ring[aria-hidden="true"] {
  display: none !important;
}
html[data-rw-r06d] nav a[href*="?view="] {
  border-radius: 10px;
}
html[data-rw-r06d] nav a[href*="?view="][aria-current="page"] {
  box-shadow: inset 2px 0 #a5d6c3;
}
#rw-r06d-native-preview-brand {
  position: fixed; z-index: 3; pointer-events: none; user-select: none;
  display: flex; align-items: center; gap: 12px; white-space: nowrap;
  font: 600 11px/1 system-ui, sans-serif; letter-spacing: .16em;
  color: #a5d6c3;
}
#rw-r06d-native-preview-brand small {
  color: #9aadb3; font-size: 9px; font-weight: 400; letter-spacing: .09em;
}
@media (prefers-reduced-motion: no-preference) {
  html[data-rw-r06d] [data-winter-composer="true"] {
    transition: border-color 180ms ease, box-shadow 180ms ease;
  }
}
@media (prefers-reduced-motion: reduce) {
  html[data-rw-r06d] [data-winter-composer="true"] { transition: none !important; }
}
`;
  const style = document.createElement("style");
  style.id = ID;
  style.textContent = css;
  document.head.append(style);
  root.setAttribute("data-rw-r06d", "");
  if (getComputedStyle(root).getPropertyValue("--rw-r06d-loaded").trim() !== "1") {
    style.remove(); root.removeAttribute("data-rw-r06d");
    console.warn("R06-D: BLOCKED — browser style policy"); return;
  }
  // Add identity in unused toolbar space only. Never cover native controls.
  // No app DOM reparenting or event interception.
  const layout = [...document.querySelectorAll("button,[role=button]")]
    .find(e => e.textContent.trim() === "Layout" && e.getBoundingClientRect().height > 0);
  let branded = false;
  if (layout && innerWidth >= 720) {
    const r = layout.getBoundingClientRect();
    const x = r.right + 18, y = r.top + r.height / 2, w = 250;
    const points = [x+3,x+w/2,x+w-3];
    const rowSafe = r.top >= 0 && r.bottom < 90 && x+w < innerWidth-28 &&
      points.every(px => {
        const hit = document.elementFromPoint(px,y);
        return hit && !hit.closest("button,a,input,textarea,select,[role=button],[role=link],[role=menuitem],[contenteditable=true]") &&
          hit.getBoundingClientRect().height <= 100;
      });
    if (rowSafe) {
      const label = document.createElement("div");
      label.id = ID + "-brand";
      label.setAttribute("aria-hidden","true");
      label.style.left = x + "px"; label.style.top = y + "px";
      label.style.transform = "translateY(-50%)";
      const name = document.createElement("span"); name.textContent = "J A R V I S";
      const sub = document.createElement("small"); sub.textContent = "ISSA PERSONAL EDITION";
      label.append(name,sub); document.body.append(label); branded = true;
      // Remove floating label if viewport or scroll geometry changes.
      const removeLabel = () => label.remove();
      window.addEventListener("resize",removeLabel,{once:true});
      window.addEventListener("scroll",removeLabel,{once:true,capture:true});
    }
  }
  const result = {
    preview: "ACTIVE_THIS_TAB_ONLY",
    composer_matches: document.querySelectorAll('[data-winter-composer="true"]').length,
    native_navigation_links: document.querySelectorAll('nav a[href*="?view="]').length,
    toolbar_brand: branded ? "ADDED" : "SKIPPED_NO_SAFE_SPACE",
    network_requests_by_preview: 0,
    runtime_files_changed: 0,
    native_handlers_changed: 0,
    next: "Select non-winter Design and rightware-presence through native settings; verify actual voice/chat."
  };
  console.info("R06-D",JSON.stringify(result));
})();
