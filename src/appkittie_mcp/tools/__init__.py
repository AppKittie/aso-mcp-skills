from . import batch_keyword_difficulty
from . import get_ad_detail
from . import get_app_countries
from . import get_app_detail
from . import get_app_historicals
from . import get_app_reviews
from . import get_developer_detail
from . import get_keyword_difficulty
from . import get_supported_countries
from . import get_store_ranking_history
from . import list_apple_ad_assets
from . import list_creators
from . import list_organic_content
from . import list_rising_apps
from . import list_store_rankings
from . import search_ads
from . import search_apps
from . import search_developers
from . import list_favorite_apps
from . import search_onboarding_screens


TOOL_MODULES = [
    search_apps,
    list_favorite_apps,
    get_app_detail,
    get_app_historicals,
    get_app_countries,
    search_developers,
    get_developer_detail,
    list_store_rankings,
    get_store_ranking_history,
    list_rising_apps,
    search_ads,
    list_apple_ad_assets,
    get_ad_detail,
    list_creators,
    list_organic_content,
    get_keyword_difficulty,
    batch_keyword_difficulty,
    get_supported_countries,
    get_app_reviews,
    search_onboarding_screens,
]

TOOLS = [module.TOOL for module in TOOL_MODULES]
TOOL_HANDLERS = {module.TOOL["name"]: module.handle for module in TOOL_MODULES}
