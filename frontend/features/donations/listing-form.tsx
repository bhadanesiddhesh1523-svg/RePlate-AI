"use client";

import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ErrorState } from "@/components/ui/state-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiFetch } from "@/lib/api-client";

export interface DonationSafetyPayload {
  food_source: string;
  allergens: string[];
  allergens_known: boolean;
  storage_condition: string;
  handling_declaration: boolean;
  is_packaged: boolean;
  package_label_notes: string | null;
}

export interface DonationRecord {
  id: string;
  ticket_code: string;
  donor_org_id: string;
  title: string;
  description: string | null;
  category: string;
  diet_type: string;
  quantity_total: number;
  quantity_available: number;
  unit: string;
  prepared_at: string;
  pickup_start_at: string;
  pickup_end_at: string;
  declared_last_consumption_at: string;
  storage_notes: string | null;
  lifecycle_status: string;
  safety: DonationSafetyPayload | null;
}

interface ImageUploadResponse {
  id: string;
  storage_key: string;
  storage_configured: boolean;
  upload_url: string | null;
  upload_method: string | null;
  upload_headers: Record<string, string>;
}

function toLocalDatetimeInput(iso: string | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

interface AiDraftResponse {
  draft: {
    title: string | null;
    description: string | null;
    category_suggestion: string | null;
    diet_type_suggestion: string;
    quantity_hint: { value: number | null; unit: string | null };
    language_detected: string;
    fields_needing_donor_input: string[];
  };
  ai_used: boolean;
  fallback_used: boolean;
  advisory_notice: string;
}

export function ListingForm({
  donorOrgId,
  editingListing,
  onSaved,
  onCancelEdit,
}: {
  donorOrgId: string;
  editingListing?: DonationRecord | null;
  onSaved?: () => void;
  onCancelEdit?: () => void;
}) {
  const tErr = useTranslations("states.error");
  const tOk = useTranslations("states.success");
  const tConfirm = useTranslations("states.confirm");
  const activeLocale = useLocale();
  const assistantLanguage: "en" | "hi" | "mr" =
    activeLocale === "hi" || activeLocale === "mr" ? activeLocale : "en";
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [draftId, setDraftId] = useState<string | null>(editingListing?.id ?? null);
  const [ticketCode, setTicketCode] = useState<string | null>(editingListing?.ticket_code ?? null);
  const [lifecycleStatus, setLifecycleStatus] = useState<string>(
    editingListing?.lifecycle_status ?? "draft"
  );
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [title, setTitle] = useState(editingListing?.title ?? "");
  const [description, setDescription] = useState(editingListing?.description ?? "");
  const [category, setCategory] = useState(editingListing?.category ?? "cooked_meal");
  const [dietType, setDietType] = useState(editingListing?.diet_type ?? "Veg");
  const [quantityTotal, setQuantityTotal] = useState(
    editingListing ? String(editingListing.quantity_total) : "15"
  );
  const [unit, setUnit] = useState(editingListing?.unit ?? "kg");
  const [preparedAt, setPreparedAt] = useState(toLocalDatetimeInput(editingListing?.prepared_at));
  const [pickupStartAt, setPickupStartAt] = useState(
    toLocalDatetimeInput(editingListing?.pickup_start_at)
  );
  const [pickupEndAt, setPickupEndAt] = useState(
    toLocalDatetimeInput(editingListing?.pickup_end_at)
  );
  const [lastConsumptionAt, setLastConsumptionAt] = useState(
    toLocalDatetimeInput(editingListing?.declared_last_consumption_at)
  );

  const [foodSource, setFoodSource] = useState(editingListing?.safety?.food_source ?? "");
  const [storageCondition, setStorageCondition] = useState(
    editingListing?.safety?.storage_condition ?? "Hot-held above 60C"
  );
  const [storageNotes, setStorageNotes] = useState(editingListing?.storage_notes ?? "");
  const [allergensText, setAllergensText] = useState(
    editingListing?.safety?.allergens.join(", ") ?? ""
  );
  const [allergensKnown, setAllergensKnown] = useState(
    editingListing?.safety?.allergens_known ?? true
  );
  const [isPackaged, setIsPackaged] = useState(editingListing?.safety?.is_packaged ?? false);
  const [packageLabelNotes, setPackageLabelNotes] = useState(
    editingListing?.safety?.package_label_notes ?? ""
  );
  const [handlingDeclared, setHandlingDeclared] = useState(
    editingListing?.safety?.handling_declaration ?? false
  );
  const [uploadInfo, setUploadInfo] = useState<string | null>(null);
  const [aiNotes, setAiNotes] = useState("");
  const [aiNotice, setAiNotice] = useState<string | null>(null);
  const [aiBusy, setAiBusy] = useState(false);

  useEffect(() => {
    setDraftId(editingListing?.id ?? null);
    setTicketCode(editingListing?.ticket_code ?? null);
    setLifecycleStatus(editingListing?.lifecycle_status ?? "draft");
    setTitle(editingListing?.title ?? "");
    setDescription(editingListing?.description ?? "");
    setCategory(editingListing?.category ?? "cooked_meal");
    setDietType(editingListing?.diet_type ?? "Veg");
    setQuantityTotal(editingListing ? String(editingListing.quantity_total) : "15");
    setUnit(editingListing?.unit ?? "kg");
    setPreparedAt(toLocalDatetimeInput(editingListing?.prepared_at));
    setPickupStartAt(toLocalDatetimeInput(editingListing?.pickup_start_at));
    setPickupEndAt(toLocalDatetimeInput(editingListing?.pickup_end_at));
    setLastConsumptionAt(toLocalDatetimeInput(editingListing?.declared_last_consumption_at));
    setFoodSource(editingListing?.safety?.food_source ?? "");
    setStorageCondition(editingListing?.safety?.storage_condition ?? "Hot-held above 60C");
    setStorageNotes(editingListing?.storage_notes ?? "");
    setAllergensText(editingListing?.safety?.allergens.join(", ") ?? "");
    setAllergensKnown(editingListing?.safety?.allergens_known ?? true);
    setIsPackaged(editingListing?.safety?.is_packaged ?? false);
    setPackageLabelNotes(editingListing?.safety?.package_label_notes ?? "");
    setHandlingDeclared(editingListing?.safety?.handling_declaration ?? false);
    setStep(1);
    setError(null);
    setStatusMsg(null);
  }, [editingListing]);

  const parsedAllergens = allergensText
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

  const isPublished = lifecycleStatus === "published";

  const saveDraftOrChanges = async (
    e?: FormEvent,
    keepSaving = false
  ): Promise<string | null> => {
    if (e) e.preventDefault();
    if (!donorOrgId) {
      setError("Select an approved donor organization before saving a listing.");
      return null;
    }
    setSaving(true);
    setError(null);
    setStatusMsg(null);
    try {
      const safetyPayload = {
        food_source: foodSource || "Donor kitchen",
        storage_condition: storageCondition,
        allergens: parsedAllergens,
        allergens_known: allergensKnown,
        handling_declaration: handlingDeclared,
        is_packaged: isPackaged,
        package_label_notes: isPackaged ? packageLabelNotes || null : null,
      };

      let saved: DonationRecord;
      if (draftId) {
        const patchBody = isPublished
          ? {
              title,
              description: description || null,
              storage_notes: storageNotes || null,
              pickup_end_at: pickupEndAt ? new Date(pickupEndAt).toISOString() : undefined,
              safety: safetyPayload,
            }
          : {
              title,
              description: description || null,
              category,
              diet_type: dietType,
              quantity_total: Number(quantityTotal),
              unit,
              prepared_at: new Date(preparedAt).toISOString(),
              pickup_start_at: new Date(pickupStartAt).toISOString(),
              pickup_end_at: new Date(pickupEndAt).toISOString(),
              declared_last_consumption_at: new Date(lastConsumptionAt).toISOString(),
              storage_notes: storageNotes || null,
              safety: safetyPayload,
            };
        saved = await apiFetch<DonationRecord>(`/api/v1/donations/${draftId}`, {
          method: "PATCH",
          body: JSON.stringify(patchBody),
        });
      } else {
        saved = await apiFetch<DonationRecord>("/api/v1/donations", {
          method: "POST",
          body: JSON.stringify({
            donor_org_id: donorOrgId,
            title,
            description: description || null,
            category,
            diet_type: dietType,
            quantity_total: Number(quantityTotal),
            unit,
            prepared_at: new Date(preparedAt).toISOString(),
            pickup_start_at: new Date(pickupStartAt).toISOString(),
            pickup_end_at: new Date(pickupEndAt).toISOString(),
            declared_last_consumption_at: new Date(lastConsumptionAt).toISOString(),
            storage_notes: storageNotes || null,
            safety: safetyPayload,
          }),
        });
      }

      setDraftId(saved.id);
      setTicketCode(saved.ticket_code);
      setLifecycleStatus(saved.lifecycle_status);
      setStatusMsg(
        saved.lifecycle_status === "published"
          ? tOk("listingUpdated", { ticketCode: saved.ticket_code })
          : tOk("draftSaved", { ticketCode: saved.ticket_code })
      );
      onSaved?.();
      return saved.id;
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("saveListingDesc"));
      return null;
    } finally {
      if (!keepSaving) setSaving(false);
    }
  };

  const handlePublish = async () => {
    setSaving(true);
    setError(null);
    try {
      const id = await saveDraftOrChanges(undefined, true);
      if (!id) return;
      const published = await apiFetch<DonationRecord>(`/api/v1/donations/${id}/publish`, {
        method: "POST",
      });
      setLifecycleStatus(published.lifecycle_status);
      setStatusMsg(tOk("listingPublished", { ticketCode: published.ticket_code }));
      onSaved?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("publishListingDesc"));
    } finally {
      setSaving(false);
    }
  };

  const handleFileSelect = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploadInfo(null);
    const id = draftId ?? (await saveDraftOrChanges());
    if (!id) return;

    try {
      const res = await apiFetch<ImageUploadResponse>(`/api/v1/donations/${id}/images`, {
        method: "POST",
        body: JSON.stringify({
          content_type: file.type || "image/jpeg",
          size_bytes: file.size,
        }),
      });
      if (res.storage_configured && res.upload_url) {
        const putRes = await fetch(res.upload_url, {
          method: res.upload_method ?? "PUT",
          headers: res.upload_headers,
          body: file,
        });
        if (!putRes.ok) {
          throw new Error(`Object storage upload failed with status ${putRes.status}.`);
        }
        setUploadInfo(`Uploaded ${file.name} (${res.storage_key}).`);
      } else {
        setUploadInfo(
          `Image metadata registered (${res.storage_key}). Object storage is not configured in this environment, so binary upload was skipped.`
        );
      }
      onSaved?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("registerImageDesc"));
    }
  };

  const handleAiDraft = async () => {
    if (!aiNotes.trim()) return;
    setAiBusy(true);
    setError(null);
    setAiNotice(null);
    try {
      const res = await apiFetch<AiDraftResponse>("/api/v1/ai/listing-assist", {
        method: "POST",
        body: JSON.stringify({ notes: aiNotes, language: assistantLanguage }),
      });
      if (res.draft.title) setTitle(res.draft.title);
      if (res.draft.description) setDescription(res.draft.description);
      if (res.draft.category_suggestion) setCategory(res.draft.category_suggestion);
      if (
        res.draft.diet_type_suggestion &&
        res.draft.diet_type_suggestion !== "unknown"
      ) {
        setDietType(res.draft.diet_type_suggestion);
      }
      if (res.draft.quantity_hint.value) {
        setQuantityTotal(String(res.draft.quantity_hint.value));
      }
      if (res.draft.quantity_hint.unit) {
        setUnit(res.draft.quantity_hint.unit);
      }
      setAiNotice(
        `${res.advisory_notice} (${
          res.ai_used ? "AI draft applied" : "Manual fallback draft applied"
        }). Confirm: ${res.draft.fields_needing_donor_input.join(", ")}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : tErr("aiDraftDesc"));
    } finally {
      setAiBusy(false);
    }
  };

  return (
    <section className="rounded-[2px] border-[1.5px] border-border-strong bg-bg-raised p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">
            {draftId ? `Edit listing ${ticketCode ?? ""}` : "Create surplus listing"}
          </h2>
          <p className="font-mono text-xs text-fg-muted">
            Step {step} of 3 · status={lifecycleStatus}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {([1, 2, 3] as const).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setStep(s)}
              className={`min-h-11 min-w-11 rounded-[6px] border px-3 font-mono text-xs font-semibold ${
                step === s
                  ? "border-ink bg-turmeric text-ink"
                  : "border-border-strong bg-bg text-fg"
              }`}
            >
              {s}
            </button>
          ))}
          {editingListing && onCancelEdit && (
            <Button type="button" variant="secondary" size="sm" onClick={onCancelEdit}>
              New listing
            </Button>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <ErrorState title={tErr("saveListingTitle")} description={error} />
        </div>
      )}
      {statusMsg && (
        <div className="mt-4">
          <StatusBadge variant="confirmed" label={statusMsg} />
        </div>
      )}

      <form onSubmit={saveDraftOrChanges} className="mt-4 flex flex-col gap-4">
        {!isPublished && step === 1 && (
          <div className="flex flex-col gap-2 rounded-[2px] border border-border bg-bg-sunk p-3">
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-56 flex-1">
                <Input
                  label="Quick draft from kitchen notes (optional advisory helper)"
                  value={aiNotes}
                  onChange={(e) => setAiNotes(e.target.value)}
                  placeholder="e.g. 20 kg veg dal tadka and steamed rice in steel containers"
                />
              </div>
              <Button
                type="button"
                variant="secondary"
                disabled={aiBusy}
                onClick={() => void handleAiDraft()}
              >
                {aiBusy ? "Drafting..." : "Suggest draft"}
              </Button>
            </div>
            {aiNotice && <p className="text-xs text-fg-muted">{aiNotice}</p>}
          </div>
        )}
        {step === 1 && (
          <div className="grid gap-4 md:grid-cols-2">
            <Input
              label="Food title"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Steamed rice & dal tadka"
            />
            <Input
              label="Description (optional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Portion notes, spice level, container count"
            />
            <div className="flex flex-col gap-1.5">
              <label htmlFor="listing-category" className="text-sm font-medium text-fg">
                Category
              </label>
              <select
                id="listing-category"
                disabled={isPublished}
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg disabled:opacity-60"
              >
                <option value="cooked_meal">Cooked meal</option>
                <option value="packaged_food">Packaged food</option>
                <option value="bakery">Bakery</option>
                <option value="produce">Fresh produce</option>
                <option value="dry_rations">Dry rations</option>
              </select>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="listing-diet" className="text-sm font-medium text-fg">
                Diet type
              </label>
              <select
                id="listing-diet"
                disabled={isPublished}
                value={dietType}
                onChange={(e) => setDietType(e.target.value)}
                className="min-h-11 rounded-[6px] border-[1.5px] border-border-strong bg-bg-raised px-3 text-base text-fg disabled:opacity-60"
              >
                <option value="Veg">Veg</option>
                <option value="Vegan">Vegan</option>
                <option value="Non-Veg">Non-Veg</option>
                <option value="Mixed">Mixed</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Input
                label="Quantity"
                type="number"
                step="0.5"
                min="0.5"
                required
                disabled={isPublished}
                value={quantityTotal}
                onChange={(e) => setQuantityTotal(e.target.value)}
              />
              <Input
                label="Unit"
                required
                disabled={isPublished}
                value={unit}
                onChange={(e) => setUnit(e.target.value)}
              />
            </div>
            <Input
              label="Prepared at"
              type="datetime-local"
              required
              disabled={isPublished}
              value={preparedAt}
              onChange={(e) => setPreparedAt(e.target.value)}
            />
            <Input
              label="Pickup window start"
              type="datetime-local"
              required
              disabled={isPublished}
              value={pickupStartAt}
              onChange={(e) => setPickupStartAt(e.target.value)}
            />
            <Input
              label="Pickup window end"
              type="datetime-local"
              required
              value={pickupEndAt}
              onChange={(e) => setPickupEndAt(e.target.value)}
            />
            <Input
              label="Declared last-consumption time"
              type="datetime-local"
              required
              disabled={isPublished}
              helperText="Server enforces pickup_end_at + transit buffer <= this deadline."
              value={lastConsumptionAt}
              onChange={(e) => setLastConsumptionAt(e.target.value)}
            />
          </div>
        )}

        {step === 2 && (
          <div className="flex flex-col gap-4">
            <Input
              label="Food source / kitchen"
              required
              value={foodSource}
              onChange={(e) => setFoodSource(e.target.value)}
              placeholder="e.g. Hotel Panchavati main banquet kitchen"
            />
            <Input
              label="Storage condition"
              required
              value={storageCondition}
              onChange={(e) => setStorageCondition(e.target.value)}
            />
            <Input
              label="Storage & handover notes"
              value={storageNotes}
              onChange={(e) => setStorageNotes(e.target.value)}
              placeholder="e.g. Packed in food-grade stainless vessels; bring insulated crates"
            />
            <Input
              label="Allergens (comma-separated)"
              value={allergensText}
              onChange={(e) => setAllergensText(e.target.value)}
              placeholder="e.g. dairy, peanuts, gluten"
            />
            <label className="flex items-start gap-3 text-sm">
              <input
                type="checkbox"
                checked={allergensKnown}
                onChange={(e) => setAllergensKnown(e.target.checked)}
                className="mt-1 h-5 w-5"
              />
              <span>Allergens checked and declared accurately.</span>
            </label>
            <label className="flex items-start gap-3 text-sm">
              <input
                type="checkbox"
                checked={isPackaged}
                onChange={(e) => setIsPackaged(e.target.checked)}
                className="mt-1 h-5 w-5"
              />
              <span>Packaged food with original manufacturer label preserved.</span>
            </label>
            {isPackaged && (
              <Input
                label="Original package label notes (batch / best-before)"
                value={packageLabelNotes}
                onChange={(e) => setPackageLabelNotes(e.target.value)}
              />
            )}
            <label className="flex items-start gap-3 rounded-[2px] border border-border-strong bg-bg-sunk p-3 text-sm">
              <input
                type="checkbox"
                checked={handlingDeclared}
                onChange={(e) => setHandlingDeclared(e.target.checked)}
                className="mt-1 h-5 w-5"
              />
              <span>{tConfirm("donorDeclaration")}</span>
            </label>
          </div>
        )}

        {step === 3 && (
          <div className="flex flex-col gap-4 text-sm">
            <div className="flex flex-col gap-2 rounded-[2px] border border-border-strong bg-bg-sunk p-4">
              <label htmlFor="food-photo-input" className="font-medium text-fg">
                Food photo (optional · JPEG, PNG, or WebP, max 5 MB)
              </label>
              <input
                id="food-photo-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => void handleFileSelect(e)}
                className="min-h-11 text-sm text-fg"
              />
              <p className="text-xs text-fg-muted">
                Photos help NGOs plan transport containers. RePlate AI never inspects or verifies food from an image.
              </p>
              {uploadInfo && <p className="font-mono text-xs text-fg">{uploadInfo}</p>}
            </div>

            <div className="rounded-[2px] border border-border bg-bg p-3 text-xs text-fg-muted">
              <p className="font-semibold text-fg">Declaration &amp; deadline summary</p>
              <p>
                {title || "Untitled"} · {quantityTotal} {unit} · {dietType} · Handling declaration:{" "}
                {handlingDeclared ? "Accepted" : "Pending"}
              </p>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4">
          <div className="flex gap-2">
            {step > 1 && (
              <Button
                type="button"
                variant="secondary"
                onClick={() => setStep((s) => (s === 3 ? 2 : 1))}
              >
                Back
              </Button>
            )}
            {step < 3 && (
              <Button
                type="button"
                variant="secondary"
                onClick={() => setStep((s) => (s === 1 ? 2 : 3))}
              >
                Next step
              </Button>
            )}
          </div>
          <div className="flex gap-2">
            <Button type="submit" variant="secondary" disabled={saving}>
              {draftId ? "Save changes" : "Save draft"}
            </Button>
            {!isPublished && (
              <Button type="button" disabled={saving} onClick={() => void handlePublish()}>
                Publish listing
              </Button>
            )}
          </div>
        </div>
      </form>
    </section>
  );
}
