CREATE INDEX IF NOT EXISTS researcher_number_idx
    ON public.researcher USING btree
    (number COLLATE pg_catalog."default" ASC NULLS LAST)
    TABLESPACE pg_default;