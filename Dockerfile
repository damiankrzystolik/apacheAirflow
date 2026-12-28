FROM apache/airflow:3.4.1

# Zależności projektu nbp_etl (dbt-core, dbt-oracle, oracledb, ...) idą do
# osobnego venv, żeby nie gryzły się z pakietami samego Airflow.
# Kod projektu NIE jest kopiowany do obrazu - montuje go docker-compose
# (../nbp_etl -> /opt/nbp_etl), więc zmiany w kodzie nie wymagają przebudowy.
# Przebudowa potrzebna tylko po zmianie pyproject.toml / uv.lock w nbp_etl.

USER root
RUN mkdir -p /opt/nbp_venv && chown airflow:0 /opt/nbp_venv
USER airflow

# "nbp_etl" to dodatkowy kontekst builda zdefiniowany w docker-compose.yaml
COPY --from=nbp_etl --chown=airflow:0 pyproject.toml uv.lock /tmp/nbp_etl/

RUN cd /tmp/nbp_etl \
    && UV_PROJECT_ENVIRONMENT=/opt/nbp_venv uv sync --frozen --no-dev --no-install-project \
    && rm -rf /tmp/nbp_etl

ENV NBP_VENV=/opt/nbp_venv
