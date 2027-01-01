CREATE INDEX IF NOT EXISTS user_name_idx
    ON public.api_key USING btree
    (user_name COLLATE pg_catalog."default" ASC NULLS LAST)
    TABLESPACE pg_default;