CREATE INDEX IF NOT EXISTS api_key_hash_idx
    ON public.api_key USING btree
    (api_key_hash COLLATE pg_catalog."default" ASC NULLS LAST)
    TABLESPACE pg_default;