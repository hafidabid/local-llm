from app import model_manager as mm


def _entry(i):
    return {"id": f"m{i}", "repo_id": f"org/m{i}", "slug": f"m{i}", "role": "chat"}


def test_load_within_budget_no_eviction(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=2)
    mgr.load(_entry(1))
    mgr.load(_entry(2))
    assert set(mgr.loaded_ids()) == {"m1", "m2"}


def test_load_at_budget_evicts_lru(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=1)
    mgr.load(_entry(1))
    mgr.load(_entry(2))
    assert mgr.loaded_ids() == ["m2"]
    assert not mgr.is_loaded("m1")


def test_reselect_refreshes_recency(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=2)
    mgr.load(_entry(1))
    mgr.load(_entry(2))
    mgr.load(_entry(1))   # m1 now most-recent
    mgr.load(_entry(3))   # evicts LRU which is m2
    assert mgr.is_loaded("m1")
    assert not mgr.is_loaded("m2")


def test_budget_below_one_treated_as_one(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=0)
    assert mgr.max_loaded == 1


def test_already_loaded_not_reloaded(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=2)
    mgr.load(_entry(1))
    mgr.load(_entry(1))
    # fake load records each call path; m1 should be loaded once
    assert fake_mlx["load"].count(str(mm.model_dir(_entry(1)))) == 1


def test_set_active_marks_active(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=2)
    mgr.set_active(_entry(1))
    assert mgr.active_id == "m1"
    assert mgr.get_active() is not None


def test_over_budget_model_rejected_before_load(fake_mlx, models_dir):
    mgr = mm.ModelManager(max_loaded=2)
    entry = _entry(1)
    entry["expected_memory_gb"] = 41

    try:
        mgr.load(entry)
    except mm.ModelTooLargeError as exc:
        assert "exceeds the configured 40 GB limit" in str(exc)
    else:
        raise AssertionError("expected over-budget model to be rejected")

    assert fake_mlx["load"] == []
