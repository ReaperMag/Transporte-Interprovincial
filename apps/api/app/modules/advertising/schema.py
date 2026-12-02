from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def ensure_cooperative_advertising_assignments(engine: Engine) -> None:
    """Create missing per-cooperative assignments while preserving legacy limits."""
    table_names = set(inspect(engine).get_table_names())
    if "cooperative_advertising_assignments" not in table_names:
        return

    legacy_default = 0
    if "advertising_configuration" in table_names:
        with engine.connect() as connection:
            legacy_default = (
                connection.execute(
                    text(
                        "SELECT max_slots_per_cooperative "
                        "FROM advertising_configuration WHERE id = 1"
                    )
                )
                .scalar_one_or_none()
                or 0
            )

    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO cooperative_advertising_assignments
                    (cooperative_id, assigned_slots)
                SELECT cooperatives.id, :legacy_default
                FROM cooperatives
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM cooperative_advertising_assignments AS assignments
                    WHERE assignments.cooperative_id = cooperatives.id
                )
                ON CONFLICT (cooperative_id) DO NOTHING
                """
            ),
            {"legacy_default": legacy_default},
        )
