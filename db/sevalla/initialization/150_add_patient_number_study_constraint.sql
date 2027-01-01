ALTER TABLE IF EXISTS public.patient
    ADD CONSTRAINT number_study_unique UNIQUE (study_id, "number");