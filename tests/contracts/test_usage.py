from agent_runtime.contracts import UsageRecord


def test_usage_record_defaults_are_zero():
    usage = UsageRecord()
    assert usage.model_calls == 0
    assert usage.total_tokens == 0
    assert usage.extra == {}


def test_total_tokens_auto_corrects_to_cover_parts():
    usage = UsageRecord(prompt_tokens=100, completion_tokens=50, total_tokens=0)
    assert usage.total_tokens == 150


def test_total_tokens_respected_when_already_sufficient():
    usage = UsageRecord(prompt_tokens=100, completion_tokens=50, total_tokens=200)
    assert usage.total_tokens == 200


def test_usage_records_merge_with_add():
    parent = UsageRecord(model_calls=1, prompt_tokens=100, completion_tokens=20, extra={"cache_hits": 2})
    child = UsageRecord(model_calls=2, prompt_tokens=50, completion_tokens=10, extra={"cache_hits": 1})

    merged = parent + child

    assert merged.model_calls == 3
    assert merged.prompt_tokens == 150
    assert merged.completion_tokens == 30
    assert merged.total_tokens == 180
    assert merged.extra == {"cache_hits": 3}
