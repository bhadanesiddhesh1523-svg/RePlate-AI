export interface ContrastPair {
  name: string;
  fgName: string;
  fgHex: string;
  bgName: string;
  bgHex: string;
  surface: "paper" | "night";
  requiredRatio: number;
}

function channelToLinear(c: number): number {
  const srgb = c / 255;
  return srgb <= 0.03928 ? srgb / 12.92 : ((srgb + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const r = Number.parseInt(clean.slice(0, 2), 16);
  const g = Number.parseInt(clean.slice(2, 4), 16);
  const b = Number.parseInt(clean.slice(4, 6), 16);
  return (
    0.2126 * channelToLinear(r) +
    0.7152 * channelToLinear(g) +
    0.0722 * channelToLinear(b)
  );
}

export function contrastRatio(fgHex: string, bgHex: string): number {
  const l1 = relativeLuminance(fgHex);
  const l2 = relativeLuminance(bgHex);
  const hi = Math.max(l1, l2);
  const lo = Math.min(l1, l2);
  return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
}

export const DESIGN_CONTRAST_PAIRS: ContrastPair[] = [
  { name: "Primary text on paper", fgName: "--ink", fgHex: "#17140F", bgName: "--paper", bgHex: "#F4EFE4", surface: "paper", requiredRatio: 4.5 },
  { name: "Muted text on paper", fgName: "--ink-soft", fgHex: "#4A443A", bgName: "--paper", bgHex: "#F4EFE4", surface: "paper", requiredRatio: 4.5 },
  { name: "Primary text on raised", fgName: "--ink", fgHex: "#17140F", bgName: "--bg-raised", bgHex: "#FBF8F1", surface: "paper", requiredRatio: 4.5 },
  { name: "Primary text on sunk", fgName: "--ink", fgHex: "#17140F", bgName: "--paper-sunk", bgHex: "#EBE4D4", surface: "paper", requiredRatio: 4.5 },
  { name: "Ink on turmeric", fgName: "--ink", fgHex: "#17140F", bgName: "--turmeric", bgHex: "#F2B01E", surface: "paper", requiredRatio: 4.5 },
  { name: "Paper on chili", fgName: "--paper", fgHex: "#F4EFE4", bgName: "--chili", bgHex: "#C8381E", surface: "paper", requiredRatio: 4.5 },
  { name: "Chili text on paper", fgName: "--chili", fgHex: "#C8381E", bgName: "--paper", bgHex: "#F4EFE4", surface: "paper", requiredRatio: 4.5 },
  { name: "Paper on leaf", fgName: "--paper", fgHex: "#F4EFE4", bgName: "--leaf", bgHex: "#2E6B4A", surface: "paper", requiredRatio: 4.5 },
  { name: "Paper text on night", fgName: "--paper", fgHex: "#F4EFE4", bgName: "--night", bgHex: "#1A1712", surface: "night", requiredRatio: 4.5 },
  { name: "Night muted on night", fgName: "--fg-muted", fgHex: "#BDB5A3", bgName: "--night", bgHex: "#1A1712", surface: "night", requiredRatio: 4.5 },
  { name: "Paper text on night-raised", fgName: "--paper", fgHex: "#F4EFE4", bgName: "--night-raised", bgHex: "#26221B", surface: "night", requiredRatio: 4.5 },
  { name: "Night muted on night-raised", fgName: "--fg-muted", fgHex: "#BDB5A3", bgName: "--night-raised", bgHex: "#26221B", surface: "night", requiredRatio: 4.5 },
];
