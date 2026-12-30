import os
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
import requests
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.handover import (
    generate_otp_code,
    generate_qr_token,
    hash_qr_token,
    make_otp_hmac,
    verify_otp_hmac,
)
from app.core.security import create_access_token
from app.db.session import get_db_session, normalize_async_url
from app.main import create_app
from app.policies.delivery import (
    ALLOWED_DELIVERY_TRANSITIONS,
    can_reassign_delivery,
    can_transition_delivery,
)
from app.policies.location import (
    compute_match_breakdown,
    estimate_travel_minutes,
    haversine_km,
    passes_matching_feasibility,
    round_coarse_coord,
)
from app.services import geo_service

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")


def test_coarse_coords_haversine_and_feasibility() -> None:
    assert round_coarse_coord(19.99745) == 20.0
    assert round_coarse_coord(73.7898) == 73.79
    assert haversine_km(19.9975, 73.7898, 19.9975, 73.7898) == 0.0

    # Nashik College Road -> Nashik Road railway area (~8-10 km)
    dist = haversine_km(20.0059, 73.7686, 19.9472, 73.8414)
    assert 8.0 <= dist <= 12.0
    assert estimate_travel_minutes(dist) >= 24

    now = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    ok, reason = passes_matching_feasibility(
        now=now,
        lifecycle_status="published",
        pickup_end_at=now + timedelta(hours=2),
        declared_last_consumption_at=now + timedelta(hours=3),
        quantity_available=Decimal("20"),
        donor_approved=True,
        ngo_approved=True,
        listing_diet="Veg",
        ngo_accepted_diets=["veg", "vegan"],
        handling_declaration=True,
        prep_buffer_minutes=15,
        transit_buffer_minutes=30,
        distance_km=dist,
        ngo_service_radius_km=15.0,
    )
    assert ok is True
    assert reason is None

    # Fails when travel + prep exceeds pickup window
    bad_time, _ = passes_matching_feasibility(
        now=now,
        lifecycle_status="published",
        pickup_end_at=now + timedelta(minutes=25),
        declared_last_consumption_at=now + timedelta(hours=2),
        quantity_available=Decimal("20"),
        donor_approved=True,
        ngo_approved=True,
        listing_diet="Veg",
        ngo_accepted_diets=["veg"],
        handling_declaration=True,
        prep_buffer_minutes=15,
        transit_buffer_minutes=30,
        distance_km=dist,
        ngo_service_radius_km=15.0,
    )
    assert bad_time is False

    # Fails when outside NGO service radius
    bad_rad, _ = passes_matching_feasibility(
        now=now,
        lifecycle_status="published",
        pickup_end_at=now + timedelta(hours=2),
        declared_last_consumption_at=now + timedelta(hours=3),
        quantity_available=Decimal("20"),
        donor_approved=True,
        ngo_approved=True,
        listing_diet="Veg",
        ngo_accepted_diets=["veg"],
        handling_declaration=True,
        prep_buffer_minutes=15,
        transit_buffer_minutes=30,
        distance_km=20.0,
        ngo_service_radius_km=10.0,
    )
    assert bad_rad is False

    breakdown = compute_match_breakdown(
        now=now,
        pickup_start_at=now - timedelta(hours=1),
        pickup_end_at=now + timedelta(hours=1),
        quantity_available=Decimal("10"),
        ngo_max_daily_capacity=Decimal("25"),
        distance_km=5.0,
        ngo_service_radius_km=15.0,
        accepted_diets=["veg"],
        accepted_categories=["cooked_meal"],
        listing_diet="Veg",
        listing_category="cooked_meal",
    )
    assert 0.0 <= breakdown["total"] <= 1.0
    assert breakdown["compatibility"] == 1.0


def test_delivery_state_machine_and_handover_crypto() -> None:
    all_states = set(ALLOWED_DELIVERY_TRANSITIONS.keys())
    for src, targets in ALLOWED_DELIVERY_TRANSITIONS.items():
        for dst in all_states:
            assert can_transition_delivery(src, dst) is (dst in targets)

    assert can_reassign_delivery("assigned") is True
    assert can_reassign_delivery("accepted_by_volunteer") is True
    assert can_reassign_delivery("pickup_arrived") is False

    delivery_id = uuid.uuid4()
    otp = generate_otp_code()
    assert len(otp) == 6 and otp.isdigit()
    stored = make_otp_hmac(
        otp_code=otp,
        delivery_id=delivery_id,
        stage="pickup",
        hmac_key="test-hmac-key",
    )
    assert otp not in stored
    assert (
        verify_otp_hmac(
            otp_code=otp,
            stored_otp_hmac=stored,
            delivery_id=delivery_id,
            stage="pickup",
            hmac_key="test-hmac-key",
        )
        is True
    )
    assert (
        verify_otp_hmac(
            otp_code="000000" if otp != "000000" else "111111",
            stored_otp_hmac=stored,
            delivery_id=delivery_id,
            stage="pickup",
            hmac_key="test-hmac-key",
        )
        is False
    )
    assert (
        verify_otp_hmac(
            otp_code=otp,
            stored_otp_hmac=stored,
            delivery_id=delivery_id,
            stage="dropoff",
            hmac_key="test-hmac-key",
        )
        is False
    )

    qr = generate_qr_token()
    qr_hash = hash_qr_token(qr)
    assert qr != qr_hash
    assert len(qr_hash) == 64


def test_geocoding_fallback_and_cached_nominatim(monkeypatch: pytest.MonkeyPatch) -> None:
    geo_service._GEOCODE_CACHE.clear()
    off = geo_service.geocode_address(query="College Road Nashik", settings=Settings())
    assert off.geocoding_configured is False
    assert off.lat is None

    calls = 0

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict[str, str]]:
            return [
                {
                    "lat": "20.0059",
                    "lon": "73.7686",
                    "display_name": "College Road, Nashik",
                }
            ]

    def _fake_get(*_args: Any, **_kwargs: Any) -> _FakeResp:
        nonlocal calls
        calls += 1
        return _FakeResp()

    monkeypatch.setattr(requests, "get", _fake_get)
    cfg = Settings(GEOCODING_PROVIDER="nominatim")
    res1 = geo_service.geocode_address(query="College Road Nashik", settings=cfg)
    res2 = geo_service.geocode_address(query="College Road Nashik", settings=cfg)
    assert res1.geocoding_configured is True
    assert res1.public_lat == 20.01
    assert res1.public_lon == 73.77
    assert res2.lat == res1.lat
    assert calls == 1


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping Phase 7 DB tests.",
)
def test_phase7_location_matching_delivery_and_handover_otp_qr() -> None:
    assert TEST_DB_URL is not None
    sync_engine = create_engine(normalize_async_url(TEST_DB_URL))
    async_engine = create_async_engine(normalize_async_url(TEST_DB_URL), poolclass=NullPool)
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False, class_=AsyncSession)
    app = create_app()

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    donor_user_id = uuid.uuid4()
    ngo_user_id = uuid.uuid4()
    vol1_id = uuid.uuid4()
    vol2_id = uuid.uuid4()
    unapproved_vol_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    with sync_engine.begin() as conn:
        for uid, email, is_adm in (
            (donor_user_id, f"p7d-{donor_user_id.hex[:6]}@demo.local", False),
            (ngo_user_id, f"p7n-{ngo_user_id.hex[:6]}@demo.local", False),
            (vol1_id, f"p7v1-{vol1_id.hex[:6]}@demo.local", False),
            (vol2_id, f"p7v2-{vol2_id.hex[:6]}@demo.local", False),
            (unapproved_vol_id, f"p7vu-{unapproved_vol_id.hex[:6]}@demo.local", False),
            (admin_id, f"p7a-{admin_id.hex[:6]}@demo.local", True),
        ):
            conn.execute(
                text(
                    "INSERT INTO users (id, email, display_name, is_platform_admin) "
                    "VALUES (:id, :email, 'Phase 7 Tester', :adm)"
                ),
                {"id": uid, "email": email, "adm": is_adm},
            )
        for vid, vstatus in (
            (vol1_id, "approved"),
            (vol2_id, "approved"),
            (unapproved_vol_id, "pending"),
        ):
            conn.execute(
                text(
                    "INSERT INTO volunteer_profiles "
                    "(user_id, service_radius_km, has_vehicle, coarse_lat, coarse_lon, "
                    "verification_status) VALUES (:uid, 20.0, true, 20.0, 73.78, :st)"
                ),
                {"uid": vid, "st": vstatus},
            )

    csrf = "csrf-p7"
    now = datetime.now(UTC)

    with TestClient(app) as client:
        client.cookies.set("rb_csrf", csrf)

        # 1. Location consent required when supplying coordinates
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        no_consent = client.post(
            "/api/v1/organizations",
            headers={"X-CSRF-Token": csrf},
            json={
                "type": "donor",
                "donor_kind": "restaurant",
                "legal_name": "Panchavati Kitchen",
                "display_name": "Panchavati Kitchen",
                "address_line": "12 Gangapur Road",
                "city": "Nashik",
                "state": "Maharashtra",
                "postal_code": "422005",
                "lat": 20.0059,
                "lon": 73.7686,
                "location_consent": False,
            },
        )
        assert no_consent.status_code == 422
        assert no_consent.json()["error"]["code"] == "LOCATION_CONSENT_REQUIRED"

        donor_org = client.post(
            "/api/v1/organizations",
            headers={"X-CSRF-Token": csrf},
            json={
                "type": "donor",
                "donor_kind": "restaurant",
                "legal_name": "Panchavati Kitchen",
                "display_name": "Panchavati Kitchen",
                "address_line": "12 Gangapur Road",
                "city": "Nashik",
                "state": "Maharashtra",
                "postal_code": "422005",
                "contact_phone": "+919800000001",
                "lat": 20.0059,
                "lon": 73.7686,
                "location_consent": True,
            },
        )
        assert donor_org.status_code == 201
        donor_org_id = uuid.UUID(donor_org.json()["id"])
        assert donor_org.json()["public_lat"] == 20.01
        assert donor_org.json()["public_lon"] == 73.77

        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        ngo_org = client.post(
            "/api/v1/organizations",
            headers={"X-CSRF-Token": csrf},
            json={
                "type": "ngo",
                "legal_name": "Nashik Shelter Trust",
                "display_name": "Nashik Shelter Trust",
                "address_line": "88 Nashik Road",
                "city": "Nashik",
                "state": "Maharashtra",
                "postal_code": "422101",
                "contact_phone": "+919800000002",
                "lat": 19.9975,
                "lon": 73.7898,
                "location_consent": True,
            },
        )
        assert ngo_org.status_code == 201
        ngo_org_id = uuid.UUID(ngo_org.json()["id"])

        with sync_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE organizations SET verification_status = 'approved' "
                    "WHERE id IN (:d, :n)"
                ),
                {"d": donor_org_id, "n": ngo_org_id},
            )

        # 2. Donor creates & publishes listing
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        created_listing = client.post(
            "/api/v1/donations",
            headers={"X-CSRF-Token": csrf},
            json={
                "donor_org_id": str(donor_org_id),
                "title": "Veg Pulao Trays",
                "category": "cooked_meal",
                "diet_type": "Veg",
                "quantity_total": 25,
                "unit": "kg",
                "prepared_at": (now - timedelta(minutes=15)).isoformat(),
                "pickup_start_at": now.isoformat(),
                "pickup_end_at": (now + timedelta(hours=3)).isoformat(),
                "declared_last_consumption_at": (now + timedelta(hours=5)).isoformat(),
                "safety": {
                    "food_source": "Main kitchen",
                    "allergens": [],
                    "allergens_known": True,
                    "storage_condition": "Hot-held above 60C",
                    "handling_declaration": True,
                    "is_packaged": False,
                },
            },
        )
        assert created_listing.status_code == 201
        listing_id = created_listing.json()["id"]
        assert (
            client.post(
                f"/api/v1/donations/{listing_id}/publish",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 200
        )

        # 3. NGO checks Haversine browse & matching recommendations
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        near = client.get(
            "/api/v1/donations?status=published&near_lat=19.9975&near_lon=73.7898&radius_km=20"
        )
        assert near.status_code == 200
        matched = [row for row in near.json() if row["id"] == listing_id]
        assert len(matched) == 1
        assert matched[0]["distance_km"] is not None
        assert matched[0]["exact_address"] is None

        recs = client.get(f"/api/v1/matching/recommendations?ngo_org_id={ngo_org_id}")
        assert recs.status_code == 200
        rec_ids = [r["listing_id"] for r in recs.json()]
        assert listing_id in rec_ids

        # Request -> Donor accepts -> NGO confirms
        req = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-req-1"},
            json={"ngo_org_id": str(ngo_org_id), "requested_quantity": 25},
        )
        assert req.status_code == 201
        request_id = req.json()["id"]

        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        alloc = client.post(
            f"/api/v1/requests/{request_id}/accept",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-acc-1"},
        )
        assert alloc.status_code == 201
        alloc_id = alloc.json()["id"]

        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        assert (
            client.post(
                f"/api/v1/allocations/{alloc_id}/confirm",
                headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-conf-1"},
            ).status_code
            == 200
        )

        # 4. Delivery creation, unapproved volunteer rejection, assignment & reassignment
        bad_vol_del = client.post(
            "/api/v1/deliveries",
            headers={"X-CSRF-Token": csrf},
            json={
                "allocation_id": alloc_id,
                "collector_type": "volunteer",
                "volunteer_id": str(unapproved_vol_id),
            },
        )
        assert bad_vol_del.status_code == 403
        assert bad_vol_del.json()["error"]["code"] == "VOLUNTEER_NOT_APPROVED"

        deliv = client.post(
            "/api/v1/deliveries",
            headers={"X-CSRF-Token": csrf},
            json={
                "allocation_id": alloc_id,
                "collector_type": "volunteer",
                "volunteer_id": str(vol1_id),
            },
        )
        assert deliv.status_code == 201
        delivery_id = deliv.json()["id"]

        reassigned = client.post(
            f"/api/v1/deliveries/{delivery_id}/reassign",
            headers={"X-CSRF-Token": csrf},
            json={"volunteer_id": str(vol2_id), "reason": "Closer to donor"},
        )
        assert reassigned.status_code == 200
        assert reassigned.json()["volunteer_id"] == str(vol2_id)

        # Unassigned volunteer blocked from tasks & progression
        client.cookies.set("rb_access", create_access_token(user_id=vol1_id))
        assert client.get(f"/api/v1/deliveries/{delivery_id}").status_code == 403
        assert (
            client.post(
                f"/api/v1/deliveries/{delivery_id}/accept",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 403
        )

        # Assigned volunteer accepts & arrives
        client.cookies.set("rb_access", create_access_token(user_id=vol2_id))
        tasks = client.get("/api/v1/volunteers/tasks")
        assert tasks.status_code == 200
        assert tasks.json()[0]["pickup_exact_address"] is not None

        assert (
            client.post(
                f"/api/v1/deliveries/{delivery_id}/accept",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 200
        )
        # Invalid skip straight to verify-pickup without arrive fails
        assert (
            client.post(
                f"/api/v1/deliveries/{delivery_id}/verify-pickup",
                headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-vp-early"},
                json={"otp_code": "123456"},
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/deliveries/{delivery_id}/arrive",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 200
        )

        # 5. Pickup stub role restriction + 5-attempt lockout + single-use OTP
        assert (
            client.get(f"/api/v1/deliveries/{delivery_id}/handover-token?stage=pickup").status_code
            == 403
        )
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        assert (
            client.get(f"/api/v1/deliveries/{delivery_id}/handover-token?stage=pickup").status_code
            == 403
        )

        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        stub1 = client.get(f"/api/v1/deliveries/{delivery_id}/handover-token?stage=pickup")
        assert stub1.status_code == 200
        otp1 = stub1.json()["otp_code"]

        # 5 failed OTP guesses lock out the token
        client.cookies.set("rb_access", create_access_token(user_id=vol2_id))
        wrong = "000000" if otp1 != "000000" else "111111"
        for attempt in range(5):
            bad_try = client.post(
                f"/api/v1/deliveries/{delivery_id}/verify-pickup",
                headers={"X-CSRF-Token": csrf, "Idempotency-Key": f"p7-bad-{attempt}"},
                json={"otp_code": wrong},
            )
            assert bad_try.status_code == (429 if attempt == 4 else 422)

        # Re-issue fresh pickup stub and verify
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        stub2 = client.get(f"/api/v1/deliveries/{delivery_id}/handover-token?stage=pickup")
        assert stub2.status_code == 200
        otp2 = stub2.json()["otp_code"]

        client.cookies.set("rb_access", create_access_token(user_id=vol2_id))
        vp_ok = client.post(
            f"/api/v1/deliveries/{delivery_id}/verify-pickup",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-vp-ok"},
            json={"otp_code": otp2},
        )
        assert vp_ok.status_code == 200
        assert vp_ok.json()["status"] == "pickup_verified"

        # Verify allocation moved to collected & raw OTP never in audit logs
        with sync_engine.connect() as conn:
            alloc_status = str(
                conn.execute(
                    text("SELECT status FROM allocations WHERE id = :aid"),
                    {"aid": alloc_id},
                ).scalar_one()
            )
            assert alloc_status == "collected"
            leaked = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM audit_logs WHERE after::text LIKE :pat"),
                    {"pat": f"%{otp2}%"},
                ).scalar_one()
            )
            assert leaked == 0

        # In-transit + NGO dropoff stub + QR verification -> completed
        assert (
            client.post(
                f"/api/v1/deliveries/{delivery_id}/in-transit",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 200
        )

        # Donor cannot issue dropoff stub; NGO can
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        assert (
            client.get(
                f"/api/v1/deliveries/{delivery_id}/handover-token?stage=dropoff"
            ).status_code
            == 403
        )
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        drop_stub = client.get(f"/api/v1/deliveries/{delivery_id}/handover-token?stage=dropoff")
        assert drop_stub.status_code == 200
        qr_drop = drop_stub.json()["qr_token"]

        client.cookies.set("rb_access", create_access_token(user_id=vol2_id))
        vd_ok = client.post(
            f"/api/v1/deliveries/{delivery_id}/verify-dropoff",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "p7-vd-ok"},
            json={"qr_token": qr_drop},
        )
        assert vd_ok.status_code == 200
        assert vd_ok.json()["status"] == "completed"
        event_types = [e["event_type"] for e in vd_ok.json()["events"]]
        assert "dropoff_verified" in event_types
        assert "completed" in event_types

    sync_engine.dispose()
