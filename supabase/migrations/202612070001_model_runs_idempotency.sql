-- Preserve model experiment history while making scheduled reruns idempotent.
-- NULL location/disease values are treated as equal for national-level runs.
alter table public.model_runs
  add constraint model_runs_experiment_natural_key
  unique nulls not distinct (
    target_name,
    location_id,
    disease_id,
    model_name,
    training_start,
    training_end,
    test_start,
    test_end
  );
