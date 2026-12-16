from pathlib import Path


class Latido:
    """Marca de vida: el worker toca un archivo y el HEALTHCHECK del contenedor revisa que sea reciente."""

    def __init__(self, ruta: str):
        self._ruta = Path(ruta)

    def tocar(self) -> None:
        self._ruta.parent.mkdir(parents=True, exist_ok=True)
        self._ruta.touch()
