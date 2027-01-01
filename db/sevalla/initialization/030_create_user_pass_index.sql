CREATE UNIQUE INDEX IF NOT EXISTS index_user_pass
    ON public."user" USING btree
    (user_name COLLATE pg_catalog."default" ASC NULLS LAST, pass_hash COLLATE pg_catalog."default" ASC NULLS LAST)
    TABLESPACE pg_default;