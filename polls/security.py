"""Close Supabase's Data API off from the tables Django creates."""

from django.db import connections


def enable_row_level_security(sender, using, **kwargs):
    """Enable RLS (with no policies) on every Django table after `migrate`.

    Django connects as the table owner, so it is not affected. Only tables that
    belong to Django are touched.
    """
    connection = connections[using]
    if connection.vendor != "postgresql":
        return
    tables = set(connection.introspection.django_table_names(only_existing=True))
    tables.add("django_migrations")
    with connection.cursor() as cursor:
        for table in sorted(tables):
            cursor.execute(f"ALTER TABLE {connection.ops.quote_name(table)} ENABLE ROW LEVEL SECURITY")
