CREATE INDEX IF NOT EXISTS study_researcher_study_idx
    ON public.study_researcher USING btree
    (study_id ASC NULLS LAST)
    TABLESPACE pg_default;