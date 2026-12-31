"use client";

import "leaflet/dist/leaflet.css";
import { useEffect, useMemo, useRef, useState } from "react";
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
  const [tilesLoaded, setTilesLoaded] = useState(false);
  const [mapFailed, setMapFailed] = useState(false);
  const [tileErrorMessage, setTileErrorMessage] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const onSelectPinRef = useRef(onSelectPin);

  useEffect(() => {
    onSelectPinRef.current = onSelectPin;
  }, [onSelectPin]);

  const pinSignature = useMemo(
    () =>
      pins
        .filter(
          (p): p is CoarseMapPin & { publicLat: number; publicLon: number } =>
            typeof p.publicLat === "number" &&
            Number.isFinite(p.publicLat) &&
            typeof p.publicLon === "number" &&
            Number.isFinite(p.publicLon)
        )
        .map(
          (p) =>
            `${p.id}:${p.publicLat.toFixed(4)}:${p.publicLon.toFixed(4)}:${p.ticketCode}:${p.title}:${p.areaLabel}`
        )
        .join("|"),
    [pins]
  );

  const geoPins = useMemo(
    () =>
      pins.filter(
        (p): p is CoarseMapPin & { publicLat: number; publicLon: number } =>
          typeof p.publicLat === "number" &&
          Number.isFinite(p.publicLat) &&
          typeof p.publicLon === "number" &&
          Number.isFinite(p.publicLon)
      ),
    // Depend on serialized coordinates/labels so parent array identity changes do not rebuild the map
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [pinSignature]
  );

  useEffect(() => {
    if (mode !== "map" || geoPins.length === 0 || !containerRef.current) {
      return;
    }

    let cancelled = false;
    let cleanupMap: (() => void) | undefined;

    setMapReady(false);
    setTilesLoaded(false);
    setTileErrorMessage(null);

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
        let tileErrorCount = 0;
        let anyTileLoaded = false;

        const tileLayer = L.tileLayer(tileUrl, {
          attribution: "&copy; OpenStreetMap contributors",
          maxZoom: 18,
          crossOrigin: true,
        });

        tileLayer.on("tileload", () => {
          anyTileLoaded = true;
          if (!cancelled) {
            setTilesLoaded(true);
            setTileErrorMessage(null);
          }
        });

        tileLayer.on("tileerror", () => {
          tileErrorCount += 1;
          if (!cancelled && tileErrorCount >= 3 && !anyTileLoaded) {
            setMapFailed(true);
            setTileErrorMessage(
              "Map tiles could not be loaded (network, firewall, or tile server unavailable). Showing the list fallback."
            );
            setMode("list");
          }
        });

        tileLayer.addTo(map);

        const latLngs: Array<[number, number]> = [];
        for (const pin of geoPins) {
          latLngs.push([pin.publicLat, pin.publicLon]);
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
          marker.on("click", () => {
            onSelectPinRef.current?.(pin.id);
          });
        }

        if (latLngs.length > 1) {
          map.fitBounds(L.latLngBounds(latLngs), {
            padding: [24, 24],
            maxZoom: 14,
          });
        }

        window.setTimeout(() => {
          if (!cancelled) {
            map.invalidateSize();
          }
        }, 120);

        setMapReady(true);
        setMapFailed(false);
        cleanupMap = () => {
          map.remove();
        };
      } catch {
        if (!cancelled) {
          setMapFailed(true);
          setTileErrorMessage(
            "Map component failed to initialize. Showing the list fallback."
          );
          setMode("list");
        }
      }
    }

    void initLeaflet();
    return () => {
      cancelled = true;
      cleanupMap?.();
    };
  }, [mode, geoPins]);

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
            onClick={() => {
              setMapFailed(false);
              setTileErrorMessage(null);
              setMode("map");
            }}
            disabled={geoPins.length === 0}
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

      {tileErrorMessage && (
        <p
          role="status"
          className="mt-3 rounded-[2px] border border-chili bg-bg-sunk px-3 py-2 text-xs text-[var(--danger-text)]"
        >
          {tileErrorMessage}
        </p>
      )}

      {!showList && (
        <div className="mt-3">
          <div
            ref={containerRef}
            className="h-64 w-full rounded-[2px] border border-border-strong bg-bg-sunk"
            aria-label="OpenStreetMap coarse pickup locations"
          />
          {(!mapReady || !tilesLoaded) && (
            <p role="status" className="mt-2 font-mono text-xs text-fg-muted">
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
          {pins.length === 0 ? (
            <li className="rounded-[2px] border border-border bg-bg p-3 text-xs text-fg-muted">
              No pickup areas to display.
            </li>
          ) : (
            pins.map((pin) => (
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
            ))
          )}
        </ul>
      )}
    </section>
  );
}
