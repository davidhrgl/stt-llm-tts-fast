import aioice.ice

from app.ice import LOOPBACK, allow_loopback_candidates


def test_loopback_is_offered_even_without_other_interfaces(monkeypatch):
    import app.ice as ice

    monkeypatch.setattr(ice, "_original", lambda use_ipv4, use_ipv6: [])
    allow_loopback_candidates()
    assert aioice.ice.get_host_addresses(True, False) == [LOOPBACK]


def test_loopback_is_added_once(monkeypatch):
    import app.ice as ice

    monkeypatch.setattr(ice, "_original", lambda use_ipv4, use_ipv6: ["192.168.1.5", LOOPBACK])
    allow_loopback_candidates()
    assert aioice.ice.get_host_addresses(True, True) == ["192.168.1.5", LOOPBACK]
    assert aioice.ice.get_host_addresses(False, True) == ["192.168.1.5", LOOPBACK]
