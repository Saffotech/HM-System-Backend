"""Cache key isolation and read-through behavior. No PostgreSQL required."""

from redis_client import (
    departments_key,
    doctors_key,
    hospitals_key,
    invalidate_department_lists,
    invalidate_doctor_directory,
    invalidate_public_hospitals,
    read_through,
)


def test_tenant_keys_do_not_collide():
    assert departments_key(12, "admin:active") != departments_key(27, "admin:active")
    assert doctors_key(12, 5) != doctors_key(12, 6)
    assert doctors_key(12, 5) != doctors_key(27, 5)
    assert hospitals_key() == "hospitals:public"


def test_read_through_miss_then_hit(monkeypatch):
    store = {}

    def get_json(key):
        return store.get(key)

    def set_json(key, value, ttl):
        store[key] = value
        return True

    monkeypatch.setattr("redis_client.cache_get_json", get_json)
    monkeypatch.setattr("redis_client.cache_set_json", set_json)
    calls = {"n": 0}

    def load():
        calls["n"] += 1
        return [{"id": 1, "name": "City", "code": "CITY"}]

    first = read_through("hospitals:public", 300, load, lambda value: isinstance(value, list))
    second = read_through("hospitals:public", 300, load, lambda value: isinstance(value, list))
    assert first == second
    assert calls["n"] == 1
    assert store["hospitals:public"][0]["name"] == "City"


def test_corrupt_cache_is_not_returned(monkeypatch):
    deleted = []
    monkeypatch.setattr("redis_client.cache_get_json", lambda key: {"oops": True})
    monkeypatch.setattr("redis_client.cache_delete", lambda key: deleted.append(key) or True)
    monkeypatch.setattr("redis_client.cache_set_json", lambda *args, **kwargs: True)

    result = read_through(
        "hospitals:public",
        300,
        lambda: [{"id": 1, "name": "City", "code": "CITY"}],
        lambda value: isinstance(value, list),
    )
    assert result[0]["code"] == "CITY"
    assert deleted == ["hospitals:public"]


def test_redis_outage_still_returns_database_value(monkeypatch):
    monkeypatch.setattr("redis_client.cache_get_json", lambda key: None)
    monkeypatch.setattr("redis_client.cache_set_json", lambda *args, **kwargs: False)
    result = read_through("k", 300, lambda: [{"id": 4}], lambda value: isinstance(value, list))
    assert result == [{"id": 4}]


def test_invalidation_removes_only_that_hospital(monkeypatch):
    deleted = []
    monkeypatch.setattr("redis_client.cache_delete", lambda key: deleted.append(key) or True)
    invalidate_department_lists(12)
    invalidate_doctor_directory(12, 5, None, 8)
    invalidate_public_hospitals()
    assert "departments:tenant:12:admin:active" in deleted
    assert "departments:tenant:12:patient-booking" in deleted
    assert "departments:tenant:27:admin:active" not in deleted
    assert "doctors:tenant:12:department:5" in deleted
    assert "doctors:tenant:12:department:8" in deleted
    assert "hospitals:public" in deleted


def test_unknown_department_variant_is_rejected():
    try:
        departments_key(1, "all-hospitals")
    except ValueError:
        return
    raise AssertionError("variant should be rejected")
