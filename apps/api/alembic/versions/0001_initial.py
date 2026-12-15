"""Initial schema, RLS, auth trigger, storage bucket, realtime.

Revision ID: 0001
Create Date: 2026-12-15
"""

from alembic import op
from app.core.db import Base
from app import models  # noqa: F401

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

USER_TABLES = [
    "income_sources",
    "obligations",
    "documents",
    "document_extractions",
    "fx_scenarios",
    "payment_intents",
    "payment_events",
    "notifications",
    "consents",
    "agent_runs",
    "agent_audit_log",
]
PUBLIC_READ_TABLES = ["fx_rates", "regulatory_rules"]


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    # Owners: every user-scoped row belongs to an auth user and disappears with them.
    op.execute(
        "ALTER TABLE profiles ADD CONSTRAINT profiles_id_fkey "
        "FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE CASCADE"
    )
    op.execute(
        "ALTER TABLE user_settings ADD CONSTRAINT user_settings_user_id_fkey "
        "FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE"
    )
    for t in USER_TABLES:
        op.execute(
            f"ALTER TABLE {t} ADD CONSTRAINT {t}_user_id_fkey "
            "FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE"
        )

    # RLS as defence in depth. The API connects with a privileged role and scopes by JWT sub;
    # these policies govern any access through Supabase's public APIs.
    op.execute("ALTER TABLE profiles ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY profiles_owner ON profiles FOR ALL TO authenticated "
        "USING (id = auth.uid()) WITH CHECK (id = auth.uid())"
    )
    op.execute("ALTER TABLE user_settings ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY user_settings_owner ON user_settings FOR ALL TO authenticated "
        "USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid())"
    )
    for t in USER_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {t}_owner ON {t} FOR ALL TO authenticated "
            "USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid())"
        )
    for t in PUBLIC_READ_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY {t}_read ON {t} FOR SELECT TO anon, authenticated USING (true)")

    # Every new auth user gets a profile and settings row.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.handle_new_user() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        BEGIN
          INSERT INTO public.profiles (id, full_name)
          VALUES (NEW.id, NEW.raw_user_meta_data ->> 'full_name')
          ON CONFLICT (id) DO NOTHING;
          INSERT INTO public.user_settings (user_id) VALUES (NEW.id) ON CONFLICT DO NOTHING;
          RETURN NEW;
        END;
        $$;
        """
    )
    op.execute("DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users")
    op.execute(
        "CREATE TRIGGER on_auth_user_created AFTER INSERT ON auth.users "
        "FOR EACH ROW EXECUTE FUNCTION public.handle_new_user()"
    )

    # Private bucket for uploaded documents; only the API (service role) reads/writes it.
    op.execute(
        "INSERT INTO storage.buckets (id, name, public, file_size_limit) "
        "VALUES ('documents', 'documents', false, 10485760) ON CONFLICT (id) DO NOTHING"
    )

    # In-app notifications stream to the browser over Supabase Realtime (RLS applies).
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN "
        "ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications; END IF; END $$;"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users")
    op.execute("DROP FUNCTION IF EXISTS public.handle_new_user()")
    Base.metadata.drop_all(bind=op.get_bind())
