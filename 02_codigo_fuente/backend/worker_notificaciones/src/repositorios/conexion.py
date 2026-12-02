from sqlalchemy import Engine, create_engine


def crear_engine(database_url: str) -> Engine:
    # El servidor de la base corta sin aviso las conexiones que quedan inactivas un tiempo.
    # - pool_recycle: se descartan las conexiones con más de ~5 min en vez de reutilizarlas
    # - keepalives: la conexión envía señales periódicas para que no se considere inactiva
    # - pool_pre_ping y connect_timeout: si aun así una conexión falla, se detecta rápido
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=280,
        connect_args={
            "connect_timeout": 5,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 3,
        },
    )
