"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { FoodJourney } from "@/components/rescue/food-journey";
import { HandoverStub } from "@/components/rescue/handover-stub";
import { QuantityLedger } from "@/components/rescue/quantity-ledger";
import { RescueMap } from "@/components/rescue/rescue-map";
import { RescueTicket } from "@/components/rescue/rescue-ticket";
import type { UrgencyLevel } from "@/components/rescue/rescue-clock";
import type { ShellRole } from "@/components/shell/nav-config";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StatusBadge, type StatusBadgeVariant } from "@/components/ui/status-badge";

interface DemoListing {
  id: string;
  ticket_code: string;
  donor_name: string;
  title: string;
  description: string;
  category: string;
  diet_type: "Veg" | "Non-Veg" | "Vegan" | "Mixed";
  quantity_total: number;
  quantity_available: number;
  unit: string;
  lifecycle_status: "draft" | "published" | "closed" | "incident_review";
  urgency_level: UrgencyLevel;
  area_label: string;
  public_lat: number | null;
  public_lon: number | null;
  pickup_start_at: string;
  pickup_end_at: string;
  storage_condition: string;
  allergens: string[];
  handling_declaration: boolean;
}

interface DemoRequest {
  id: string;
  listing_id: string;
  ticket_code: string;
  ngo_name: string;
  requested_quantity: number;
  unit: string;
  status: "pending" | "accepted" | "rejected" | "cancelled";
  message: string;
}

interface DemoDelivery {
  id: string;
  ticket_code: string;
  listing_title: string;
  pickup_area_label: string;
  dropoff_area_label: string;
  status:
    | "assigned"
    | "accepted_by_volunteer"
    | "pickup_arrived"
    | "pickup_verified"
    | "in_transit"
    | "completed";
  collector_type: string;
}

interface DemoReviewItem {
  id: string;
  kind: "donor" | "ngo" | "volunteer";
  name: string;
  area: string;
  status: "submitted" | "approved" | "rejected";
  note: string;
}

interface DemoIncident {
  id: string;
  ticket_code: string;
  category: string;
  description: string;
  status: "open" | "resolved" | "dismissed";
}

interface DemoAuditEntry {
  id: string;
  actor: string;
  action: string;
  detail: string;
  at: string;
}

interface DemoSnapshotApi {
  is_demo: boolean;
  notice: string;
  cached: boolean;
  server_time: string;
  listings: Array<{
    id: string;
    ticket_code: string;
    donor_name: string;
    title: string;
    description: string | null;
    category: string;
    diet_type: string;
    quantity_total: number;
    quantity_available: number;
    unit: string;
    lifecycle_status: string;
    urgency_level: UrgencyLevel;
    area_label: string;
    public_lat: number | null;
    public_lon: number | null;
    pickup_start_at: string;
    pickup_end_at: string;
    storage_condition: string | null;
    allergens: string[];
    handling_declaration: boolean;
  }>;
  requests: Array<{
    id: string;
    listing_id: string;
    ticket_code: string;
    ngo_name: string;
    requested_quantity: number;
    unit: string;
    status: string;
    message: string | null;
  }>;
  deliveries: Array<{
    id: string;
    ticket_code: string;
    listing_title: string;
    pickup_area_label: string;
    dropoff_area_label: string;
    status: string;
    collector_type: string;
  }>;
}

const DEMO_PICKUP_OTP = "482910";
const DEMO_DROPOFF_OTP = "739204";

function makeIsoOffset(minutes: number): string {
  return new Date(Date.now() + minutes * 60_000).toISOString();
}

function buildFallbackListings(): DemoListing[] {
  return [
    {
      id: "demo-101",
      ticket_code: "RB-DEMO-101",
      donor_name: "DEMO Kitchen Nashik",
      title: "DEMO Steamed rice & dal tadka",
      description: "Synthetic DEMO listing from lunch buffet.",
      category: "cooked_meal",
      diet_type: "Veg",
      quantity_total: 25,
      quantity_available: 15,
      unit: "kg",
      lifecycle_status: "published",
      urgency_level: "open",
      area_label: "Nashik, Maharashtra (~1 km)",
      public_lat: 20.01,
      public_lon: 73.76,
      pickup_start_at: makeIsoOffset(-15),
      pickup_end_at: makeIsoOffset(180),
      storage_condition: "Hot-held covered steel vessels (DEMO)",
      allergens: ["dairy"],
      handling_declaration: true,
    },
    {
      id: "demo-102",
      ticket_code: "RB-DEMO-102",
      donor_name: "DEMO Kitchen Nashik",
      title: "DEMO Chapati & mixed veg curry",
      description: "Synthetic DEMO listing nearing tight pickup window.",
      category: "cooked_meal",
      diet_type: "Veg",
      quantity_total: 18,
      quantity_available: 18,
      unit: "kg",
      lifecycle_status: "published",
      urgency_level: "tight",
      area_label: "Nashik, Maharashtra (~1 km)",
      public_lat: 20.01,
      public_lon: 73.76,
      pickup_start_at: makeIsoOffset(-30),
      pickup_end_at: makeIsoOffset(65),
      storage_condition: "Insulated thermal box (DEMO)",
      allergens: ["gluten"],
      handling_declaration: true,
    },
    {
      id: "demo-103",
      ticket_code: "RB-DEMO-103",
      donor_name: "DEMO Hotel Panchavati",
      title: "DEMO Sealed dinner boxes",
      description: "Synthetic DEMO critical-window packaged meals.",
      category: "packaged_food",
      diet_type: "Mixed",
      quantity_total: 24,
      quantity_available: 12,
      unit: "pack",
      lifecycle_status: "published",
      urgency_level: "critical",
      area_label: "Nashik, Maharashtra (~1 km)",
      public_lat: 20.01,
      public_lon: 73.79,
      pickup_start_at: makeIsoOffset(-60),
      pickup_end_at: makeIsoOffset(25),
      storage_condition: "Ambient dry rack, original label intact (DEMO)",
      allergens: [],
      handling_declaration: true,
    },
    {
      id: "demo-104",
      ticket_code: "RB-DEMO-104",
      donor_name: "DEMO Hotel Panchavati",
      title: "DEMO Morning bakery loaves",
      description: "Synthetic DEMO completed rescue for journey preview.",
      category: "bakery",
      diet_type: "Vegan",
      quantity_total: 20,
      quantity_available: 0,
      unit: "pack",
      lifecycle_status: "closed",
      urgency_level: "closed",
      area_label: "Nashik, Maharashtra (~1 km)",
      public_lat: 20.01,
      public_lon: 73.79,
      pickup_start_at: makeIsoOffset(-180),
      pickup_end_at: makeIsoOffset(-60),
      storage_condition: "Sealed food-grade crates (DEMO)",
      allergens: ["gluten"],
      handling_declaration: true,
    },
  ];
}

function normalizeDiet(raw: string): "Veg" | "Non-Veg" | "Vegan" | "Mixed" {
  if (raw === "Non-Veg" || raw === "Vegan" || raw === "Mixed") return raw;
  return "Veg";
}

function badgeForListing(item: DemoListing): { variant: StatusBadgeVariant; label: string } {
  if (item.lifecycle_status === "draft") return { variant: "draft", label: "Draft" };
  if (item.lifecycle_status === "closed") return { variant: "closed", label: "Closed" };
  if (item.lifecycle_status === "incident_review") {
    return { variant: "critical", label: "Incident review" };
  }
  if (item.urgency_level === "critical") return { variant: "critical", label: "Critical" };
  if (item.urgency_level === "tight") return { variant: "tight", label: "Tight" };
  return { variant: "open", label: "Open" };
}

function timestampIst(): string {
  return new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(new Date());
}

export function DemoWorkspace({ initialRole }: { initialRole: ShellRole }) {
  const [role, setRole] = useState<ShellRole>(initialRole);
  const [sourceLabel, setSourceLabel] = useState<string>("Loading DEMO snapshot...");
  const [listings, setListings] = useState<DemoListing[]>(() => buildFallbackListings());
  const [requests, setRequests] = useState<DemoRequest[]>([
    {
      id: "demo-req-1",
      listing_id: "demo-101",
      ticket_code: "RB-DEMO-101",
      ngo_name: "DEMO Shelter Trust",
      requested_quantity: 10,
      unit: "kg",
      status: "accepted",
      message: "DEMO pickup for evening meal",
    },
    {
      id: "demo-req-2",
      listing_id: "demo-102",
      ticket_code: "RB-DEMO-102",
      ngo_name: "DEMO Annadaan Collective",
      requested_quantity: 12,
      unit: "kg",
      status: "pending",
      message: "DEMO request awaiting donor review",
    },
    {
      id: "demo-req-3",
      listing_id: "demo-103",
      ticket_code: "RB-DEMO-103",
      ngo_name: "DEMO Annadaan Collective",
      requested_quantity: 12,
      unit: "pack",
      status: "accepted",
      message: "DEMO urgent sealed box pickup",
    },
  ]);
  const [deliveries, setDeliveries] = useState<DemoDelivery[]>([
    {
      id: "demo-del-1",
      ticket_code: "RB-DEMO-101",
      listing_title: "DEMO Steamed rice & dal tadka",
      pickup_area_label: "Nashik, Maharashtra (~1 km)",
      dropoff_area_label: "Nashik, Maharashtra (~1 km)",
      status: "accepted_by_volunteer",
      collector_type: "volunteer",
    },
  ]);
  const [reviewQueue, setReviewQueue] = useState<DemoReviewItem[]>([
    {
      id: "rev-1",
      kind: "ngo",
      name: "DEMO Hope Kitchen Trust",
      area: "Satpur, Nashik",
      status: "submitted",
      note: "Registration document uploaded (DEMO).",
    },
    {
      id: "rev-2",
      kind: "volunteer",
      name: "DEMO Volunteer S. Kulkarni",
      area: "College Road, Nashik",
      status: "submitted",
      note: "Vehicle available · 10 km radius (DEMO).",
    },
  ]);
  const [incidents, setIncidents] = useState<DemoIncident[]>([
    {
      id: "inc-1",
      ticket_code: "RB-DEMO-103",
      category: "packaging_label_issue",
      description: "DEMO check: verify outer seal before dispatch.",
      status: "open",
    },
  ]);
  const [auditLog, setAuditLog] = useState<DemoAuditEntry[]>([
    {
      id: "aud-1",
      actor: "DEMO Donor Staff",
      action: "listing_published",
      detail: "RB-DEMO-101 published with handling declaration.",
      at: timestampIst(),
    },
    {
      id: "aud-2",
      actor: "DEMO Shelter Trust",
      action: "delivery_assigned",
      detail: "DEMO Volunteer R. Deshmukh assigned to RB-DEMO-101.",
      at: timestampIst(),
    },
  ]);

  // Interactive form & filter states
  const [newTitle, setNewTitle] = useState("");
  const [newQty, setNewQty] = useState("15");
  const [newUnit, setNewUnit] = useState("kg");
  const [newDiet, setNewDiet] = useState<"Veg" | "Non-Veg" | "Vegan" | "Mixed">("Veg");
  const [newDecl, setNewDecl] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [dietFilter, setDietFilter] = useState("all");
  const [otpInput, setOtpInput] = useState("");
  const [volAvailable, setVolAvailable] = useState(true);
  const [stalledMin, setStalledMin] = useState("20");
  const [urgentMin, setUrgentMin] = useState("45");
  const [notice, setNotice] = useState<string | null>(null);

  const pushAudit = (actor: string, action: string, detail: string) => {
    setAuditLog((prev) => [
      { id: `aud-${Date.now()}-${prev.length}`, actor, action, detail, at: timestampIst() },
      ...prev,
    ]);
  };

  useEffect(() => {
    let active = true;
    async function loadSnapshot() {
      try {
        const res = await fetch("/api/v1/demo/snapshot");
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const snap = (await res.json()) as DemoSnapshotApi;
        if (!active) return;
        if (snap.listings.length > 0) {
          setListings(
            snap.listings.map((item) => ({
              id: item.id,
              ticket_code: item.ticket_code,
              donor_name: item.donor_name,
              title: item.title,
              description: item.description ?? "",
              category: item.category,
              diet_type: normalizeDiet(item.diet_type),
              quantity_total: item.quantity_total,
              quantity_available: item.quantity_available,
              unit: item.unit,
              lifecycle_status:
                item.lifecycle_status === "draft" ||
                item.lifecycle_status === "closed" ||
                item.lifecycle_status === "incident_review"
                  ? item.lifecycle_status
                  : "published",
              urgency_level: item.urgency_level,
              area_label: item.area_label,
              public_lat: item.public_lat,
              public_lon: item.public_lon,
              pickup_start_at: item.pickup_start_at,
              pickup_end_at: item.pickup_end_at,
              storage_condition: item.storage_condition ?? "DEMO storage note",
              allergens: item.allergens,
              handling_declaration: item.handling_declaration,
            }))
          );
          setRequests(
            snap.requests.map((r) => ({
              id: r.id,
              listing_id: r.listing_id,
              ticket_code: r.ticket_code,
              ngo_name: r.ngo_name,
              requested_quantity: r.requested_quantity,
              unit: r.unit,
              status:
                r.status === "accepted" || r.status === "rejected" || r.status === "cancelled"
                  ? r.status
                  : "pending",
              message: r.message ?? "",
            }))
          );
          if (snap.deliveries.length > 0) {
            setDeliveries(
              snap.deliveries.map((d) => ({
                id: d.id,
                ticket_code: d.ticket_code,
                listing_title: d.listing_title,
                pickup_area_label: d.pickup_area_label,
                dropoff_area_label: d.dropoff_area_label,
                status:
                  d.status === "assigned" ||
                  d.status === "pickup_arrived" ||
                  d.status === "pickup_verified" ||
                  d.status === "in_transit" ||
                  d.status === "completed"
                    ? d.status
                    : "accepted_by_volunteer",
                collector_type: d.collector_type,
              }))
            );
          }
          setSourceLabel(
            snap.cached
              ? "Neon DB DEMO snapshot (cached)"
              : "Neon DB DEMO snapshot (live)"
          );
        } else {
          setSourceLabel("Built-in local DEMO snapshot");
        }
      } catch {
        if (active) setSourceLabel("Offline DEMO snapshot (backend unreachable)");
      }
    }
    void loadSnapshot();
    return () => {
      active = false;
    };
  }, []);

  const ledger = useMemo(() => {
    const posted = listings
      .filter((l) => l.lifecycle_status !== "draft")
      .reduce((acc, l) => acc + l.quantity_total, 0);
    const requested = requests
      .filter((r) => r.status !== "cancelled")
      .reduce((acc, r) => acc + r.requested_quantity, 0);
    const allocated = listings.reduce(
      (acc, l) => acc + Math.max(0, l.quantity_total - l.quantity_available),
      0
    );
    const collected =
      (deliveries.some((d) =>
        ["pickup_verified", "in_transit", "completed"].includes(d.status)
      )
        ? 10
        : 0) + 20;
    const distributed = deliveries.some((d) => d.status === "completed") ? 10 : 0;
    return { posted, requested, allocated, collected, distributed };
  }, [listings, requests, deliveries]);

  const filteredListings = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return listings.filter((item) => {
      if (dietFilter !== "all" && item.diet_type !== dietFilter) return false;
      if (q) {
        const hay = `${item.ticket_code} ${item.title} ${item.donor_name}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [listings, searchQuery, dietFilter]);

  const handleCreateDemoListing = (e: FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) {
      setNotice("Enter a dish title to create a DEMO listing.");
      return;
    }
    if (!newDecl) {
      setNotice("Donor handling declaration is required before publishing.");
      return;
    }
    const qty = Math.max(1, Number(newQty) || 10);
    const code = `RB-DEMO-${105 + listings.length}`;
    const item: DemoListing = {
      id: `demo-local-${Date.now()}`,
      ticket_code: code,
      donor_name: "DEMO Kitchen Nashik",
      title: newTitle.trim().startsWith("DEMO ") ? newTitle.trim() : `DEMO ${newTitle.trim()}`,
      description: "Created inside the interactive browser DEMO session.",
      category: "cooked_meal",
      diet_type: newDiet,
      quantity_total: qty,
      quantity_available: qty,
      unit: newUnit,
      lifecycle_status: "published",
      urgency_level: "open",
      area_label: "Nashik, Maharashtra (~1 km)",
      public_lat: 20.01,
      public_lon: 73.76,
      pickup_start_at: makeIsoOffset(0),
      pickup_end_at: makeIsoOffset(150),
      storage_condition: "Covered food-grade containers (DEMO)",
      allergens: [],
      handling_declaration: true,
    };
    setListings((prev) => [item, ...prev]);
    setNewTitle("");
    pushAudit("DEMO Donor Staff", "listing_published", `${code} (${qty} ${newUnit}) published.`);
    setNotice(`Published ${code} in DEMO session.`);
  };

  const handleAcceptRequest = (req: DemoRequest) => {
    const listing = listings.find((l) => l.id === req.listing_id);
    if (!listing || listing.quantity_available <= 0) {
      setNotice("No remaining quantity available on that DEMO listing.");
      return;
    }
    const grant = Math.min(req.requested_quantity, listing.quantity_available);
    setListings((prev) =>
      prev.map((l) =>
        l.id === listing.id ? { ...l, quantity_available: l.quantity_available - grant } : l
      )
    );
    setRequests((prev) =>
      prev.map((r) => (r.id === req.id ? { ...r, status: "accepted" } : r))
    );
    pushAudit(
      "DEMO Donor Staff",
      "allocated",
      `Accepted ${grant} ${req.unit} for ${req.ngo_name} on ${req.ticket_code}.`
    );
    setNotice(`Allocated ${grant} ${req.unit} on ${req.ticket_code} (DEMO).`);
  };

  const handleDeclineRequest = (req: DemoRequest) => {
    setRequests((prev) =>
      prev.map((r) => (r.id === req.id ? { ...r, status: "rejected" } : r))
    );
    pushAudit("DEMO Donor Staff", "request_rejected", `Declined request on ${req.ticket_code}.`);
    setNotice(`Declined request from ${req.ngo_name} (DEMO).`);
  };

  const handleNgoRequest = (item: DemoListing) => {
    if (item.lifecycle_status !== "published" || item.quantity_available <= 0) {
      setNotice("Listing is not currently requestable.");
      return;
    }
    const reqQty = Math.min(10, item.quantity_available);
    const created: DemoRequest = {
      id: `demo-req-${Date.now()}`,
      listing_id: item.id,
      ticket_code: item.ticket_code,
      ngo_name: "DEMO Shelter Trust",
      requested_quantity: reqQty,
      unit: item.unit,
      status: "pending",
      message: "Requested via interactive DEMO workspace.",
    };
    setRequests((prev) => [created, ...prev]);
    pushAudit(
      "DEMO Shelter Trust",
      "request_created",
      `Requested ${reqQty} ${item.unit} on ${item.ticket_code}.`
    );
    setNotice(`Submitted DEMO request (${reqQty} ${item.unit}) on ${item.ticket_code}.`);
  };

  const handleReportIncident = (item: DemoListing) => {
    setListings((prev) =>
      prev.map((l) => (l.id === item.id ? { ...l, lifecycle_status: "incident_review" } : l))
    );
    setIncidents((prev) => [
      {
        id: `inc-${Date.now()}`,
        ticket_code: item.ticket_code,
        category: "temperature_storage_issue",
        description: `DEMO concern reported on ${item.ticket_code}; listing frozen for review.`,
        status: "open",
      },
      ...prev,
    ]);
    pushAudit(
      "DEMO Participant",
      "incident_reported",
      `${item.ticket_code} moved to INCIDENT_REVIEW.`
    );
    setNotice(`${item.ticket_code} moved to INCIDENT_REVIEW (DEMO).`);
  };

  const handleAdvanceDelivery = (delivery: DemoDelivery) => {
    if (delivery.status === "pickup_arrived") {
      if (otpInput.trim() !== DEMO_PICKUP_OTP) {
        setNotice(`Enter DEMO pickup OTP (${DEMO_PICKUP_OTP}) to verify pickup.`);
        return;
      }
      setOtpInput("");
    }
    if (delivery.status === "in_transit") {
      if (otpInput.trim() !== DEMO_DROPOFF_OTP) {
        setNotice(`Enter DEMO drop-off OTP (${DEMO_DROPOFF_OTP}) to verify drop-off.`);
        return;
      }
      setOtpInput("");
    }
    const nextMap: Record<DemoDelivery["status"], DemoDelivery["status"]> = {
      assigned: "accepted_by_volunteer",
      accepted_by_volunteer: "pickup_arrived",
      pickup_arrived: "pickup_verified",
      pickup_verified: "in_transit",
      in_transit: "completed",
      completed: "completed",
    };
    const nextStatus = nextMap[delivery.status];
    setDeliveries((prev) =>
      prev.map((d) => (d.id === delivery.id ? { ...d, status: nextStatus } : d))
    );
    pushAudit(
      "DEMO Volunteer",
      `delivery_${nextStatus}`,
      `${delivery.ticket_code} transitioned to ${nextStatus}.`
    );
    setNotice(`Delivery ${delivery.ticket_code} is now ${nextStatus} (DEMO).`);
  };

  const handleReviewDecision = (id: string, status: "approved" | "rejected") => {
    const target = reviewQueue.find((r) => r.id === id);
    setReviewQueue((prev) => prev.map((r) => (r.id === id ? { ...r, status } : r)));
    if (target) {
      pushAudit("DEMO Admin", `verification_${status}`, `${target.name} ${status}.`);
      setNotice(`${target.name} marked ${status} (DEMO).`);
    }
  };

  const handleResolveIncident = (id: string, status: "resolved" | "dismissed") => {
    const target = incidents.find((i) => i.id === id);
    setIncidents((prev) => prev.map((i) => (i.id === id ? { ...i, status } : i)));
    if (target) {
      if (status === "resolved") {
        setListings((prev) =>
          prev.map((l) =>
            l.ticket_code === target.ticket_code && l.lifecycle_status === "incident_review"
              ? { ...l, lifecycle_status: "published" }
              : l
          )
        );
      }
      pushAudit("DEMO Admin", `incident_${status}`, `${target.ticket_code} ${status}.`);
      setNotice(`Incident on ${target.ticket_code} ${status} (DEMO).`);
    }
  };

  const activeDelivery = deliveries[0];
  const mapPins = filteredListings.map((item) => ({
    id: item.id,
    ticketCode: item.ticket_code,
    title: item.title,
    areaLabel: item.area_label,
    publicLat: item.public_lat,
    publicLon: item.public_lon,
    urgencyLabel: item.urgency_level,
  }));

  return (
    <div
      data-surface={role === "admin" ? "night" : "paper"}
      className={`flex flex-col gap-6 rounded-[2px] bg-bg text-fg ${
        role === "admin" ? "border-[1.5px] border-border-strong p-4 sm:p-6" : ""
      }`}
    >
      {/* DEMO Banner */}
      <section
        aria-label="Demo workspace notice"
        className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-sunk p-4"
      >
        <div className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge variant="demo" label="DEMO MODE" />
            <span className="font-mono text-xs text-fg-muted">{sourceLabel}</span>
          </div>
          <p className="text-sm text-fg">
            Interactive synthetic preview of all four roles. Changes stay in your browser session;
            real authentication remains protected by Google OAuth.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/"
            className="inline-flex min-h-10 items-center rounded-[6px] border border-border-strong bg-bg-raised px-3 text-xs font-semibold text-fg hover:bg-bg"
          >
            Home
          </Link>
          <Link
            href="/login"
            className="inline-flex min-h-10 items-center rounded-[6px] border border-ink bg-turmeric px-3 text-xs font-semibold text-ink hover:bg-[#e3a314]"
          >
            Real Google sign-in
          </Link>
        </div>
      </section>

      {/* Role Switcher */}
      <section className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight">
            {role.toUpperCase()} Dispatch Desk (DEMO)
          </h1>
          <p className="text-xs text-fg-muted">
            Switch roles to test donor, NGO, volunteer, and admin workflows end to end.
          </p>
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Switch demo role">
          {(["donor", "ngo", "volunteer", "admin"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => {
                setRole(r);
                setNotice(null);
              }}
              className={`inline-flex min-h-11 items-center rounded-[6px] border-[1.5px] px-3.5 text-xs font-semibold capitalize ${
                role === r
                  ? "border-ink bg-turmeric text-ink"
                  : "border-border-strong bg-bg-raised text-fg hover:bg-bg-sunk"
              }`}
            >
              {r}
            </button>
          ))}
        </div>
      </section>

      {notice && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border-[1.5px] border-ink bg-bg-raised px-4 py-2.5 text-sm font-medium text-fg"
        >
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="font-mono text-xs underline underline-offset-2"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Quantity Ledger (always separate stages) */}
      <section aria-label="DEMO quantity summary" className="flex flex-col gap-2">
        <h2 className="font-mono text-xs uppercase tracking-wider text-fg-muted">
          DEMO Quantity Ledger (stages kept separate)
        </h2>
        <QuantityLedger
          posted={ledger.posted}
          requested={ledger.requested}
          allocated={ledger.allocated}
          collected={ledger.collected}
          distributed={ledger.distributed}
          unit="units"
          label="DEMO quantity ledger"
        />
      </section>

      {/* DONOR ROLE */}
      {role === "donor" && (
        <div className="flex flex-col gap-6">
          <form
            onSubmit={handleCreateDemoListing}
            className="flex flex-col gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-lg font-bold tracking-tight">
                Publish a DEMO surplus listing
              </h2>
              <StatusBadge variant="demo" label="DEMO" />
            </div>
            <div className="grid gap-3 md:grid-cols-4">
              <div className="md:col-span-2">
                <Input
                  label="Dish title"
                  placeholder="e.g. Veg pulao & raita"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                />
              </div>
              <Input
                label="Quantity"
                type="number"
                min="1"
                value={newQty}
                onChange={(e) => setNewQty(e.target.value)}
              />
              <div className="flex flex-col gap-1.5">
                <label htmlFor="demo-diet" className="text-sm font-medium text-fg">
                  Diet &amp; unit
                </label>
                <div className="flex gap-2">
                  <select
                    id="demo-diet"
                    value={newDiet}
                    onChange={(e) =>
                      setNewDiet(e.target.value as "Veg" | "Non-Veg" | "Vegan" | "Mixed")
                    }
                    className="min-h-11 flex-1 rounded-[6px] border border-border-strong bg-bg px-2 text-sm text-fg"
                  >
                    <option value="Veg">Veg</option>
                    <option value="Vegan">Vegan</option>
                    <option value="Mixed">Mixed</option>
                    <option value="Non-Veg">Non-Veg</option>
                  </select>
                  <select
                    aria-label="Unit"
                    value={newUnit}
                    onChange={(e) => setNewUnit(e.target.value)}
                    className="min-h-11 w-20 rounded-[6px] border border-border-strong bg-bg px-2 text-sm text-fg"
                  >
                    <option value="kg">kg</option>
                    <option value="pack">pack</option>
                    <option value="plate">plate</option>
                  </select>
                </div>
              </div>
            </div>
            <label className="flex items-start gap-2 text-xs text-fg-muted">
              <input
                type="checkbox"
                checked={newDecl}
                onChange={(e) => setNewDecl(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                DEMO donor handling declaration: I confirm the entered details and declared
                last-consumption time. RescueBite AI does not inspect or certify food safety.
              </span>
            </label>
            <div>
              <Button type="submit">Publish DEMO listing</Button>
            </div>
          </form>

          <section className="flex flex-col gap-3">
            <h2 className="font-display text-xl font-bold tracking-tight">
              Incoming DEMO NGO requests
            </h2>
            {requests.map((req) => (
              <div
                key={req.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-fg-muted">
                      {req.ticket_code}
                    </span>
                    <StatusBadge
                      variant={
                        req.status === "accepted"
                          ? "confirmed"
                          : req.status === "rejected"
                          ? "closed"
                          : "tight"
                      }
                      label={req.status}
                    />
                  </div>
                  <p className="mt-1 font-semibold text-fg">
                    {req.ngo_name} requested {req.requested_quantity} {req.unit}
                  </p>
                  <p className="text-xs text-fg-muted">{req.message}</p>
                </div>
                {req.status === "pending" && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleAcceptRequest(req)}>
                      Accept
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => handleDeclineRequest(req)}
                    >
                      Decline
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </section>

          <section className="grid gap-4 md:grid-cols-2">
            {listings.map((item) => (
              <RescueTicket
                key={item.id}
                ticketCode={item.ticket_code}
                donorName={item.donor_name}
                title={item.title}
                quantity={{ value: item.quantity_available, unit: item.unit }}
                diet={item.diet_type}
                urgencyLevel={item.urgency_level}
                windowStartsAt={item.pickup_start_at}
                windowEndsAt={item.pickup_end_at}
                areaLabel={item.area_label}
                status={badgeForListing(item)}
                isDemo
                actions={
                  item.lifecycle_status === "published" ? (
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => handleReportIncident(item)}
                    >
                      Report safety concern
                    </Button>
                  ) : null
                }
              />
            ))}
          </section>

          <HandoverStub
            stage="pickup"
            code={DEMO_PICKUP_OTP}
            ticketCode="RB-DEMO-101"
            counterpartyLabel="DEMO Shelter Trust · Single-use demo stub"
            expiresAtLabel="DEMO only · 15 min window"
          />
        </div>
      )}

      {/* NGO ROLE */}
      {role === "ngo" && (
        <div className="flex flex-col gap-6">
          <div className="grid gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 md:grid-cols-3">
            <div className="md:col-span-2">
              <Input
                label="Search DEMO listings"
                placeholder="Search title, donor, or RB-DEMO code..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="demo-ngo-diet" className="text-sm font-medium text-fg">
                Diet filter
              </label>
              <select
                id="demo-ngo-diet"
                value={dietFilter}
                onChange={(e) => setDietFilter(e.target.value)}
                className="min-h-11 rounded-[6px] border border-border-strong bg-bg px-2 text-sm text-fg"
              >
                <option value="all">All diets</option>
                <option value="Veg">Veg</option>
                <option value="Vegan">Vegan</option>
                <option value="Mixed">Mixed</option>
                <option value="Non-Veg">Non-Veg</option>
              </select>
            </div>
          </div>

          <RescueMap pins={mapPins} />

          <section className="grid gap-4 md:grid-cols-2">
            {filteredListings.map((item) => (
              <RescueTicket
                key={item.id}
                ticketCode={item.ticket_code}
                donorName={item.donor_name}
                title={item.title}
                quantity={{ value: item.quantity_available, unit: item.unit }}
                diet={item.diet_type}
                urgencyLevel={item.urgency_level}
                windowStartsAt={item.pickup_start_at}
                windowEndsAt={item.pickup_end_at}
                areaLabel={item.area_label}
                status={badgeForListing(item)}
                isDemo
                actions={
                  item.lifecycle_status === "published" && item.quantity_available > 0 ? (
                    <Button size="sm" onClick={() => handleNgoRequest(item)}>
                      Request {Math.min(10, item.quantity_available)} {item.unit}
                    </Button>
                  ) : null
                }
              />
            ))}
          </section>

          <HandoverStub
            stage="dropoff"
            code={DEMO_DROPOFF_OTP}
            ticketCode="RB-DEMO-101"
            counterpartyLabel="DEMO Kitchen Nashik · Single-use demo stub"
            expiresAtLabel="DEMO only · 15 min window"
          />
        </div>
      )}

      {/* VOLUNTEER ROLE */}
      {role === "volunteer" && activeDelivery && (
        <div className="flex flex-col gap-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4">
            <div>
              <h2 className="font-display text-lg font-bold tracking-tight">
                DEMO Volunteer R. Deshmukh
              </h2>
              <p className="text-xs text-fg-muted">
                Approved DEMO volunteer · 12 km service radius · Vehicle available
              </p>
            </div>
            <Button
              size="sm"
              variant={volAvailable ? "primary" : "secondary"}
              onClick={() => {
                setVolAvailable((v) => !v);
                setNotice(`Availability set to ${!volAvailable ? "available" : "paused"} (DEMO).`);
              }}
            >
              {volAvailable ? "Available for pickups" : "Paused"}
            </Button>
          </div>

          <section className="flex flex-col gap-4 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-mono text-xs text-fg-muted">
                  {activeDelivery.ticket_code}
                </span>
                <h3 className="font-display text-xl font-bold">{activeDelivery.listing_title}</h3>
              </div>
              <StatusBadge
                variant={activeDelivery.status === "completed" ? "confirmed" : "open"}
                label={activeDelivery.status.replaceAll("_", " ")}
              />
            </div>

            <FoodJourney
              steps={[
                {
                  stage: "Listed",
                  timestamp: "DEMO",
                  actor: "DEMO Kitchen",
                  completed: true,
                },
                {
                  stage: "Requested",
                  timestamp: "DEMO",
                  actor: "DEMO Shelter Trust",
                  completed: true,
                },
                {
                  stage: "Allocated",
                  timestamp: "DEMO",
                  actor: activeDelivery.pickup_area_label,
                  completed: [
                    "accepted_by_volunteer",
                    "pickup_arrived",
                    "pickup_verified",
                    "in_transit",
                    "completed",
                  ].includes(activeDelivery.status),
                },
                {
                  stage: "Picked up",
                  timestamp: "DEMO",
                  actor: `OTP ${DEMO_PICKUP_OTP}`,
                  completed: ["pickup_verified", "in_transit", "completed"].includes(
                    activeDelivery.status
                  ),
                },
                {
                  stage: "Dropped",
                  timestamp: "DEMO",
                  actor: `OTP ${DEMO_DROPOFF_OTP}`,
                  completed: activeDelivery.status === "completed",
                },
              ]}
            />

            {(activeDelivery.status === "pickup_arrived" ||
              activeDelivery.status === "in_transit") && (
              <div className="max-w-xs">
                <Input
                  label={
                    activeDelivery.status === "pickup_arrived"
                      ? `Enter DEMO pickup OTP (${DEMO_PICKUP_OTP})`
                      : `Enter DEMO drop-off OTP (${DEMO_DROPOFF_OTP})`
                  }
                  value={otpInput}
                  onChange={(e) => setOtpInput(e.target.value)}
                  placeholder="6-digit OTP"
                />
              </div>
            )}

            {activeDelivery.status !== "completed" ? (
              <div>
                <Button onClick={() => handleAdvanceDelivery(activeDelivery)}>
                  Advance delivery step
                </Button>
              </div>
            ) : (
              <p className="font-mono text-xs text-fg-muted">
                DEMO delivery completed. Reset by refreshing this page.
              </p>
            )}
          </section>
        </div>
      )}

      {/* ADMIN ROLE (Night surface) */}
      {role === "admin" && (
        <div className="flex flex-col gap-6 rounded-[2px] border-[1.5px] border-border-strong bg-bg p-5">
          <section className="flex flex-col gap-3">
            <h2 className="font-display text-xl font-bold tracking-tight">
              DEMO Verification Review Queue
            </h2>
            {reviewQueue.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs uppercase text-fg-muted">
                      {item.kind}
                    </span>
                    <StatusBadge
                      variant={
                        item.status === "approved"
                          ? "confirmed"
                          : item.status === "rejected"
                          ? "critical"
                          : "tight"
                      }
                      label={item.status}
                    />
                  </div>
                  <p className="mt-1 font-semibold">{item.name}</p>
                  <p className="text-xs text-fg-muted">
                    {item.area} · {item.note}
                  </p>
                </div>
                {item.status === "submitted" && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleReviewDecision(item.id, "approved")}>
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => handleReviewDecision(item.id, "rejected")}
                    >
                      Reject
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </section>

          <section className="flex flex-col gap-3">
            <h2 className="font-display text-xl font-bold tracking-tight">
              DEMO Incidents &amp; Escalation
            </h2>
            {incidents.map((inc) => (
              <div
                key={inc.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 text-sm"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-fg-muted">{inc.ticket_code}</span>
                    <StatusBadge
                      variant={inc.status === "open" ? "critical" : "confirmed"}
                      label={inc.status}
                    />
                  </div>
                  <p className="mt-1">{inc.description}</p>
                </div>
                {inc.status === "open" && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleResolveIncident(inc.id, "resolved")}>
                      Resolve &amp; resume
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => handleResolveIncident(inc.id, "dismissed")}
                    >
                      Dismiss
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </section>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              pushAudit(
                "DEMO Admin",
                "config_updated",
                `stalled=${stalledMin}m, urgent=${urgentMin}m`
              );
              setNotice("DEMO escalation thresholds saved in browser session.");
            }}
            className="grid gap-3 rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-4 md:grid-cols-3"
          >
            <Input
              label="Stalled request (min)"
              type="number"
              min="1"
              max="1440"
              value={stalledMin}
              onChange={(e) => setStalledMin(e.target.value)}
            />
            <Input
              label="Urgent unclaimed (min)"
              type="number"
              min="1"
              max="1440"
              value={urgentMin}
              onChange={(e) => setUrgentMin(e.target.value)}
            />
            <div className="flex items-end">
              <Button type="submit" variant="secondary">
                Save DEMO policy
              </Button>
            </div>
          </form>

          <section className="flex flex-col gap-2">
            <h2 className="font-display text-xl font-bold tracking-tight">DEMO Audit Trail</h2>
            <div
              tabIndex={0}
              role="region"
              aria-label="DEMO audit trail table"
              className="overflow-x-auto rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised"
            >
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-bg-sunk uppercase text-fg-muted">
                    <th className="px-3 py-2">Time</th>
                    <th className="px-3 py-2">Actor</th>
                    <th className="px-3 py-2">Action</th>
                    <th className="px-3 py-2">Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLog.map((entry) => (
                    <tr key={entry.id} className="border-b border-border last:border-b-0">
                      <td className="px-3 py-2 font-mono text-fg-muted">{entry.at}</td>
                      <td className="px-3 py-2 font-medium">{entry.actor}</td>
                      <td className="px-3 py-2 font-mono">{entry.action}</td>
                      <td className="px-3 py-2 text-fg-muted">{entry.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
