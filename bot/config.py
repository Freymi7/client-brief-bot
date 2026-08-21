import os
import re

from dotenv import load_dotenv


load_dotenv()


class Settings:
    bot_token: str
    airtable_api_key: str
    airtable_base_id: str

    airtable_table_expert_core: str
    airtable_table_audience_insights: str
    airtable_table_scenario_builder: str

    log_level: str

    upstash_redis_rest_url: str | None
    upstash_redis_rest_token: str | None
    redis_prefix: str

    openai_api_key: str | None
    openai_model_mini: str

    google_service_account_file: str | None
    google_drive_folder_id: str | None

    def __init__(self) -> None:
        self.bot_token = os.environ["BOT_TOKEN"]
        self.airtable_api_key = os.environ["AIRTABLE_API_KEY"]
        self.airtable_base_id = self._parse_airtable_base_id(os.environ["AIRTABLE_BASE_ID"])

        self.airtable_table_expert_core = os.getenv(
            "AIRTABLE_TABLE_EXPERT_CORE", "Expert_Core"
        )
        self.airtable_table_audience_insights = os.getenv(
            "AIRTABLE_TABLE_AUDIENCE_INSIGHTS", "Audience_Insights"
        )
        self.airtable_table_scenario_builder = os.getenv(
            "AIRTABLE_TABLE_SCENARIO_BUILDER", "Scenario_Builder"
        )

        self.log_level = os.getenv("LOG_LEVEL", "INFO")

        self.upstash_redis_rest_url = os.getenv("UPSTASH_REDIS_REST_URL")
        self.upstash_redis_rest_token = os.getenv("UPSTASH_REDIS_REST_TOKEN")
        self.redis_prefix = os.getenv("REDIS_PREFIX", "cd")

        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.openai_model_mini = os.getenv("OPENAI_MODEL_MINI", "gpt-4o-mini")

        self.google_service_account_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
        self.google_drive_folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID")

    @staticmethod
    def _parse_airtable_base_id(value: str) -> str:
        v = value.strip()
        if v.startswith("app") and "/" not in v:
            return v

        m = re.search(r"(app[a-zA-Z0-9]{10,})", v)
        if not m:
            raise KeyError(
                "AIRTABLE_BASE_ID must be a base id like 'appXXXXXXXXXXXXXX' or a URL containing it"
            )
        return m.group(1)


settings = Settings()
