import json
import threading
import time

import httpx2

from app.routers import orders as orders_router
from tests.shop import auth, order_it, token_for


def read_stream(base, token, order_id, on_first=None):
    frames = []
    with httpx2.stream(
        "GET", f"{base}/api/orders/{order_id}/stream", headers=auth(token), timeout=30
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        name = None
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                frames.append((name, json.loads(line[6:])))
                if len(frames) == 1 and on_first:
                    on_first()
    return frames


def test_the_stream_pushes_every_stage_until_delivered(
    live_server, client, fake_clock, monkeypatch
):
    monkeypatch.setattr(orders_router, "STREAM_TICK_SECONDS", 0.05)
    token = token_for(client)
    placed = order_it(client, token)
    order_id = placed["id"]
    stop = threading.Event()

    def run_clock():
        while not stop.is_set():
            fake_clock.advance(seconds=20)
            time.sleep(0.04)

    def begin():
        threading.Thread(target=run_clock, daemon=True).start()

    try:
        frames = read_stream(live_server, token, order_id, begin)
    finally:
        stop.set()
    statuses = [f["order"]["status"] for name, f in frames if name == "status"]
    assert statuses[0] in {"PLACED", "ACCEPTED", "PREPARING"}
    assert statuses[-1] == "DELIVERED"
    assert len(statuses) == len(set(statuses)) and len(statuses) >= 3
    assert frames[-1][0] == "end"
    assert frames[0][1]["order"]["id"] == order_id


def test_a_cancellation_is_pushed_and_ends_the_stream(live_server, client, fake_clock, monkeypatch):
    monkeypatch.setattr(orders_router, "STREAM_TICK_SECONDS", 0.05)
    token = token_for(client)
    order_id = order_it(client, token)["id"]

    def cancel():
        threading.Timer(
            0.3,
            lambda: httpx2.post(
                f"{live_server}/api/orders/{order_id}/cancel", headers=auth(token), timeout=30
            ),
        ).start()

    frames = read_stream(live_server, token, order_id, cancel)
    statuses = [f["order"]["status"] for name, f in frames if name == "status"]
    assert statuses[0] == "PLACED" and statuses[-1] == "CANCELLED"
    assert frames[-1][0] == "end"


def test_a_finished_order_sends_one_status_and_ends(live_server, client, fake_clock):
    token = token_for(client)
    order_id = order_it(client, token)["id"]
    fake_clock.advance(minutes=600)
    frames = read_stream(live_server, token, order_id)
    assert [name for name, _ in frames] == ["status", "end"]
    assert frames[0][1]["order"]["status"] == "DELIVERED"


def test_the_stream_needs_a_token_and_only_shows_your_own_orders(live_server, client):
    token = token_for(client)
    order_id = order_it(client, token)["id"]
    url = f"{live_server}/api/orders/{order_id}/stream"
    assert httpx2.get(url, timeout=30).status_code == 401
    assert httpx2.get(url, headers=auth("nope"), timeout=30).status_code == 401
    other = token_for(client)
    assert httpx2.get(url, headers=auth(other), timeout=30).status_code == 404
    missing = f"{live_server}/api/orders/00000000-0000-0000-0000-000000000000/stream"
    assert httpx2.get(missing, headers=auth(token), timeout=30).status_code == 404
