"use client";

import "leaflet/dist/leaflet.css";
import { useEffect, useRef, useState } from "react";
import { List, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface CoarseMapPin {
  id: string;
  ticketCode: string;
  title: string;
  areaLabel: string;
  publicLat: number | null;
  publicLon: number | null;
  distanceKm?: number | null;
  urgencyLabel: string;
}

const DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

export function RescueMap({
  pins,
  onSelectPin,
}: {
  pins: CoarseMapPin[];
  onSelectPin?: (id: string) => void;
}) {
  const [mode, setMode] = useState<"map" | "list">("map");
  const [mapReady, setMapReady] = useState(false);
  const [mapFailed, setMapFailed] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const geoPins = pins.filter(
    (p): p is CoarseMapPin & { publicLat: number; publicLon: number } =>
      typeof p.publicLat === "number" && typeof p.publicLon === "number"
  );

  useEffect(() => {
    if (mode !== "map" || geoPins.length === 0 || !containerRef.current) {
      return;
    }

    let cancelled = false;
    let cleanupMap: (() => void) | undefined;

    async function initLeaflet() {
      try {
        const L = await import("leaflet");
        if (cancelled || !containerRef.current) return;

        const center: [number, number] = [geoPins[0].publicLat, geoPins[0].publicLon];
        const map = L.map(containerRef.current, {
          center,
          zoom: 12,
          scrollWheelZoom: false,
        });

        const tileUrl = process.env.NEXT_PUBLIC_MAP_TILE_URL || DEFAULT_TILE_URL;
        L.tileLayer(tileUrl, {
          attribution: "&copy; OpenStreetMap contributors",
          maxZoom: 18,
        }).addTo(map);

        for (const pin of geoPins) {
          const marker = L.circleMarker([pin.publicLat, pin.publicLon], {
            radius: 9,
            color: "#17140F",
            weight: 2,
            fillColor: "#F2B01E",
            fillOpacity: 0.9,
          }).addTo(map);

          const popup = document.createElement("div");
          const strong = document.createElement("strong");
          strong.textContent = pin.ticketCode;
          popup.appendChild(strong);
          popup.appendChild(document.createElement("br"));
          popup.appendChild(document.createTextNode(pin.title));
          popup.appendChild(document.createElement("br"));
          popup.appendChild(document.createTextNode(`${pin.areaLabel} (~1 km area)`));
          marker.bindPopup(popup);
          if (onSelectPin) {
            marker.on("click", () => onSelectPin(pin.id));
          }
        }

        setMapReady(true);
        setMapFailed(false);
        cleanupMap = () => {
          map.remove();
        };
      } catch {
        if (!cancelled) {
          setMapFailed(true);
          setMode("list");
        }
      }
    }

    void initLeaflet();
    return () => {
      cancelled = true;
      cleanupMap?.();
    };
  }, [mode, geoPins, onSelectPin]);

  const showList = mode === "list" || mapFailed || geoPins.length === 0;

  return (
    <section
      aria-label="Coarse pickup area map"
      className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <div>
          <h2 className="font-display text-lg font-bold tracking-tight">
            Coarse pickup area (~1 km)
          </h2>
          <p className="text-xs text-fg-muted">
            Exact addresses are withheld until a request is accepted or assigned.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant={showList ? "secondary" : "primary"}
            onClick={() => setMode("map")}
            disabled={geoPins.length === 0 || mapFailed}
          >
            <MapPin className="h-4 w-4" aria-hidden="true" />
            <span>Map view</span>
          </Button>
          <Button
            size="sm"
            variant={showList ? "primary" : "secondary"}
            onClick={() => setMode("list")}
          >
            <List className="h-4 w-4" aria-hidden="true" />
            <span>List fallback</span>
          </Button>
        </div>
      </div>

      {!showList && (
        <div className="mt-3">
          <div
            ref={containerRef}
            className="h-64 w-full rounded-[2px] border border-border-strong bg-bg-sunk"
            aria-label="OpenStreetMap coarse pickup locations"
          />
          {!mapReady && (
            <p className="mt-2 font-mono text-xs text-fg-muted">
              Loading OpenStreetMap tiles...
            </p>
          )}
          <p className="mt-2 text-xs text-fg-muted">
            Map data &copy; OpenStreetMap contributors. Use List fallback for keyboard navigation.
          </p>
        </div>
      )}

      {showList && (
        <ul className="mt-3 flex flex-col gap-2">
          {pins.map((pin) => (
            <li
              key={pin.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-border bg-bg p-2.5 text-sm"
            >
              <div>
                <span className="font-mono text-xs font-semibold text-fg-muted">
                  {pin.ticketCode}
                </span>{" "}
                <span className="font-semibold text-fg">{pin.title}</span>
                <p className="text-xs text-fg-muted">
                  {pin.areaLabel}
                  {typeof pin.publicLat === "number" && typeof pin.publicLon === "number"
                    ? ` · coarse (${pin.publicLat.toFixed(2)}, ${pin.publicLon.toFixed(2)})`
                    : " · coordinates not provided"}
                </p>
              </div>
              <div className="flex items-center gap-2 font-mono text-xs tabular-nums">
                {typeof pin.distanceKm === "number" && (
                  <span>{pin.distanceKm.toFixed(1)} km</span>
                )}
                <span className="rounded-[2px] border border-border px-2 py-0.5 uppercase">
                  {pin.urgencyLabel}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
