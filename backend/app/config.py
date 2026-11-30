from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_hours: int = 24 * 7
    geocoder_user_agent: str = "travel-planner-student-project/1.0"


settings = Settings()  # type: ignore[call-arg]
