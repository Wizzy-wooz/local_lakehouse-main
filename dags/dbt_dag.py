from datetime import datetime, timedelta
from airflow import DAG
from airflow.decorators import task
from custom_operator.dbt_operator import DbtCoreOperator
from airflow import settings


DBT_PROJECT_PATH = f"{settings.DAGS_FOLDER}/dbt_trino"


default_args = {
    'owner': 'shopkeeper',
    'depends_on_past': False,
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=2),
}

with DAG(
    dag_id='dbt_pipeline',
    default_args=default_args,
    description='A DAG to run dbt Core transformations.',
    schedule=timedelta(days=1),
    start_date=datetime(2025, 8, 8),
    catchup=False,
    tags=['dbt', 'data_transformation'],
) as dag:
    @task(task_id='prepare_titansdb_seeds')
    def prepare_titansdb_seeds():
        import subprocess
        import sys

        script_path = f"{settings.DAGS_FOLDER}/scripts/fetch_titansdb_data.py"
        completed = subprocess.run(
            [sys.executable, script_path],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout

    prepare_titansdb_seeds_task = prepare_titansdb_seeds()

    dbt_seed_task = DbtCoreOperator(
        task_id='dbt_seed',
        dbt_project_dir=DBT_PROJECT_PATH,
        dbt_profiles_dir=DBT_PROJECT_PATH,
        dbt_command='seed',
        full_refresh=True
    )

    dbt_run_task = DbtCoreOperator(
        task_id='dbt_run',
        dbt_project_dir=DBT_PROJECT_PATH,
        dbt_profiles_dir=DBT_PROJECT_PATH,
        dbt_command='run',
    )

    dbt_test_task = DbtCoreOperator(
        task_id='dbt_test',
        dbt_project_dir=DBT_PROJECT_PATH,
        dbt_profiles_dir=DBT_PROJECT_PATH,
        dbt_command='test',
    )

    
    # Define the task dependencies
    prepare_titansdb_seeds_task >> dbt_seed_task >> dbt_run_task >> dbt_test_task
