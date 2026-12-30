const PAIRS = [
  { name: "Primary text on paper", fg: "#17140F", bg: "#F4EFE4", required: 4.5 },
  { name: "Muted text on paper", fg: "#4A443A", bg: "#F4EFE4", required: 4.5 },
  { name: "Primary text on raised", fg: "#17140F", bg: "#FBF8F1", required: 4.5 },
  { name: "Primary text on sunk", fg: "#17140F", bg: "#EBE4D4", required: 4.5 },
  { name: "Ink on turmeric", fg: "#17140F", bg: "#F2B01E", required: 4.5 },
  { name: "Paper on chili", fg: "#F4EFE4", bg: "#C8381E", required: 4.5 },
  { name: "Chili text on paper", fg: "#C8381E", bg: "#F4EFE4", required: 4.5 },
  { name: "Paper on leaf", fg: "#F4EFE4", bg: "#2E6B4A", required: 4.5 },
  { name: "Paper text on night", fg: "#F4EFE4", bg: "#1A1712", required: 4.5 },
  { name: "Night muted on night", fg: "#BDB5A3", bg: "#1A1712", required: 4.5 },
  { name: "Paper text on night-raised", fg: "#F4EFE4", bg: "#26221B", required: 4.5 },
  { name: "Night muted on night-raised", fg: "#BDB5A3", bg: "#26221B", required: 4.5 },
];

function linear(c) {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

function lum(hex) {
  const h = hex.replace("#", "");
  return (
    0.2126 * linear(parseInt(h.slice(0, 2), 16)) +
    0.7152 * linear(parseInt(h.slice(2, 4), 16)) +
    0.0722 * linear(parseInt(h.slice(4, 6), 16))
  );
}

function ratio(fg, bg) {
  const l1 = lum(fg);
  const l2 = lum(bg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

let failed = false;
for (const p of PAIRS) {
  const r = ratio(p.fg, p.bg);
  const ok = r >= p.required;
  if (!ok) failed = true;
  console.log(`${ok ? "PASS" : "FAIL"} ${r.toFixed(2)}:1 ${p.name}`);
}

if (failed) {
  process.exit(1);
}
