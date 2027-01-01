INSERT INTO public."user" (user_name, pass_hash, user_role, change_pass, created_by, updated_by)
VALUES ('admin', '299390b0010c72e591e83f0679d04a49304c9e40c31c4fc8ebad257f82db5ee8',
        'Admin', false, 'system', 'system')
ON CONFLICT (user_name) DO NOTHING;