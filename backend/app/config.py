from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    # Sent to Wikipedia and Open-Meteo, as their usage policies ask.
    geocoder_user_agent: str = "travel-planner-student-project/1.0"
    # Optional. Without a key its feature returns 502 (places) or an empty value (brief, photos).
    foursquare_api_key: str = ""
    locationiq_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    unsplash_access_key: str = ""


settings = Settings()  # type: ignore[call-arg]
