from signup_link import FakeServices, apply_reversal, link_new_member


def test_linked_on_first_check():
    svc = FakeServices(id_ready_on_check=1)
    out = link_new_member("ava.example@example.com", svc)
    assert (out.result, out.checks) == ("linked", 1)
    assert svc.emails == ["ava.example@example.com"]


def test_linked_on_retry():
    svc = FakeServices(id_ready_on_check=2)
    out = link_new_member("ben.example@example.com", svc)
    assert (out.result, out.checks) == ("linked", 2)


def test_queued_when_id_never_arrives_and_email_still_sent():
    svc = FakeServices(id_ready_on_check=None)
    out = link_new_member("cara.example@example.com", svc)
    assert out.result == "queued_for_matching"
    assert svc.queued == ["cara.example@example.com"]
    assert svc.emails == ["cara.example@example.com"]


def test_reversal_applies_once():
    ledger = []
    assert apply_reversal(ledger, "attempt-EXAMPLE-7f3a", "member-EXAMPLE-0042", 50)
    assert not apply_reversal(ledger, "attempt-EXAMPLE-7f3a", "member-EXAMPLE-0042", 50)
    assert [e["amount"] for e in ledger] == [-50]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("passed:", name)
