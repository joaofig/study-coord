CREATE INDEX IF NOT EXISTS visit_study_idx
    ON public.visit USING btree
    (study_id ASC NULLS LAST)
    TABLESPACE pg_default;