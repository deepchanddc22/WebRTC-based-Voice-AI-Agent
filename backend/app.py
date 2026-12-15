import uvicorn

from src.app.application import create_app
from src.config.settings import get_settings

settings = get_settings()
app = create_app(settings)

if __name__ == "__main__":
    uvicorn.run("app:app", port=settings.port, reload=True)
