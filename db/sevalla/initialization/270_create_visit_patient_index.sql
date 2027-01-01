CREATE INDEX IF NOT EXISTS visit_patient_idx
    ON public.visit USING btree
    (patient_id ASC NULLS LAST)
    TABLESPACE pg_default;