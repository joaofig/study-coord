DROP TABLE api_key;


CREATE TABLE IF NOT EXISTS api_key
(
    api_key_id bigint NOT NULL GENERATED ALWAYS AS IDENTITY ( INCREMENT 1 START 1 MINVALUE 1 MAXVALUE 9223372036854775807 CACHE 1 ),
	user_name character varying(128) COLLATE pg_catalog."default" NOT NULL,
    api_key_hash character varying(256) COLLATE pg_catalog."default" NOT NULL,
    key_name character varying(128) COLLATE pg_catalog."default" NOT NULL,
	key_description character varying(256) COLLATE pg_catalog."default" NOT NULL,
    valid_until date NOT NULL,
    created_at timestamp without time zone NOT NULL DEFAULT now(),
    created_by character varying(64) COLLATE pg_catalog."default" NOT NULL,
    updated_at timestamp with time zone NOT NULL DEFAULT now(),
    updated_by character varying(64) COLLATE pg_catalog."default" NOT NULL,
    CONSTRAINT api_key_pkey PRIMARY KEY (api_key_id),
    CONSTRAINT api_key_unique UNIQUE (api_key_hash)
)
TABLESPACE pg_default;
