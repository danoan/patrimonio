from sqlalchemy import create_engine, make_url

from patrimonio_connectors.sql.connector import SqlConnector


class PostgresConnector(SqlConnector):
    """For URLs like postgresql://user:password@host/database"""

    def __init__(self, database_url: str) -> None:
        # Name the installed driver: the default for postgresql:// is another one.
        url = make_url(database_url).set(drivername="postgresql+psycopg")
        super().__init__(create_engine(url, pool_pre_ping=True))
