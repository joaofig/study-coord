CREATE INDEX IF NOT EXISTS patient_study_idx
    ON public.patient USING btree
    (study_id ASC NULLS LAST)
    TABLESPACE pg_default;