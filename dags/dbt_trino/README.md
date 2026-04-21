## Shop Titans dbt Project

This dbt project now models data fetched from TitansDB (Shop Titans).

### Pipeline order
1. Generate fresh seed files from TitansDB:
   `python dags/scripts/fetch_titansdb_data.py`
2. Run dbt seeds and models:
   `dbt seed --full-refresh`
   `dbt run`
   `dbt test`

### Seed tables
- `titansdb_players`
- `titansdb_guilds`
- `titansdb_items`
- `titansdb_rankings`
- `titansdb_events`
- `titansdb_guild_membership_events`

### Core marts
- Dimensions: `dim_player`, `dim_guild`, `dim_item`
- Facts: `fact_player_snapshot`, `fact_player_ranking`, `fact_guild_membership_event`, `fact_event_calendar`
