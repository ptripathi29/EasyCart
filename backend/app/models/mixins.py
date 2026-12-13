from datetime import datetime

from sqlalchemy import DateTime, FetchedValue, text
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

# One shared definition so primary keys and foreign keys always have the same MySQL type.
UNSIGNED_BIGINT = BIGINT(unsigned=True)

# Applied to every table (passed last in __table_args__).
MYSQL_TABLE_OPTIONS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


class IdMixin:
    """Auto-increment BIGINT UNSIGNED primary key."""

    id: Mapped[int] = mapped_column(UNSIGNED_BIGINT, primary_key=True, autoincrement=True)


class CreatedAtMixin:
    """created_at set by the database (UTC: connections run with time_zone '+00:00')."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )


class TimestampMixin(CreatedAtMixin):
    """created_at + updated_at, both maintained by MySQL so out-of-band changes stay audited."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )
